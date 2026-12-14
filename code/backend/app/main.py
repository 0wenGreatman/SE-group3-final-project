import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
import anyio
from time import perf_counter
from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic_core import to_json
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from .config import Settings
from .client_ip import client_ip
from .db import Database, track_timing
from .domain import Problem, require, RegistrationInput, LoginInput, MailInput, TokenInput, ResetInput, EventWrite, ReviewInput, RoomInput, ShareInput
from .mail import deliver_pending
from .service import Service
from .domain import ProfileInput, NameInput, EmailChangeInput, RoomCheckInput
from .polls import register_poll_routes
from .hosting import CancelEventInput, ConfirmInput
from .registrations import CancelRegistrationInput, CancelDecisionInput, ManualOfferInput, MemberLookupInput
from .governance import GovernanceInput, ReopenInput
from .moderation import ReportInput, ReportDecision, OptionInput
from .engagement import AnnouncementInput, AnnouncementSend
from .domain import Input
from .cohosts import CohostInput
from .ownership import NominationInput, NominationResponseInput, TransferInput
from .gaps import MemberReference, InviteSelection, MemberCorrection, RoomVerificationInput

COOKIE = "joinpal_session"
logger = logging.getLogger(__name__)


class StateResponse(JSONResponse):
    def render(self, content):
        # JSON types go straight to json.dumps; anything else is still converted by jsonable_encoder, as FastAPI would.
        return json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":"),
                          default=jsonable_encoder).encode("utf-8")


