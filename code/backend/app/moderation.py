"""Reports and stable administrative options (F23–F25)."""
import uuid
from sqlalchemy import select, text
from .domain import Input, StrictStr, StrictBool, require, clean, text_error, now, millis
from .governance import retry_deadlock


class ReportInput(Input):
    eventId: StrictStr | None = None
    reviewId: StrictStr | None = None
    reasonId: StrictStr
    explanation: StrictStr


class ReportDecision(Input):
    status: StrictStr
    result: StrictStr | None = None
    note: StrictStr = ""


class OptionInput(Input):
    name: StrictStr
    active: StrictBool = True
    targets: list[StrictStr] = []


class ModerationService:
    def option_rows(self, conn):
        stmt = text("""
            SELECT CAST('cat' AS CHAR(8)) AS kind, category_id AS id, name AS label,
                   is_active AS active, 0 AS to_event, 0 AS to_review
            FROM category
            UNION ALL
            SELECT 'reason', reason_id, title, is_active, applies_to_event, applies_to_review
            FROM report_reason
            ORDER BY kind, label
        """)
        categories, reasons = [], []
        for r in conn.execute(stmt):
            if r.kind == "cat":
                categories.append(dict(id=r.id, name=r.label, active=bool(r.active)))
            else:
                reasons.append(dict(
                    id=r.id, name=r.label, active=bool(r.active),
                    targets=(["EVENT"] if r.to_event else []) + (["REVIEW"] if r.to_review else []),
                ))
        return dict(categories=categories, reasons=reasons)

    def options(self):
        with self.db.engine.connect() as conn:
            return self.option_rows(conn)

    @retry_deadlock
    def save_option(self, token, kind, values, option_id=None):
        require(kind in ("categories", "reasons"), "找不到選項類型", 404)
        require(not text_error(values.name, 1, 30), "選項名稱須為 1～30 字", 422)
        targets = set(values.targets)
        require((kind == "categories" and not targets) or
                (kind == "reasons" and targets and targets <= {"EVENT", "REVIEW"}), "請選擇適用的檢舉目標", 422)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            table = self.t("category" if kind == "categories" else "report_reason")
            key = table.c.category_id if kind == "categories" else table.c.reason_id
            name = table.c.name if kind == "categories" else table.c.title
            before = conn.execute(select(table).where(key == option_id).with_for_update()).mappings().first() if option_id else None
            require(not option_id or before, "找不到選項", 404)
            require(not conn.scalar(select(key).where(name == clean(values.name), key != (option_id or ""))), "同類選項名稱已存在（含停用選項）", 409)
            data = {name.name: clean(values.name), "is_active": values.active}
            if kind == "reasons":
                data.update(applies_to_event="EVENT" in targets, applies_to_review="REVIEW" in targets)
            if option_id:
                conn.execute(table.update().where(key == option_id).values(**data))
            else:
                option_id = str(uuid.uuid4())
                conn.execute(table.insert().values(**{key.name: option_id}, **data))
            self.governance_audit(conn, actor, "CATEGORY" if kind == "categories" else "REPORT_REASON", option_id,
                                  "UPDATE_OPTION" if before else "CREATE_OPTION", dict(before) if before else {}, data,
                                  "維護活動分類" if kind == "categories" else "維護檢舉原因")
            return dict(id=option_id)

    @retry_deadlock
    def submit_report(self, token, values):
        require((values.eventId is None) != (values.reviewId is None), "請選擇恰一個檢舉目標", 422)
        require(1 <= len(values.eventId or values.reviewId or "") <= 128, "檢舉目標格式不正確", 422)
        require(not text_error(values.explanation, 1, 1000, True), "檢舉說明須為 1～1,000 字", 422)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            if values.reviewId:
                reviews = self.t("review")
                row = conn.execute(select(reviews).where(reviews.c.review_id == values.reviewId)).mappings().first()
                require(row, "找不到可檢舉的內容", 404)
                event = self.event_locked(conn, row["event_id"])
                row = conn.execute(select(reviews).where(reviews.c.review_id == values.reviewId).with_for_update()).mappings().one()
                require(row["delete_source"] == "NONE" and event["published_at"] and event["status"] != "TAKEN_DOWN", "找不到可檢舉的內容", 404)
            else:
                event = self.event_locked(conn, values.eventId)
                require(event["published_at"] and event["status"] != "TAKEN_DOWN" and self.has_access(conn, user, event), "找不到可檢舉的內容", 404)
            reasons = self.t("report_reason")
            reason = conn.execute(select(reasons).where(reasons.c.reason_id == values.reasonId).with_for_update()).mappings().first()
            require(reason and reason["is_active"] and reason["applies_to_review" if values.reviewId else "applies_to_event"], "請選擇有效的檢舉原因", 422)
            report_id = str(uuid.uuid4())
            conn.execute(self.t("report").insert().values(report_id=report_id, reporter_id=user["user_id"],
                         target_event_id=values.eventId, target_review_id=values.reviewId, reason_id=values.reasonId,
                         explanation=clean(values.explanation), status="PENDING", created_at=now()))
            return dict(id=report_id)

    def reports(self, token):
        with self.db.engine.begin() as conn:
            self.admin(conn, token)
            table, reasons, reviews, events, users = [self.t(t) for t in ("report", "report_reason", "review", "event", "user")]
            rows = conn.execute(select(table, reasons.c.title.label("reason_name"), reasons.c.is_active.label("reason_active"))
                                .join(reasons, reasons.c.reason_id == table.c.reason_id).order_by(table.c.created_at.desc(), table.c.report_id)).mappings().all()
            result = []
            for row in rows:
                review = conn.execute(select(reviews).where(reviews.c.review_id == row["target_review_id"])).mappings().first() if row["target_review_id"] else None
                event_id = row["target_event_id"] or review["event_id"]
                title = conn.scalar(select(events.c.title).where(events.c.event_id == event_id))
                result.append(dict(id=row["report_id"], eventId=row["target_event_id"], reviewId=row["target_review_id"], title=title,
                    reviewText=review["text"] if review else None, reviewRating=review["rating"] if review else None,
                    reviewDeleted=bool(review and review["delete_source"] != "NONE"),
                    reasonId=row["reason_id"], reasonName=row["reason_name"], reasonActive=bool(row["reason_active"]),
                    explanation=row["explanation"], status=row["status"], result=row["result"], note=row["handling_note"] or "",
                    createdAt=millis(row["created_at"]), handledAt=millis(row["handled_at"]), handledBy=row["handled_by"]))
            active_rows = conn.execute(
                select(reviews, events.c.title.label("event_title"), users.c.display_name.label("author_nickname"))
                .select_from(reviews.join(events, events.c.event_id == reviews.c.event_id).join(users, users.c.user_id == reviews.c.author_id))
                .where(reviews.c.delete_source == "NONE", events.c.deleted_at.is_(None),
                       events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN")
                .order_by(reviews.c.created_at.desc(), reviews.c.review_id)
            ).mappings().all()
            deleted_rows = conn.execute(
                select(reviews, events.c.title.label("event_title"), users.c.display_name.label("author_nickname"))
                .select_from(reviews.join(events, events.c.event_id == reviews.c.event_id).join(users, users.c.user_id == reviews.c.author_id))
                .where(reviews.c.delete_source != "NONE")
                .order_by(reviews.c.deleted_at.desc(), reviews.c.review_id)
            ).mappings().all()
            return dict(
                reports=result,
                activeReviews=[dict(id=r["review_id"], eventId=r["event_id"], eventTitle=r["event_title"],
                                    authorId=r["author_id"], authorNickname=r["author_nickname"],
                                    rating=r["rating"], text=r["text"], createdAt=millis(r["created_at"])) for r in active_rows],
                deletedReviews=[dict(id=r["review_id"], eventId=r["event_id"], eventTitle=r["event_title"],
                                     authorId=r["author_id"], authorNickname=r["author_nickname"],
                                     rating=r["rating"], text=r["text"], deleteSource=r["delete_source"],
                                     deleteReason=r["delete_reason"] or "", deletedAt=millis(r["deleted_at"])) for r in deleted_rows],
            )

    def admin_audit(self, token):
        with self.db.engine.connect() as conn:
            self.admin(conn, token)
            audits, users = self.t("audit_log"), self.t("user")
            rows = conn.execute(
                select(audits, users.c.display_name.label("actor_nickname"))
                .select_from(audits.outerjoin(users, users.c.user_id == audits.c.actor_id))
                .order_by(audits.c.occurred_at.desc(), audits.c.log_id)
                .limit(200)
            ).mappings().all()
            return dict(logs=[dict(
                id=r["log_id"],
                actorId=r["actor_id"],
                actorNickname=r["actor_nickname"] or r["actor_id"] or "系統",
                targetType=r["target_type"],
                targetId=r["target_id"],
                action=r["action"],
                legacyCombinedReopen=(r["action"] == "REOPEN_EVENT" and
                                      (r["before_state"] or {}).get("ownerId") !=
                                      (r["after_state"] or {}).get("ownerId")),
                outcome=r["outcome"],
                summary=r["summary"] or "",
                occurredAt=millis(r["occurred_at"]),
            ) for r in rows])

    @retry_deadlock
    def handle_report(self, token, report_id, values):
        require(values.status in ("PENDING", "IN_PROGRESS", "CLOSED"), "處理狀態不正確", 422)
        require(values.result in (None, "SUBSTANTIATED", "UNSUBSTANTIATED"), "結案判定不正確", 422)
        require(values.status != "CLOSED" or values.result, "結案須選擇成立或不成立", 422)
        require(not text_error(values.note, 1 if values.status == "CLOSED" else 0, 1000, True), "處理說明須為 0～1,000 字，結案時必填", 422)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            table = self.t("report")
            row = conn.execute(select(table).where(table.c.report_id == report_id).with_for_update()).mappings().first()
            require(row, "找不到檢舉案件", 404)
            after = dict(status=values.status, result=values.result, handling_note=clean(values.note))
            conn.execute(table.update().where(table.c.report_id == report_id).values(**after, handled_by=actor["user_id"], handled_at=now()))
            self.governance_audit(conn, actor, "REPORT", report_id, "HANDLE_REPORT",
                                  {k: row[k] for k in after}, after, clean(values.note))

    @retry_deadlock
    def remove_review(self, token, review_id, values):
        reason = self.governance_reason(values)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            table = self.t("review")
            row = conn.execute(select(table).where(table.c.review_id == review_id)).mappings().first()
            require(row, "找不到評價", 404)
            self.event_locked(conn, row["event_id"])
            row = conn.execute(select(table).where(table.c.review_id == review_id).with_for_update()).mappings().one()
            require(row["delete_source"] != "ADMIN", "評價已由管理員刪除", 409)
            conn.execute(table.update().where(table.c.review_id == review_id).values(delete_source="ADMIN", delete_reason=reason,
                         deleted_by=actor["user_id"], deleted_at=now()))
            self.governance_audit(conn, actor, "REVIEW", review_id, "REMOVE_REVIEW",
                                  {"deleteSource": row["delete_source"], "deletedBy": row["deleted_by"],
                                   "deletedAt": millis(row["deleted_at"]), "deleteReason": row["delete_reason"]},
                                  {"deleteSource": "ADMIN", "eventId": row["event_id"]}, reason)