def create_app(settings=None, *, frontend_directory=None):
    settings = settings or Settings()
    settings.validate()
    db = Database(settings.database_url)
    service = Service(db, settings)

    async def mail_worker():
        while True:
            try:
                await run_in_threadpool(deliver_pending, db, settings)
                # Deadlines (cancellation requests, waitlist offers, check-in) also pass with no request in flight.
                await run_in_threadpool(service.sweep)
            except SQLAlchemyError:
                logger.warning("Mail worker cannot reach database; will retry")
            await asyncio.sleep(5)

    @asynccontextmanager
    async def lifespan(app):
        limiter = anyio.to_thread.current_default_thread_limiter()
        try:
            limiter.total_tokens = max(1, int(os.environ.get("ANYIO_THREADPOOL_TOKENS", "128")))
        except ValueError:
            limiter.total_tokens = 128
        db.reflect()
        require({"api_session", "ownership_nomination"} <= db.meta.tables.keys(), "Run python -m app.cli migrate first", 503)
        worker = asyncio.create_task(mail_worker())
        yield
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker
        db.engine.dispose()

    app = FastAPI(title="JoinPal API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)
    app.state.db, app.state.service, app.state.settings = db, service, settings

    @app.exception_handler(Problem)
    async def problem(_, error):
        return JSONResponse(status_code=error.status, content={"message": error.message, "fields": error.fields})

    @app.exception_handler(RequestValidationError)
    async def invalid(_, error):
        # Do not return Pydantic's `input`: it can contain passwords or tokens.
        fields = {str(e["loc"][-1]): "欄位格式不正確或包含不支援的欄位" for e in error.errors()}
        return JSONResponse(status_code=422, content={"message": "請檢查表單欄位", "fields": fields})

    @app.exception_handler(IntegrityError)
    async def conflict(_, error):
        return JSONResponse(status_code=409, content={"message": "資料已存在或狀態已變更，請重新整理後再試"})

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_, error):
        logger.warning("Database operation failed (%s)", type(error).__name__)
        return JSONResponse(status_code=503, content={"message": "資料庫暫時無法使用，請稍後重試"})

    @app.middleware("http")
    async def guard(request, call_next):
        if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if request.headers.get("x-joinpal-request") != "1" or (origin and origin not in settings.allowed_origins):
                return JSONResponse(status_code=403, content={"message": "請從 JoinPal 網站操作"})
            if int(request.headers.get("content-length", "0") or 0) > 65536:
                return JSONResponse(status_code=413, content={"message": "請求內容過大"})
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    def token(request):
        return request.cookies.get(COOKIE)

    def source_ip(request):
        return client_ip(request, settings.client_ip_source)

    def throttle(request, label, maximum=30):
        ip = source_ip(request)
        require(service.rate(f"{label}:{ip}", maximum, 300), "操作太頻繁，請稍後再試", 429)

    def set_session(response, value):
        response.set_cookie(COOKIE, value, max_age=7 * 86400, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/api")

    register_poll_routes(app, service, token, throttle)

    @app.put("/api/events/{event_id}/favorite")
    @app.delete("/api/events/{event_id}/favorite")
    def set_favorite(event_id: str, request: Request, values: Input | None = None):
        return service.set_favorite(token(request), event_id, request.method == "PUT")

    @app.get("/api/events/{event_id}/announcements")
    def announcements(event_id: str, request: Request):
        return service.announcements(token(request), event_id)

    @app.post("/api/events/{event_id}/announcements/preview")
    def preview_announcement(event_id: str, values: AnnouncementInput, request: Request):
        return service.announce(token(request), event_id, values, send=False)

    @app.post("/api/events/{event_id}/announcements", status_code=201)
    def send_announcement(event_id: str, values: AnnouncementSend, request: Request):
        require(values.confirmed, "請先確認公告內容")
        return service.announce(token(request), event_id, values, send=True)

    @app.get("/api/events/{event_id}/cohosts")
    def cohosts(event_id: str, request: Request):
        return service.cohosts(token(request), event_id)

    @app.post("/api/events/{event_id}/cohosts/preview")
    def preview_cohost(event_id: str, values: MemberReference, request: Request):
        return service.preview_cohost(token(request), event_id, values.reference)

    @app.post("/api/events/{event_id}/cohosts", status_code=201)
    def appoint_cohost(event_id: str, values: CohostInput, request: Request):
        return service.appoint_cohost(token(request), event_id, values)

    @app.post("/api/events/{event_id}/cohosts/{member_id}/remove")
    def remove_cohost(event_id: str, member_id: str, values: ConfirmInput, request: Request):
        service.remove_cohost(token(request), event_id, member_id, values.confirmed)
        return {"ok": True}

    @app.get("/api/options")
    def options():
        return service.options()

    @app.post("/api/admin/events/{event_id}/reopen")
    def reopen_event(event_id: str, values: ReopenInput, request: Request):
        return service.reopen_event(token(request), event_id, values)

    @app.post("/api/admin/events/{event_id}/nominations", status_code=201)
    def nominate_owner(event_id: str, values: NominationInput, request: Request):
        return service.nominate_owner(token(request), event_id, values)

    @app.get("/api/ownership-nominations")
    def own_ownership_nominations(request: Request):
        return service.own_ownership_nominations(token(request))

    @app.post("/api/ownership-nominations/{nomination_id}/respond")
    def respond_ownership_nomination(nomination_id: str, values: NominationResponseInput, request: Request):
        return service.respond_ownership_nomination(token(request), nomination_id, values)

    @app.post("/api/admin/events/{event_id}/transfer")
    def transfer_owner(event_id: str, values: TransferInput, request: Request):
        return service.transfer_owner(token(request), event_id, values)

    @app.post("/api/reports", status_code=201)
    def submit_report(values: ReportInput, request: Request):
        throttle(request, "report")
        return service.submit_report(token(request), values)

    @app.get("/api/admin/reports")
    def reports(request: Request):
        return service.reports(token(request))

    @app.get("/api/admin/audit")
    def admin_audit(request: Request):
        return service.admin_audit(token(request))

    @app.get("/api/admin/events")
    def admin_events(request: Request):
        return service.admin_events(token(request))

    @app.get("/api/admin/members")
    def admin_members(request: Request):
        return service.admin_members(token(request))

    @app.patch("/api/admin/reports/{report_id}")
    def handle_report(report_id: str, values: ReportDecision, request: Request):
        service.handle_report(token(request), report_id, values)
        return {"ok": True}

    @app.post("/api/admin/reviews/{review_id}/remove")
    def remove_review(review_id: str, values: GovernanceInput, request: Request):
        service.remove_review(token(request), review_id, values)
        return {"ok": True}

    @app.post("/api/admin/options/{kind}", status_code=201)
    def create_option(kind: str, values: OptionInput, request: Request):
        return service.save_option(token(request), kind, values)

    @app.patch("/api/admin/options/{kind}/{option_id}")
    def edit_option(kind: str, option_id: str, values: OptionInput, request: Request):
        return service.save_option(token(request), kind, values, option_id)

    @app.get("/api/health")
    def health(response: Response):
        with track_timing() as timing:
            with db.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        response.headers["Server-Timing"] = f"pool;dur={timing['pool_ms']:.2f}, sql;dur={timing['sql_ms']:.2f}"
        return {"status": "ok", "database": "mysql"}

    @app.get("/api/state")
    def state(request: Request):
        timings = {}
        content = service.snapshot(token(request), timings)
        # Encoded here, in the worker thread. Returned as a dict, FastAPI encodes it on the event loop,
        # and under load that delays accepting new connections.
        started = perf_counter()
        response = StateResponse(content)
        timings["json"] = (perf_counter() - started) * 1000
        response.headers["Server-Timing"] = ", ".join(f"{stage};dur={ms:.1f}" for stage, ms in timings.items())
        return response

    @app.post("/api/auth/register", status_code=201)
    def register(values: RegistrationInput, request: Request, response: Response):
        session = service.register(values, source_ip(request))
        service.logout(token(request))
        set_session(response, session)
        return {"ok": True}

    @app.post("/api/auth/login")
    def login(values: LoginInput, request: Request, response: Response):
        throttle(request, "login", 60)
        session = service.login(values)
        service.logout(token(request))
        set_session(response, session)
        return {"ok": True}

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        service.logout(token(request))
        response.delete_cookie(COOKIE, path="/api")
        return {"ok": True}

    @app.post("/api/auth/verification-email")
    def verification_email(values: MailInput, request: Request):
        service.request_mail(values.email, "VERIFY", source_ip(request))
        return {"message": "若此信箱符合條件，驗證信已排入寄送"}

    @app.post("/api/auth/password-email")
    def password_email(values: MailInput, request: Request):
        service.request_mail(values.email, "RESET", source_ip(request))
        return {"message": "若此信箱符合條件，重設信已排入寄送"}

    @app.post("/api/auth/verify")
    def verify(values: TokenInput, request: Request):
        throttle(request, "token", 60)
        return service.consume(values.token, session_token=token(request))

    @app.patch("/api/profile")
    def update_profile(values: ProfileInput, request: Request):
        service.update_profile(token(request), values)
        return {"ok": True}

    @app.get("/api/profiles/{user_id}")
    def public_profile(user_id: str):
        return service.profile(user_id)

    @app.patch("/api/account/name")
    def update_name(values: NameInput, request: Request):
        service.update_name(token(request), values)
        return {"ok": True}

    @app.post("/api/account/email-change")
    def email_change(values: EmailChangeInput, request: Request):
        throttle(request, "email-change", 30)
        service.request_email_change(token(request), values, source_ip(request))
        return {"ok": True}

    @app.post("/api/auth/reset-password")
    def reset_password(values: ResetInput, request: Request, response: Response):
        throttle(request, "token", 60)
        service.consume(values.token, values)
        response.delete_cookie(COOKIE, path="/api")
        return {"ok": True}

    @app.post("/api/events", status_code=201)
    def create_event(values: EventWrite, request: Request):
        return service.save_event(token(request), values.values, values.publish)

    @app.put("/api/events/{event_id}")
    def edit_event(event_id: str, values: EventWrite, request: Request):
        return service.save_event(token(request), values.values, values.publish, event_id, values.version)

    @app.post("/api/events/{event_id}/delete-draft")
    def delete_draft(event_id: str, values: ConfirmInput, request: Request):
        service.delete_draft(token(request), event_id, values.confirmed)
        return {"ok": True}

    @app.post("/api/events/{event_id}/cancel")
    def cancel_event(event_id: str, values: CancelEventInput, request: Request):
        service.cancel_event(token(request), event_id, values)
        return {"ok": True}

    @app.post("/api/events/{event_id}/close-registration")
    def close_registration(event_id: str, values: ConfirmInput, request: Request):
        service.close_registration(token(request), event_id, values.confirmed)
        return {"ok": True}

    @app.post("/api/room-codes/check")
    def check_room_code(values: RoomCheckInput, request: Request):
        throttle(request, "room", 60)
        return service.check_room_code(token(request), values.code, values.eventId)

    @app.post("/api/events/{event_id}/room-code")
    def change_room_code(event_id: str, values: RoomInput, request: Request):
        throttle(request, "room", 60)
        service.change_room_code(token(request), event_id, values.code)
        return {"ok": True}

    @app.post("/api/rooms/verify")
    def verify_room(values: RoomVerificationInput, request: Request):
        return service.verify_room(token(request), values.code)

    @app.post("/api/events/{event_id}/invitations/preview")
    def preview_invitee(event_id: str, values: MemberReference, request: Request):
        throttle(request, "invite", 60)
        return service.preview_invitee(token(request), event_id, values.reference)

    @app.post("/api/events/{event_id}/invitations", status_code=201)
    def invite(event_id: str, values: InviteSelection, request: Request):
        throttle(request, "invite", 60)
        return service.invite(token(request), event_id, values.userId)

    @app.post("/api/invitations/{invitation_id}/accept")
    def accept_invitation(invitation_id: str, request: Request):
        service.respond_invitation(token(request), invitation_id, "ACCEPTED")
        return {"ok": True}

    @app.post("/api/invitations/{invitation_id}/decline")
    def decline_invitation(invitation_id: str, request: Request):
        service.respond_invitation(token(request), invitation_id, "DECLINED")
        return {"ok": True}

    @app.post("/api/invitations/{invitation_id}/revoke")
    def revoke_invitation(invitation_id: str, request: Request):
        service.revoke_invitation(token(request), invitation_id)
        return {"ok": True}

    @app.post("/api/events/{event_id}/registrations", status_code=201)
    def apply(event_id: str, request: Request):
        return service.apply(token(request), event_id)

    @app.post("/api/registrations/{registration_id}/review")
    def review(registration_id: str, values: ReviewInput, request: Request):
        return {"status": service.review(token(request), registration_id, values.decision, values.reason)}

    @app.post("/api/registrations/{registration_id}/cancel")
    def cancel_registration(registration_id: str, values: CancelRegistrationInput, request: Request):
        return service.cancel_registration(token(request), registration_id, values)

    @app.post("/api/cancellation-requests/{request_id}/review")
    def review_cancel_request(request_id: str, values: CancelDecisionInput, request: Request):
        return {"status": service.resolve_cancel_request(token(request), request_id, values)}

    @app.post("/api/events/{event_id}/offers/preview")
    def preview_offer_member(event_id: str, values: MemberLookupInput, request: Request):
        throttle(request, "invite", 60)
        return service.preview_offer_member(token(request), event_id, values.reference)

    @app.post("/api/events/{event_id}/offers", status_code=201)
    def create_manual_offer(event_id: str, values: ManualOfferInput, request: Request):
        return service.create_manual_offer(token(request), event_id, values)

    @app.post("/api/offers/{offer_id}/accept")
    def accept_offer(offer_id: str, request: Request):
        return {"status": service.respond_offer(token(request), offer_id, True)}

    @app.post("/api/offers/{offer_id}/decline")
    def decline_offer(offer_id: str, request: Request):
        return {"status": service.respond_offer(token(request), offer_id, False)}

    @app.post("/api/events/{event_id}/check-in")
    def check_in_self(event_id: str, request: Request):
        return service.check_in_self(token(request), event_id)

    @app.post("/api/registrations/{registration_id}/check-in")
    def check_in_manual(registration_id: str, request: Request):
        return {"checkedAt": service.check_in_manual(token(request), registration_id)}

    @app.get("/api/board")
    def board(request: Request):
        return service.board(token(request))

    @app.post("/api/events/{event_id}/reviews", status_code=201)
    def create_share(event_id: str, values: ShareInput, request: Request):
        return {"id": service.create_share(token(request), event_id, values)}

    @app.put("/api/reviews/{review_id}")
    def update_share(review_id: str, values: ShareInput, request: Request):
        service.update_share(token(request), review_id, values)
        return {"ok": True}

    @app.post("/api/reviews/{review_id}/delete")
    def delete_share(review_id: str, request: Request):
        service.delete_share(token(request), review_id)
        return {"ok": True}

    @app.post("/api/events/{event_id}/repeat", status_code=201)
    def repeat_event(event_id: str, request: Request):
        return {"id": service.repeat_event(token(request), event_id)}

    @app.get("/api/notifications")
    def notifications(request: Request):
        t0 = time.perf_counter()
        with track_timing() as timing:
            payload = service.notifications(token(request))
        t1 = time.perf_counter()
        body = to_json(payload)
        t2 = time.perf_counter()
        header = (
            f"pool;dur={timing['pool_ms']:.2f}, "
            f"sql;dur={timing['sql_ms']:.2f};desc=\"q={timing['queries']}\", "
            f"serialize;dur={(t2 - t1) * 1000.0:.2f}, "
            f"app;dur={(t2 - t0) * 1000.0:.2f}"
        )
        return Response(content=body, media_type="application/json", headers={"Server-Timing": header})

    @app.post("/api/admin/events/lookup")
    def admin_event_lookup(values: MemberReference, request: Request):
        return service.lookup_governance_event(token(request), values.reference)

    @app.post("/api/admin/events/{event_id}/takedown")
    def admin_takedown(event_id: str, values: GovernanceInput, request: Request):
        service.take_down_event(token(request), event_id, values)
        return {"ok": True}

    @app.get("/api/admin/members/{user_id}/governance")
    def admin_member_governance(user_id: str, request: Request):
        return service.governance_member(token(request), user_id)

    @app.post("/api/admin/members/{user_id}/prepare-suspension")
    def admin_prepare(user_id: str, values: GovernanceInput, request: Request):
        return service.prepare_owner_suspension(token(request), user_id, values)

    @app.post("/api/admin/members/{user_id}/suspend")
    def admin_suspend(user_id: str, values: GovernanceInput, request: Request):
        return service.set_account_status(token(request), user_id, values, True)

    @app.post("/api/admin/members/{user_id}/restore")
    def admin_restore(user_id: str, values: GovernanceInput, request: Request):
        return service.set_account_status(token(request), user_id, values, False)

    @app.post("/api/admin/members/lookup")
    def admin_lookup(values: MemberReference, request: Request):
        return service.lookup_member(token(request), values.reference)

    @app.patch("/api/admin/members/{user_id}")
    def admin_correct(user_id: str, values: MemberCorrection, request: Request):
        return service.correct_member(token(request), user_id, values)

    @app.post("/api/notifications/read-all")
    def read_all(request: Request):
        service.mark_read(token(request))
        return {"ok": True}

    @app.post("/api/notifications/{notification_id}/read")
    def read_one(notification_id: str, request: Request):
        service.mark_read(token(request), notification_id)
        return {"ok": True}

    # Optional same-origin production serving after `npm run build`.
    frontend = frontend_directory or Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend.exists():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()
