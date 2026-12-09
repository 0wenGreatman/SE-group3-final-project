import { useEffect, useLayoutEffect, useRef, useState } from "react";
import QRCode from "qrcode";
import { Announcements } from "../Announcements.jsx";
import { CohostManagement } from "../CohostManagement.jsx";
import { useRequestScope } from "../useRequestScope.js";
import {
  ArrowRight,
  ArrowUpRight,
  Ban,
  CopyPlus,
  Download,
  Eye,
  KeyRound,
  LoaderCircle,
  Lock,
  Pencil,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import {
  CATEGORIES,
  MINUTE,
  REGIONS,
  ROOM_CODE_ERROR,
  approvedCount,
  canCancelEvent,
  canCheckIn,
  canCloseEarly,
  canEdit,
  canManageInvitations,
  canReview,
  eventStatus,
  formatTime,
  freeSeats,
  hostTab,
  handedOverDraft,
  inviteeRows,
  isFull,
  isRoomCode,
  latestDeadline,
  length,
  manualOfferWindow,
  taipeiInput,
  validateEvent,
  waitlistRank,
} from "../domain.js";
import {
  Avatar,
  Back,
  Button,
  Dialog,
  Empty,
  Field,
  Notice,
  PageTitle,
  Status,
  go,
  images,
  useApp,
} from "../ui.jsx";

export function Hosting() {
  const { state, now, api, run } = useApp();
  const [filter, setFilter] = useState("ALL");
  const [deleting, setDeleting] = useState(null);
  const mine = state.events.filter(
    (e) =>
      e.ownerId === state.user?.id ||
      e.cohostIds.includes(state.user?.id) ||
      handedOverDraft(e, state.user?.id),
  );
  const rows = mine.filter((e) => filter === "ALL" || hostTab(e) === filter);
  const pending = state.registrations.filter(
    (r) =>
      r.status === "PENDING" &&
      mine.some((e) => e.id === r.eventId && canReview(e, now)),
  ).length;
  return (
    <>
      <PageTitle
        title="主辦工作台"
        subtitle={
          pending
            ? `有 ${pending} 筆報名等待你的回覆。`
            : "從一個想法開始，讓一場相聚發生。"
        }
        action={
          <a href="#/create" className="button primary">
            <Plus size={17} />
            建立活動
          </a>
        }
      />
      <div className="host-summary">
        <div>
          <span>我主辦的活動</span>
          <strong>{mine.length}</strong>
        </div>
        <div>
          <span>等待審核</span>
          <strong className={pending ? "accent-text" : ""}>
            {pending}
            <small>筆</small>
          </strong>
        </div>
        <div>
          <span>已核准參與者</span>
          <strong>
            {mine.reduce((n, e) => n + approvedCount(state, e.id), 0)}
            <small>人次</small>
          </strong>
        </div>
      </div>
      <div className="tabs">
        {[
          ["ALL", "全部活動"],
          ["PUBLISHED", "已發布"],
          ["DRAFT", "草稿"],
          ["CANCELLED", "已取消"],
        ].map(([key, label]) => (
          <button
            key={key}
            className={filter === key ? "active" : ""}
            onClick={() => setFilter(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {rows.length ? (
        <div className="host-events">
          {rows.map((e) => {
            const queue = state.registrations.filter(
              (r) => r.eventId === e.id && r.status === "PENDING",
            ).length;
            const handedOver = handedOverDraft(e, state.user?.id);
            return (
              <article className="host-event" key={e.id}>
                <img src={images[e.art] || images.custom} alt="" />
                <div>
                  <Status value={eventStatus(e, now)} />
                  <h2>{e.title}</h2>
                  <p>
                    {e.startAt ? formatTime(e.startAt) : "活動時間尚未設定"} ·{" "}
                    {e.region || "地區待設定"}
                  </p>
                  <small>
                    {e.approvalMode === "AUTO"
                      ? "自動核准"
                      : e.approvalMode === "MANUAL"
                        ? "人工審核"
                        : "審核方式待設定"}
                    {queue > 0 && canReview(e, now) && (
                      <span className="queue-label">{queue} 筆待審核</span>
                    )}
                  </small>
                  {handedOver && (
                    <p className="host-event-note">
                      這份草稿已由{" "}
                      {state.users.find((u) => u.id === e.ownerId)?.nickname ||
                        "其他主辦"}{" "}
                      接任，你只能刪除，不能再編輯。
                    </p>
                  )}
                </div>
                <div className="host-event-count">
                  <strong>{approvedCount(state, e.id)}</strong>
                  <span> / {e.capacity || "—"} 人</span>
                </div>
                <div className="host-event-actions">
                  {!e.publishedAt && e.createdBy === state.user?.id && (
                    <Button
                      ghost
                      className="compact"
                      onClick={() => setDeleting(e)}
                    >
                      <Trash2 size={15} />
                      刪除草稿
                    </Button>
                  )}
                  {!handedOver && (
                    <a
                      className="button secondary compact"
                      href={
                        e.publishedAt ? `#/hosting/${e.id}` : `#/edit/${e.id}`
                      }
                    >
                      {e.publishedAt ? "管理" : "繼續編輯"}
                      <ArrowRight size={15} />
                    </a>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : mine.length ? (
        <Empty title="這個分類目前沒有活動">
          切換到「全部活動」查看你主辦的其他活動。
        </Empty>
      ) : (
        <Empty
          icon={Plus}
          title="把你的點子，變成一場活動"
          action={
            <a href="#/create" className="button primary">
              建立第一場活動
            </a>
          }
        >
          先存成草稿也沒關係，準備好了再發布。
        </Empty>
      )}
      {deleting && (
        <Dialog title="刪除草稿" onClose={() => setDeleting(null)}>
          <p className="dialog-event">{deleting.title}</p>
          <p>
            刪除後，這份草稿會從主辦工作台移除，無法復原。草稿使用過的房間碼也不會再開放給其他活動使用。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setDeleting(null)}>
              保留草稿
            </Button>
            <Button
              danger
              onClick={async () => {
                const done = await run(
                  () => api.deleteDraft(deleting.id),
                  "草稿已刪除",
                );
                if (done !== false) setDeleting(null);
              }}
            >
              <Trash2 size={16} />
              確定刪除
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
function CheckInQrPanel({ event }) {
  const [image, setImage] = useState("");
  const url = `${location.origin}/#/checkin/${event.id}`;
  useEffect(() => {
    let current = true;
    QRCode.toDataURL(url, { width: 320, margin: 1 }).then((data) => {
      if (current) setImage(data);
    });
    return () => {
      current = false;
    };
  }, [url]);
  return (
    <section className="qr-panel">
      {image && <img src={image} alt={`${event.title} 的簽到 QR 碼`} />}
      <div>
        <h2>活動簽到 QR</h2>
        <p>
          簽到時間：{formatTime(event.startAt - 30 * MINUTE)} 至{" "}
          {formatTime(event.endAt)}。這段時間由系統固定，不能提早開放。
        </p>
        <p className="muted">
          只有已核准的參與者能用這個 QR 完成簽到，其他人掃了也不會取得資格。
        </p>
        {image && (
          <a
            className="button secondary compact"
            href={image}
            download={`checkin-${event.id}.png`}
          >
            <Download size={15} />
            下載 QR 碼
          </a>
        )}
      </div>
    </section>
  );
}
function RoomCodePanel({ event }) {
  const { state, now, api, refresh, toast } = useApp();
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const canChange =
    event.ownerId === state.user.id &&
    event.createdBy === state.user.id &&
    !!event.publishedAt &&
    canReview(event, now);
  const submit = async () => {
    if (!isRoomCode(code)) {
      setError(ROOM_CODE_ERROR);
      return;
    }
    setBusy(true);
    try {
      await api.changeRoomCode(event.id, code.trim());
      await refresh();
      toast("房間碼已更新，舊碼已失效");
      setOpen(false);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="room-panel">
      <div>
        <span>房間碼</span>
        <strong className="tabular">{event.roomCode || "尚未設定"}</strong>
        <small>把房間碼給夥伴，他們登入後輸入就能查看活動。</small>
      </div>
      {canChange && (
        <Button
          secondary
          className="compact"
          onClick={() => {
            setCode("");
            setError("");
            setOpen(true);
          }}
        >
          <KeyRound size={15} />
          更換房間碼
        </Button>
      )}
      {open && (
        <Dialog title="更換房間碼" onClose={() => setOpen(false)}>
          <p>
            舊碼會立即失效且不能再使用。待審核、候補中與已核准的人不用重新輸入，其他人需要新碼。
          </p>
          <Field
            label="新的房間碼 *"
            name="newRoomCode"
            value={code}
            errors={{ newRoomCode: error }}
            onChange={(e) => {
              setCode(e.target.value);
              setError("");
            }}
            inputMode="numeric"
            autoComplete="off"
            maxLength={6}
            hint="6 位數字，不能與任何用過的房間碼相同"
            autoFocus
          />
          <div className="dialog-actions">
            <Button secondary onClick={() => setOpen(false)}>
              取消
            </Button>
            <Button onClick={submit} disabled={busy}>
              確認更換
            </Button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
function ManualOfferPanel({ event }) {
  const { state, now, api, refresh, toast } = useApp();
  const [reference, setReference] = useState("");
  const [member, setMember] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const seats = freeSeats(state, event, now);
  const joins = (state.offers || []).filter(
    (o) => o.eventId === event.id && o.type === "MANUAL_JOIN",
  );
  const attempt = async (action) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (failure) {
      setMember(null);
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="invitation-panel">
      <h2>人工遞補</h2>
      <p className="muted">
        活動開始前 24
        小時起不再自動遞補。簽到開始前，你可以從下方候補名單挑人（不必照順序），或邀請一位會員加入；對方要在
        12 小時內（最晚簽到開始前）接受才會核准。
      </p>
      <p>
        目前空出 <strong>{Math.max(seats, 0)}</strong> 個名額。
      </p>
      {seats > 0 && (
        <form
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            attempt(async () =>
              setMember(
                await api.previewOfferMember(event.id, reference.trim()),
              ),
            );
          }}
        >
          <Field
            label="邀請會員加入：Email 或會員 ID"
            name="offerMember"
            type="text"
            disabled={busy}
            autoComplete="off"
            value={reference}
            errors={{ offerMember: error }}
            onChange={(e) => {
              setReference(e.target.value);
              setMember(null);
              setError("");
            }}
            hint="對象須為目前沒有有效報名、可以看到這場活動的會員。"
          />
          {member ? (
            <div className="actions">
              <span>
                要邀請 <strong>{member.nickname}</strong> 加入嗎？
              </span>
              <Button
                type="button"
                className="compact"
                disabled={busy}
                onClick={() =>
                  attempt(async () => {
                    await api.manualOffer(event.id, { userId: member.id });
                    await refresh();
                    toast(`已邀請 ${member.nickname}，等待對方接受`);
                    setReference("");
                    setMember(null);
                  })
                }
              >
                <UserPlus size={15} />
                確認邀請
              </Button>
            </div>
          ) : (
            <Button
              secondary
              type="submit"
              className="compact"
              disabled={busy || !reference.trim()}
            >
              查詢會員
            </Button>
          )}
        </form>
      )}
      {joins.length > 0 && (
        <ul>
          {joins.map((o) => (
            <li key={o.id}>
              <span className="person-cell">
                <Avatar
                  user={state.users.find((u) => u.id === o.inviteeId)}
                  small
                />
                {state.users.find((u) => u.id === o.inviteeId)?.nickname ||
                  "受邀會員"}
              </span>
              <span className="actions">
                {o.status === "OFFERED" && now < o.expiresAt ? (
                  <small className="muted">
                    {formatTime(o.expiresAt)} 前回覆
                  </small>
                ) : (
                  <Status
                    value={o.status === "ACCEPTED" ? "ACCEPTED" : "EXPIRED"}
                  >
                    {{
                      ACCEPTED: "已接受",
                      DECLINED: "已放棄",
                      CLOSED: "已關閉",
                    }[o.status] || "已過期"}
                  </Status>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
function InvitationPanel({ event }) {
  const { state, now, api, refresh, toast, run } = useApp();
  const [email, setEmail] = useState("");
  const [nickname, setNickname] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revoking, setRevoking] = useState(null);
  const rows = inviteeRows(state.invitations, event.id);
  const canManage =
    event.ownerId === state.user.id &&
    event.createdBy === state.user.id &&
    canManageInvitations(event, now);
  const attempt = async (action) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (failure) {
      setNickname("");
      setError(failure.fields?.email || failure.message);
    } finally {
      setBusy(false);
    }
  };
  const lookup = (e) => {
    e.preventDefault();
    attempt(async () =>
      setNickname(await api.previewInvitee(event.id, email.trim())),
    );
  };
  const send = () =>
    attempt(async () => {
      await api.invite(event.id, nickname.id);
      await refresh();
      toast(
        event.publishedAt
          ? `已邀請 ${nickname.nickname}`
          : `已將 ${nickname.nickname} 加入名單，發布後才會通知對方`,
      );
      setEmail("");
      setNickname("");
    });
  return (
    <section className="invitation-panel">
      <h2>邀請名單</h2>
      {canManage && (
        <form onSubmit={lookup} noValidate>
          <Field
            label="受邀者 Email 或會員 ID"
            name="inviteEmail"
            type="text"
            disabled={busy}
            autoComplete="off"
            value={email}
            errors={{ inviteEmail: error }}
            onChange={(e) => {
              setEmail(e.target.value);
              setNickname("");
              setError("");
            }}
            hint="請輸入完整 Email 或會員 ID，確認後邀請會綁定所選帳號。"
          />
          {nickname ? (
            <div className="actions">
              <span>
                要邀請 <strong>{nickname.nickname}</strong> 嗎？
              </span>
              <Button
                type="button"
                className="compact"
                onClick={send}
                disabled={busy}
              >
                <UserPlus size={15} />
                確認邀請
              </Button>
            </div>
          ) : (
            <Button
              secondary
              type="submit"
              className="compact"
              disabled={busy || !email.trim()}
            >
              查詢會員
            </Button>
          )}
        </form>
      )}
      {rows.length ? (
        <ul>
          {rows.map(({ latest: row, history }) => {
            const user = state.users.find((u) => u.id === row.inviteeId);
            return (
              <li key={row.inviteeId}>
                <span className="person-cell">
                  <Avatar user={user} small />
                  {user?.nickname}
                </span>
                <span className="actions">
                  <Status value={row.status} />
                  {canManage && ["ISSUED", "ACCEPTED"].includes(row.status) && (
                    <Button
                      secondary
                      className="compact"
                      onClick={() => setRevoking({ row, user })}
                    >
                      撤銷
                    </Button>
                  )}
                </span>
                {history.length > 0 && (
                  <details className="invitation-history">
                    <summary>邀請紀錄（共 {history.length + 1} 次）</summary>
                    <ol>
                      {[row, ...history].map((item) => (
                        <li key={item.id}>
                          <span className="muted">{formatTime(item.issuedAt)} 邀請</span>
                          <Status value={item.status} />
                        </li>
                      ))}
                    </ol>
                  </details>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="muted">還沒有邀請任何人。</p>
      )}
      {revoking && (
        <Dialog title="撤銷這筆邀請" onClose={() => setRevoking(null)}>
          <p>
            撤銷後，{revoking.user?.nickname}
            會失去這場活動的存取資格，已成立的報名也會取消，並收到站內通知。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setRevoking(null)}>
              取消
            </Button>
            <Button
              onClick={async () => {
                await run(
                  () => api.revokeInvitation(revoking.row.id),
                  "邀請已撤銷",
                );
                setRevoking(null);
              }}
            >
              確認撤銷
            </Button>
          </div>
        </Dialog>
      )}
    </section>
  );
}
export function ManageEvent({ id }) {
  const { state, now, api, run } = useApp();
  const [filter, setFilter] = useState("ALL");
  const [query, setQuery] = useState("");
  const [review, setReview] = useState(null);
  const [checking, setChecking] = useState(null);
  const [repeating, setRepeating] = useState(false);
  const [cancelStep, setCancelStep] = useState(0);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelError, setCancelError] = useState("");
  const [closeStep, setCloseStep] = useState(0);
  const [cancelReview, setCancelReview] = useState(null);
  const [offering, setOffering] = useState(null);
  const [reviewNote, setReviewNote] = useState("");
  const [noteError, setNoteError] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const event = state.events.find((e) => e.id === id);
  if (!event || ![event.ownerId, ...event.cohostIds].includes(state.user?.id))
    return (
      <Empty icon={ShieldCheck} title="無法管理這場活動">
        你沒有這場活動的管理權限。
      </Empty>
    );
  const all = state.registrations.filter((r) => r.eventId === id);
  const requestOf = (row) =>
    (state.cancellationRequests || []).find(
      (q) => q.registrationId === row.id && q.status === "PENDING",
    );
  const openRequests = all.filter(requestOf).length;
  const heldOffer = (row) =>
    (state.offers || []).find(
      (o) =>
        o.registrationId === row.id &&
        o.status === "OFFERED" &&
        now < o.expiresAt,
    );
  const submitCancelReview = async () => {
    const note = reviewNote.trim();
    if ((cancelReview.decision === "REJECTED" && !note) || length(note) > 500) {
      setNoteError(
        cancelReview.decision === "REJECTED"
          ? "請填寫 1～500 字的拒絕說明"
          : "說明最多 500 字",
      );
      return;
    }
    const result = await run(
      () =>
        api.reviewCancelRequest(
          cancelReview.request.id,
          cancelReview.decision,
          reviewNote,
        ),
      cancelReview.decision === "APPROVED"
        ? "已核准取消，名額已釋出"
        : "已拒絕取消申請，報名維持有效",
    );
    if (result) setCancelReview(null);
  };
  const rows = all.filter(
    (r) =>
      (filter === "ALL" || r.status === filter) &&
      state.users.find((u) => u.id === r.userId)?.nickname.includes(query),
  );
  const submit = async () => {
    if (
      review.decision === "REJECTED" &&
      (!reason.trim() || length(reason.trim()) > 500)
    ) {
      setError("請填寫 1～500 字的拒絕原因");
      return;
    }
    const result = await run(
      () => api.review(review.row.id, review.decision, reason),
      "審核完成，已通知報名者",
    );
    if (result) setReview(null);
  };
  return (
    <>
      <Back href="#/hosting">返回主辦工作台</Back>
      <PageTitle
        title={event.title}
        subtitle={`${formatTime(event.startAt)} · ${event.region}`}
        action={
          <div className="actions">
            <a className="button secondary compact" href={`#/events/${id}`}>
              <Eye size={15} />
              活動頁
            </a>
            {canEdit(event, now) && (
              <a className="button secondary compact" href={`#/edit/${id}`}>
                <Pencil size={15} />
                編輯活動
              </a>
            )}
            {event.ownerId === state.user.id && event.publishedAt && (
              <Button
                secondary
                className="compact"
                onClick={() => setRepeating(true)}
              >
                <CopyPlus size={15} />
                再辦一次
              </Button>
            )}
            {event.ownerId === state.user.id &&
              event.createdBy === state.user.id &&
              canCloseEarly(event, now) && (
                <Button
                  secondary
                  className="compact"
                  onClick={() => setCloseStep(1)}
                >
                  <Lock size={15} />
                  提前截止報名
                </Button>
              )}
            {event.ownerId === state.user.id && canCancelEvent(event, now) && (
              <Button
                danger
                className="compact"
                onClick={() => {
                  setCancelReason("");
                  setCancelError("");
                  setCancelStep(1);
                }}
              >
                <Ban size={15} />
                取消活動
              </Button>
            )}
          </div>
        }
      />
      <CohostManagement key={id} event={event} />
      {event.publishedAt && <Announcements key={`announcements-${id}`} event={event} />}
      <div className="host-summary">
        <div>
          <span>{event.capacity == null ? "已核准" : "已核准 / 容量"}</span>
          <strong>
            {approvedCount(state, id)}
            <small>
              {event.capacity == null ? "人" : `/ ${event.capacity} 人`}
            </small>
          </strong>
        </div>
        <div>
          <span>待審核</span>
          <strong>
            {all.filter((r) => r.status === "PENDING").length}
            <small>筆</small>
          </strong>
        </div>
        <div>
          <span>候補中</span>
          <strong>
            {all.filter((r) => r.status === "WAITLISTED").length}
            <small>人</small>
          </strong>
        </div>
        <div>
          <span>已簽到</span>
          <strong>
            {all.filter((r) => r.checkedInAt).length}
            <small>/ {all.filter((r) => r.status === "APPROVED").length} 人</small>
          </strong>
        </div>
      </div>
      {event.status === "CANCELLED" && (
        <Notice error>
          這場活動已於 {formatTime(event.cancelledAt, { year: "numeric" })}{" "}
          取消。原因：{event.cancelReason}
          <br />
          報名紀錄會保留，但不能再編輯、審核、簽到或發送邀請；需要改期時可以用「再辦一次」建立新活動。
        </Notice>
      )}
      {event.registrationClosedEarlyAt && event.status !== "CANCELLED" && (
        <Notice>
          報名已於{" "}
          {formatTime(event.registrationClosedEarlyAt, { year: "numeric" })}{" "}
          提前截止（原訂截止：{formatTime(event.regEndAt)}），不會再開放報名。
        </Notice>
      )}
      {event.publishedAt && event.status !== "CANCELLED" && (
        <CheckInQrPanel event={event} />
      )}
      {event.visibility === "PRIVATE_ROOM" && <RoomCodePanel event={event} />}
      {event.visibility === "INVITATION_ONLY" && (
        <InvitationPanel event={event} />
      )}
      {manualOfferWindow(event, now) && <ManualOfferPanel event={event} />}
      {openRequests > 0 && (
        <Notice>
          有 {openRequests}{" "}
          筆取消申請等待回覆。未在期限前回覆的申請，會自動核准並釋出名額。
        </Notice>
      )}
      {!canReview(event, now) && event.status !== "CANCELLED" && (
        <Notice>
          目前不能審核報名。簽到開啟後，待審與候補紀錄會保留，但不能再核准。
        </Notice>
      )}
      <div className="list-heading">
        <h2>報名名單</h2>
        <label className="mini-search">
          <Search size={16} />
          <input
            aria-label="搜尋報名者暱稱"
            placeholder="搜尋暱稱"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
      </div>
      <div className="tabs">
        {[
          ["ALL", "全部"],
          ["PENDING", "待審核"],
          ["APPROVED", "已核准"],
          ["WAITLISTED", "候補中"],
          ["REJECTED", "未通過"],
          ["CANCELLED", "已取消"],
        ].map(([key, label]) => (
          <button
            key={key}
            className={filter === key ? "active" : ""}
            onClick={() => setFilter(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {rows.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>報名者</th>
                <th>報名時間</th>
                <th>狀態</th>
                <th>審核操作</th>
                <th>簽到</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const user = state.users.find((u) => u.id === row.userId);
                return (
                  <tr key={row.id}>
                    <td>
                      <div className="person-cell">
                        <Avatar user={user} />
                        <div>
                          <strong>
                            {user.nickname}{" "}
                            <span className="muted">/ {user.name}</span>
                          </strong>
                          <small>{user.email}</small>
                          <small>
                            {
                              { MALE: "男", FEMALE: "女", OTHER: "其它" }[
                                user.gender
                              ]
                            }
                          </small>
                        </div>
                      </div>
                    </td>
                    <td className="tabular">{formatTime(row.appliedAt)}</td>
                    <td>
                      <Status value={row.status} />
                      {row.status === "WAITLISTED" &&
                        (heldOffer(row) ? (
                          <small className="block muted">
                            名額保留中・{formatTime(heldOffer(row).expiresAt)}{" "}
                            前回覆
                          </small>
                        ) : (
                          <small className="block muted">
                            順位 {waitlistRank(state, row)}
                          </small>
                        ))}
                    </td>
                    <td>
                      {requestOf(row) ? (
                        <div>
                          <Status value="PENDING">申請取消</Status>
                          <small className="block muted preserve-lines">
                            {requestOf(row).reason}
                          </small>
                          <small className="block muted">
                            {formatTime(requestOf(row).deadlineAt)}{" "}
                            前未回覆將自動核准
                          </small>
                          <div className="actions">
                            <Button
                              secondary
                              className="compact"
                              onClick={() => {
                                setCancelReview({
                                  row,
                                  request: requestOf(row),
                                  decision: "REJECTED",
                                });
                                setReviewNote("");
                                setNoteError("");
                              }}
                            >
                              拒絕取消
                            </Button>
                            <Button
                              className="compact"
                              onClick={() => {
                                setCancelReview({
                                  row,
                                  request: requestOf(row),
                                  decision: "APPROVED",
                                });
                                setReviewNote("");
                                setNoteError("");
                              }}
                            >
                              同意取消
                            </Button>
                          </div>
                        </div>
                      ) : row.status === "WAITLISTED" &&
                        !row.closedResult &&
                        !heldOffer(row) &&
                        manualOfferWindow(event, now) &&
                        freeSeats(state, event, now) > 0 ? (
                        <Button
                          className="compact"
                          onClick={() => setOffering({ row, user })}
                        >
                          邀請遞補
                        </Button>
                      ) : row.status === "PENDING" && canReview(event, now) ? (
                        <div className="actions">
                          <Button
                            secondary
                            className="compact"
                            onClick={() => {
                              setReview({ row, decision: "REJECTED" });
                              setReason("");
                              setError("");
                            }}
                          >
                            拒絕
                          </Button>
                          <Button
                            className="compact"
                            onClick={() => {
                              setReview({ row, decision: "APPROVED" });
                              setError("");
                            }}
                          >
                            核准
                          </Button>
                        </div>
                      ) : (
                        <span className="muted">
                          {row.reason ||
                            (row.status === "PENDING" ? "已關閉" : "—")}
                        </span>
                      )}
                    </td>
                    <td>
                      {row.checkedInAt ? (
                        <>
                          <Status value="APPROVED">已簽到</Status>
                          <small className="block muted tabular">
                            {formatTime(row.checkedInAt)} ·{" "}
                            {row.checkInMethod === "MANUAL" ? "人工" : "自助"}
                          </small>
                        </>
                      ) : row.status !== "APPROVED" ? (
                        <span className="muted">—</span>
                      ) : canCheckIn(event, now) ? (
                        <Button
                          secondary
                          className="compact"
                          onClick={() => setChecking({ row, user })}
                        >
                          人工簽到
                        </Button>
                      ) : (
                        <span className="muted">未簽到</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty icon={Users} title="目前沒有符合條件的報名">
          有新的申請時，就能在這裡查看與處理。
        </Empty>
      )}
      <p className="privacy-note">
        <ShieldCheck size={15} />
        報名資料僅供本場活動管理；不提供參與者生日。
      </p>
      {cancelStep === 1 && (
        <Dialog title="取消活動" onClose={() => setCancelStep(0)}>
          <p className="dialog-event">{event.title}</p>
          <p>取消後會：</p>
          <ul className="dialog-list">
            <li>停止報名，待審核、候補中與已核准的報名都會改為「已取消」</li>
            <li>還沒回覆的邀請一併失效</li>
            <li>通知報名者、受邀者與共同主辦，並附上取消原因</li>
            <li>保留報名紀錄；活動不能再編輯、審核或簽到</li>
          </ul>
          <Field
            label="取消原因"
            name="cancel-reason"
            errors={{ "cancel-reason": cancelError }}
            hint="必填，1～500 字，會顯示給報名者"
          >
            <textarea
              id="cancel-reason"
              rows={3}
              value={cancelReason}
              onChange={(e) => {
                setCancelReason(e.target.value);
                setCancelError("");
              }}
            />
          </Field>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCancelStep(0)}>
              先不要
            </Button>
            <Button
              danger
              onClick={() => {
                const text = cancelReason.trim();
                if (!text || length(text) > 500) {
                  setCancelError("請填寫 1～500 字的取消原因");
                  return;
                }
                setCancelStep(2);
              }}
            >
              下一步
            </Button>
          </div>
        </Dialog>
      )}
      {cancelStep === 2 && (
        <Dialog title="確定要取消這場活動？" onClose={() => setCancelStep(0)}>
          <p className="dialog-event">{event.title}</p>
          <Notice error>取消後無法復原，也不能重新開放報名。</Notice>
          <p className="muted preserve-lines">取消原因：{cancelReason.trim()}</p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCancelStep(1)}>
              返回修改
            </Button>
            <Button
              danger
              onClick={async () => {
                const done = await run(
                  () => api.cancelEvent(id, cancelReason),
                  "活動已取消，已通知相關會員",
                );
                if (done !== false) setCancelStep(0);
              }}
            >
              <Ban size={16} />
              確定取消活動
            </Button>
          </div>
        </Dialog>
      )}
      {closeStep === 1 && (
        <Dialog title="提前截止報名" onClose={() => setCloseStep(0)}>
          <p className="dialog-event">{event.title}</p>
          <p>
            原訂報名截止：{formatTime(event.regEndAt)}。提前截止後會立即停止接受新的報名。
          </p>
          <ul className="dialog-list">
            <li>已核准、待審核與候補中的報名不受影響，仍可照常審核</li>
            <li>截止後不能重新開放，也不能再延後截止時間</li>
          </ul>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCloseStep(0)}>
              先不要
            </Button>
            <Button onClick={() => setCloseStep(2)}>下一步</Button>
          </div>
        </Dialog>
      )}
      {closeStep === 2 && (
        <Dialog title="確定要提前截止報名？" onClose={() => setCloseStep(0)}>
          <p className="dialog-event">{event.title}</p>
          <Notice error>截止後無法重新開放報名。</Notice>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCloseStep(1)}>
              返回
            </Button>
            <Button
              onClick={async () => {
                const done = await run(
                  () => api.closeRegistration(id),
                  "已提前截止報名",
                );
                if (done !== false) setCloseStep(0);
              }}
            >
              <Lock size={16} />
              確定截止
            </Button>
          </div>
        </Dialog>
      )}
      {repeating && (
        <Dialog title="再辦一次" onClose={() => setRepeating(false)}>
          <p>
            會建立一份新的草稿，複製名稱、介紹、地點、類型、分類、存取與審核方式、人數上限、共同主辦和指定名單。
          </p>
          <p className="muted">
            活動與報名時間需要重新填寫；私人活動要設定新的房間碼。報名、簽到和評價不會複製，新名單的邀請要到發布後才會通知。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setRepeating(false)}>
              取消
            </Button>
            <Button
              onClick={async () => {
                const newId = await run(
                  () => api.repeatEvent(id),
                  "已建立新的草稿，請填寫時間後發布",
                );
                setRepeating(false);
                if (newId) go(`/edit/${newId}`);
              }}
            >
              建立草稿
            </Button>
          </div>
        </Dialog>
      )}
      {checking && (
        <Dialog title="確認人工簽到" onClose={() => setChecking(null)}>
          <p>
            要替 {checking.user?.nickname}
            記錄簽到嗎？系統會保留操作者與時間，完成後不能取消。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setChecking(null)}>
              取消
            </Button>
            <Button
              onClick={async () => {
                await run(
                  () => api.manualCheckIn(checking.row.id),
                  "已完成人工簽到",
                );
                setChecking(null);
              }}
            >
              確認簽到
            </Button>
          </div>
        </Dialog>
      )}
      {offering && (
        <Dialog title="邀請遞補" onClose={() => setOffering(null)}>
          <p className="dialog-event">{offering.user?.nickname}</p>
          <p>
            會為這位候補保留一個名額，對方要在 12
            小時內（最晚簽到開始前）接受才會核准；放棄或逾期就退出候補。人工遞補可以不照候補順序。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setOffering(null)}>
              返回
            </Button>
            <Button
              onClick={async () => {
                const done = await run(
                  () =>
                    api.manualOffer(id, { registrationId: offering.row.id }),
                  `已邀請 ${offering.user?.nickname} 遞補`,
                );
                if (done !== false) setOffering(null);
              }}
            >
              確認邀請
            </Button>
          </div>
        </Dialog>
      )}
      {cancelReview && (
        <Dialog
          title={
            cancelReview.decision === "APPROVED"
              ? "同意取消報名"
              : "拒絕取消申請"
          }
          onClose={() => setCancelReview(null)}
        >
          <p className="dialog-event">
            {
              state.users.find((u) => u.id === cancelReview.row.userId)
                ?.nickname
            }
            ：{cancelReview.request.reason}
          </p>
          <p>
            {cancelReview.decision === "APPROVED"
              ? "同意後，這筆報名會取消並釋出名額。"
              : "拒絕後報名維持有效，這筆報名不能再次申請取消。請說明原因，報名者會收到這段內容。"}
          </p>
          <Field
            label={
              cancelReview.decision === "APPROVED" ? "說明（選填）" : "拒絕說明"
            }
            name="cancel-note"
            errors={{ "cancel-note": noteError }}
            hint={
              cancelReview.decision === "APPROVED"
                ? "最多 500 字"
                : "必填，1～500 字"
            }
          >
            <textarea
              id="cancel-note"
              rows={3}
              value={reviewNote}
              onChange={(e) => {
                setReviewNote(e.target.value);
                setNoteError("");
              }}
            />
          </Field>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCancelReview(null)}>
              返回
            </Button>
            <Button
              danger={cancelReview.decision === "APPROVED"}
              onClick={submitCancelReview}
            >
              {cancelReview.decision === "APPROVED"
                ? "確認同意取消"
                : "確認拒絕"}
            </Button>
          </div>
        </Dialog>
      )}
      {review && (
        <Dialog
          title={
            review.decision === "REJECTED"
              ? "拒絕這筆報名"
              : isFull(event, approvedCount(state, id))
                ? "審核通過並加入候補"
                : "核准這筆報名"
          }
          onClose={() => setReview(null)}
        >
          <p>
            {review.decision === "REJECTED"
              ? "請說明原因，報名者會收到這段內容。"
              : isFull(event, approvedCount(state, id))
                ? "目前正取已額滿，通過後會加入候補，尚未取得正式名額。"
                : "確認後即正式加入，系統會傳送站內通知。"}
          </p>
          {review.decision === "REJECTED" && (
            <Field label="拒絕原因" name="reason" errors={{ reason: error }}>
              <textarea
                id="reason"
                rows={4}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                autoFocus
              />
            </Field>
          )}
          <div className="dialog-actions">
            <Button secondary onClick={() => setReview(null)}>
              取消
            </Button>
            <Button onClick={submit}>
              確認{review.decision === "REJECTED" ? "拒絕" : "核准"}
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
// Form fields in page order, so the error next to the buttons can name what is wrong and jump to it.
const EDITOR_FIELDS = [
  ["title", "活動名稱"],
  ["description", "活動介紹"],
  ["type", "活動類型"],
  ["visibility", "存取模式"],
  ["roomCode", "六位房間碼"],
  ["categories", "活動分類"],
  ["region", "活動地區"],
  ["location", "活動地點"],
  ["startAt", "活動開始"],
  ["endAt", "活動結束"],
  ["regStartAt", "報名開始"],
  ["regEndAt", "報名截止"],
  ["capacity", "人數上限"],
  ["approvalMode", "審核方式"],
];

const editorFieldValue = (form, key) => {
  if (key === "categories") return [...form.categories].sort().join(",");
  if (key === "roomCode" && form.visibility !== "PRIVATE_ROOM") return "";
  if (key === "capacity" && form.visibility === "INVITATION_ONLY") return "";
  return String(form[key] ?? "");
};

export function EventEditor({ id }) {
  const { state, now, api, refresh, toast, editorGuard, commitNavigation } = useApp();
  const original = state.events.find((e) => e.id === id);
  const categoryOptions = state.options?.categories ?? CATEGORIES;
  const selectableCategories = categoryOptions.filter(c => c.active !== false || (original?.publishedAt && original.categories.includes(c.id)));
  // The form keeps the version it was loaded from; saving sends it back (optimistic lock).
  const fromEvent = (event) => ({
    ...event,
    type: event.type || "SOCIAL",
    approvalMode: event.approvalMode || "AUTO",
    capacity: event.capacity ?? "",
    ...Object.fromEntries(
      ["startAt", "endAt", "regStartAt", "regEndAt"].map((k) => [
        k,
        event[k] ? taipeiInput(event[k]) : "",
      ]),
    ),
  });
  const [values, setValues] = useState(() =>
    original
      ? fromEvent(original)
      : {
          title: "",
          description: "",
          location: "",
          region: "",
          categories: [],
          type: "SOCIAL",
          visibility: "PUBLIC",
          roomCode: "",
          approvalMode: "AUTO",
          capacity: "",
          startAt: "",
          endAt: "",
          regStartAt: "",
          regEndAt: "",
        },
  );
  const [baseline, setBaseline] = useState(values);
  const [departure, setDeparture] = useState(null);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const requestScope = useRequestScope();
  const [reviewing, setReviewing] = useState(false);
  // Another host saved first: offer to load their version instead of overwriting it.
  const [stale, setStale] = useState(false);
  const [reloading, setReloading] = useState(false);
  const dirty = values !== baseline && EDITOR_FIELDS.some(([key]) =>
    editorFieldValue(values, key) !== editorFieldValue(baseline, key),
  );
  const locked = !!original?.publishedAt;
  useLayoutEffect(() => {
    editorGuard.current = {
      protecting: dirty || busy,
      requestLeave(leave, stay) {
        if (saving.current) {
          stay?.();
          return true;
        }
        if (!dirty) return false;
        setDeparture({ leave, stay });
        return true;
      },
      returnedToEditor() {
        if (!saving.current) setDeparture((pending) => pending?.stay ? null : pending);
      },
    };
    return () => { editorGuard.current = null; };
  }, [busy, dirty, editorGuard]);
  useEffect(() => {
    if (!dirty && !busy) return;
    const warn = (event) => {
      event.preventDefault();
      event.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [busy, dirty]);
  useEffect(() => {
    if (!reloading || !original || original.version === values.version) return;
    const latest = fromEvent(original);
    setValues(latest);
    setBaseline(latest);
    setErrors({});
    setError("");
    setStale(false);
    setReloading(false);
    toast("已載入最新的活動內容，請重新確認後再儲存");
  }, [reloading, original]);
  const reload = async () => {
    setReloading(true);
    try {
      await refresh({ quiet: true });
    } catch (e) {
      setReloading(false);
      setError(e.message);
    }
  };
  const previewHeading = useRef(null);
  const publishButton = useRef(null);
  const errorSummary = useRef(null);
  const focusError = useRef(false);
  const previousReviewing = useRef(false);
  useEffect(() => {
    if (reviewing) previewHeading.current?.focus();
    else if (previousReviewing.current) publishButton.current?.focus();
    previousReviewing.current = reviewing;
  }, [reviewing]);
  useEffect(() => {
    if (focusError.current && errorSummary.current) {
      focusError.current = false;
      errorSummary.current.focus();
    }
  });
  const update = (k, v) => {
    setValues((s) => ({ ...s, [k]: v }));
    setErrors((s) => ({ ...s, [k]: "" }));
    setError("");
  };
  // Each change of the start sets the deadline to its latest allowed time, replacing an earlier manual choice; the
  // host can still move it earlier afterwards. Only this change recalculates, so an opened draft keeps its saved one.
  const changeStart = (value) => {
    const deadline = latestDeadline(value);
    setValues((s) => ({ ...s, startAt: value, ...(deadline && { regEndAt: deadline }) }));
    setErrors((s) => ({ ...s, startAt: "", ...(deadline && { regEndAt: "" }) }));
    setError("");
  };
  const save = async (publish, pendingDeparture) => {
    if (saving.current) return;
    const sequence = requestScope.current.sequence;
    const isCurrent = () => requestScope.current.active && requestScope.current.sequence === sequence;
    saving.current = true;
    setBusy(true);
    setError("");
    try {
      const saved = await api.saveEvent(values, id, publish);
      if (!isCurrent()) return;
      if (!pendingDeparture) {
        // Normal save opens the detail or hosting page, which reads the snapshot.
        await refresh({ quiet: true }).catch(() => {});
        if (!isCurrent()) return;
      }
      toast(
        locked
          ? "活動已更新"
          : publish
            ? "活動已發布，邀請大家一起參加吧"
            : saved.roomCodeTaken
              ? `草稿已儲存，但房間碼 ${values.roomCode.trim()} 已被使用，沒有保留；發布前請換一組。`
              : "草稿已儲存",
      );
      const savedDestination = publish || locked ? `/events/${saved.id}` : "/hosting";
      setBaseline(values);
      setDeparture(null);
      if (pendingDeparture) pendingDeparture.leave(savedDestination);
      else commitNavigation(savedDestination);
    } catch (e) {
      if (!isCurrent()) return;
      setDeparture(null);
      pendingDeparture?.stay?.();
      setReviewing(false);
      setStale(e.status === 409 && !!e.fields?.version);
      setErrors(e.fields || {});
      setError(e.message);
      showError();
    } finally {
      saving.current = false;
      if (isCurrent()) setBusy(false);
    }
  };
  // The error sits next to the buttons, where the host just clicked, instead of at the top of a long form.
  const showError = () => { focusError.current = true; };
  const jumpTo = (key) => {
    const target =
      key === "categories"
        ? document.querySelector("#categories input")
        : document.getElementById(key);
    target?.scrollIntoView({ block: "center" });
    target?.focus({ preventScroll: true });
  };
  const problems = EDITOR_FIELDS.filter(([key]) => errors[key]);
  if (
    id &&
    (!original ||
      ![original.ownerId, ...original.cohostIds].includes(state.user?.id))
  )
    return <Empty title="無法編輯這場活動">你沒有此活動的編輯權限。</Empty>;
  const disabled = original && !canEdit(original, now);
  const continueEditing = () => {
    if (saving.current) return;
    setDeparture(null);
    departure.stay?.();
  };
  const leaveDialog = departure && (
    <Dialog title="活動內容尚未儲存" onClose={continueEditing}>
      <p>{locked ? "是否儲存變更後離開？" : "是否儲存草稿後離開？"}</p>
      <div className="actions dialog-actions">
        <Button secondary disabled={saving.current} onClick={continueEditing}>繼續編輯</Button>
        <Button secondary disabled={saving.current} onClick={() => {
          setDeparture(null);
          departure.leave();
        }}>放棄並離開</Button>
        <Button disabled={busy} onClick={() => save(locked, departure)}>
          {busy ? "儲存中…" : locked ? "儲存變更並離開" : "儲存草稿並離開"}
        </Button>
      </div>
    </Dialog>
  );
  const bind = (key) => ({
    value: values[key],
    onChange: (e) => update(key, e.target.value),
    errors,
    name: key,
  });
  if (reviewing) return <><Back href="#/hosting">返回主辦工作台</Back><div className="page-title"><h1 ref={previewHeading} tabIndex={-1}>確認活動資訊</h1><p>請確認以下資訊，正式發布後時間、存取模式與審核方式將鎖定。</p></div>
    <section className="form-section"><h2>{values.title}</h2><p className="preserve-lines">{values.description}</p>
      <dl><dt>活動地點</dt><dd>{values.region} · {values.location}</dd><dt>活動類型與分類</dt><dd>{values.type === "SOCIAL" ? "社交揪團" : "正式活動"} · {values.categories.map(id => categoryOptions.find(c => c.id === id)?.name).join("、")}</dd>
      <dt>活動時間（台灣時間）</dt><dd>{values.startAt.replace("T", " ")} ～ {values.endAt.replace("T", " ")}</dd><dt>報名期間</dt><dd>{values.regStartAt.replace("T", " ")} ～ {values.regEndAt.replace("T", " ")}</dd>
      <dt>存取模式</dt><dd>{{ PUBLIC: "公開", PRIVATE_ROOM: "私人房間", INVITATION_ONLY: "指定名單" }[values.visibility]}{values.visibility === "PRIVATE_ROOM" && ` · 房間碼 ${values.roomCode}`}</dd><dt>審核方式與人數</dt><dd>{values.approvalMode === "AUTO" ? "自動核准" : "人工審核"} · {values.visibility === "INVITATION_ONLY" ? "指定名單，不設容量" : `${values.capacity} 人`}</dd></dl>
      {values.visibility === "INVITATION_ONLY" && <p>邀請名單：{state.invitations.filter(i => i.eventId === id && i.status !== "REVOKED").map(i => state.users.find(u => u.id === i.inviteeId)?.nickname).join("、") || "尚未加入邀請"}</p>}
      {values.visibility !== "INVITATION_ONLY" && !locked && state.invitations.some(i => i.eventId === id && i.status !== "REVOKED") && <Notice>這份草稿先前加入的邀請名單只適用於指定名單活動，以目前的存取模式發布後會作廢，受邀者不會收到通知。</Notice>}
      <div className="actions"><Button secondary disabled={busy} onClick={() => setReviewing(false)}>返回編輯</Button><Button disabled={busy} onClick={() => save(true)}>確認資訊並發布</Button></div>
    </section>{leaveDialog}</>;
  return (
    <>
      <Back href="#/hosting">返回主辦工作台</Back>
      <PageTitle
        title={id ? "編輯活動" : "一起，從你的想法開始"}
        subtitle={
          locked
            ? "更新活動資訊，讓參與者準備好下一次相聚。"
            : "一場散步、一次分享，都值得有人一起。"
        }
      />
      {original?.visibility === "INVITATION_ONLY" ? (
        <InvitationPanel event={original} />
      ) : (
        values.visibility === "INVITATION_ONLY" && (
          <Notice>
            先儲存草稿，就能加入邀請名單；活動發布後受邀者才會收到通知。
          </Notice>
        )
      )}
      <div className="editor-layout">
        <form
          className="editor-form"
          onSubmit={async (e) => {
            e.preventDefault();
            if (locked) save(true);
            else {
              const found = validateEvent(values, true, selectableCategories);
              setErrors(found);
              if (Object.keys(found).length) {
                setError("請先完成必填欄位，再確認發布資訊。");
                showError();
                return;
              }
              setError("");
              // A taken room code is caught here, not only on the final publish click.
              if (values.visibility === "PRIVATE_ROOM") {
                setBusy(true);
                try {
                  await api.checkRoomCode(values.roomCode, id);
                } catch (failure) {
                  setErrors(failure.fields || {});
                  setError(failure.message);
                  showError();
                  return;
                } finally {
                  setBusy(false);
                }
              }
              setReviewing(true);
            }
          }}
          noValidate
        >
          {disabled && <Notice>活動已鎖定，無法繼續編輯。</Notice>}
          <fieldset disabled={disabled || busy}>
            <section className="form-section">
              <div className="section-label">
                <span>01</span>
                <h2>這是一場什麼活動？</h2>
              </div>
              <Field
                label="活動名稱 *"
                {...bind("title")}
                placeholder="例如：週末，一起去海邊走走"
                hint={`${length(values.title)} / 100 字`}
              />
              <Field
                label="活動介紹 *"
                name="description"
                errors={errors}
                hint={`${length(values.description)} / 5,000 字・純文字`}
              >
                <textarea
                  id="description"
                  rows={6}
                  placeholder="介紹活動內容、流程，以及參與者需要準備的事物。"
                  value={values.description}
                  onChange={(e) => update("description", e.target.value)}
                  aria-invalid={!!errors.description}
                />
              </Field>
              <div className="form-grid">
                <Field label="活動類型 *" name="type" errors={errors}>
                  <select
                    id="type"
                    value={values.type}
                    onChange={(e) => update("type", e.target.value)}
                  >
                    <option value="SOCIAL">社交揪團</option>
                    <option value="FORMAL">正式活動</option>
                  </select>
                </Field>
                <Field
                  label="存取模式 *"
                  name="visibility"
                  errors={errors}
                  hint="發布後不能變更存取模式。"
                >
                  <select
                    id="visibility"
                    value={values.visibility}
                    onChange={(e) => update("visibility", e.target.value)}
                    disabled={locked}
                  >
                    <option value="PUBLIC">Public 公開活動</option>
                    <option value="PRIVATE_ROOM">Private Room 私人房間</option>
                    <option value="INVITATION_ONLY">
                      Invitation-only 指定名單
                    </option>
                  </select>
                </Field>
              </div>
              {values.visibility === "PRIVATE_ROOM" && (
                <Field
                  label="六位房間碼 *"
                  {...bind("roomCode")}
                  inputMode="numeric"
                  autoComplete="off"
                  maxLength={6}
                  placeholder="例如 012345"
                  disabled={
                    locked || (original && original.createdBy !== state.user.id)
                  }
                  hint={
                    locked
                      ? "發布後請到活動管理頁更換房間碼"
                      : "6 位數字，全平台不可重複；儲存後這組碼就會被占用，不會回收。"
                  }
                />
              )}
              <Field
                label="活動分類 *"
                name="categories"
                errors={errors}
                hint="選擇 1～3 個；分類不影響審核規則。"
              >
                <div className="category-checkboxes" id="categories">
                  {categoryOptions.filter(c => selectableCategories.includes(c) || values.categories.includes(c.id)).map((c) => (
                    <label
                      key={c.id}
                      className={
                        values.categories.includes(c.id) ? "selected" : ""
                      }
                    >
                      <input
                        type="checkbox"
                        checked={values.categories.includes(c.id)}
                        onChange={() =>
                          update(
                            "categories",
                            values.categories.includes(c.id)
                              ? values.categories.filter((v) => v !== c.id)
                              : [...values.categories, c.id],
                          )
                        }
                      />
                      {c.name}{c.active === false ? "（已停用）" : ""}
                    </label>
                  ))}
                </div>
              </Field>
            </section>
            <section className="form-section">
              <div className="section-label">
                <span>02</span>
                <h2>在哪裡，什麼時候相聚？</h2>
              </div>
              <div className="form-grid">
                <Field label="活動地區 *" name="region" errors={errors}>
                  <select
                    id="region"
                    value={values.region}
                    onChange={(e) => update("region", e.target.value)}
                  >
                    <option value="">選擇縣市</option>
                    {REGIONS.map((r) => (
                      <option key={r}>{r}</option>
                    ))}
                  </select>
                </Field>
                <Field
                  label="活動地點 *"
                  {...bind("location")}
                  placeholder="集合地址或場所"
                  hint="最多 200 字"
                />
              </div>
              <div className="form-grid">
                <Field
                  label="活動開始 *"
                  type="datetime-local"
                  {...bind("startAt")}
                  onChange={(e) => changeStart(e.target.value)}
                  disabled={locked}
                />
                <Field
                  label="活動結束 *"
                  type="datetime-local"
                  {...bind("endAt")}
                  disabled={locked}
                />
              </div>
              <p className="field-note">
                所有時間皆為台灣時間（UTC+8），可跨日。發布後無法變更活動起迄時間。
              </p>
            </section>
            <section className="form-section">
              <div className="section-label">
                <span>03</span>
                <h2>準備好，邀請大家加入</h2>
              </div>
              <div className="form-grid">
                <Field
                  label="報名開始 *"
                  type="datetime-local"
                  {...bind("regStartAt")}
                  disabled={locked}
                />
                <Field
                  label="報名截止 *"
                  type="datetime-local"
                  {...bind("regEndAt")}
                  disabled={
                    locked &&
                    (eventStatus(original, now) !== "OPEN" ||
                      original.ownerId !== state.user.id || original.createdBy !== state.user.id)
                  }
                  hint={
                    locked
                      ? "報名中僅能由原始主辦且仍為 Owner 者延後截止"
                      : "選好活動開始後，會自動填入開始前 90 分鐘（最晚時間），可再改得更早"
                  }
                />
              </div>
              <div className="form-grid">
                {values.visibility !== "INVITATION_ONLY" && (
                  <Field
                    label="人數上限 *"
                    {...bind("capacity")}
                    inputMode="numeric"
                    placeholder="例如 12"
                    hint="1～9,999 人；候補與待審不占正式名額"
                  />
                )}
                <Field label="審核方式 *" name="approvalMode" errors={errors}>
                  <select
                    id="approvalMode"
                    value={values.approvalMode}
                    onChange={(e) => update("approvalMode", e.target.value)}
                    disabled={locked}
                  >
                    <option value="AUTO">Auto 自動核准</option>
                    <option value="MANUAL">Manual 人工審核</option>
                  </select>
                </Field>
              </div>
              <Notice>
                {values.visibility === "INVITATION_ONLY"
                  ? values.approvalMode === "AUTO"
                    ? "受邀者同意邀請後報名，即可直接核准；不設人數上限與候補。"
                    : "受邀者同意邀請後報名，先進入待審核，由主辦核准；不設人數上限與候補。"
                  : values.approvalMode === "AUTO"
                    ? "符合資格且有名額即可核准；額滿時加入候補。"
                    : "報名先進入待審核，不占名額。主辦核准時，依當下名額決定正式加入或候補。"}
                發布後不能變更審核方式。
              </Notice>
            </section>
            <div className="editor-actions">
              {(error || problems.length > 0) && (
                <div ref={errorSummary} className="editor-error" tabIndex={-1}>
                  <Notice error>
                    {error || "還有欄位需要修正。"}
                    {problems.length > 0 && (
                      <p className="editor-error-fields">
                        需要修正：
                        {problems.map(([key, label]) => (
                          <button key={key} type="button" onClick={() => jumpTo(key)}>
                            {label}
                          </button>
                        ))}
                      </p>
                    )}
                    {stale && (
                      <>
                        <p>載入後，這頁尚未儲存的修改會被最新內容取代，請記下需要的內容再重新填寫。</p>
                        <Button type="button" secondary disabled={reloading} onClick={reload}>
                          {reloading ? "載入中…" : "載入最新內容"}
                        </Button>
                      </>
                    )}
                  </Notice>
                </div>
              )}
              {!locked && (
                <Button secondary type="button" onClick={() => save(false)}>
                  儲存草稿
                </Button>
              )}
              <Button ref={publishButton} type="submit" disabled={busy || disabled}>
                {busy && <LoaderCircle className="spin" size={16} />}{" "}
                {locked ? "儲存變更" : "確認發布資訊"}
                <ArrowUpRight size={17} />
              </Button>
            </div>
          </fieldset>
        </form>
        <aside className="editor-preview">
          <div className="preview-label">
            <Eye size={16} />
            活動卡片預覽
          </div>
          <div className="preview-art">
            <img src="/images/custom.svg" alt="" />
          </div>
          <div className="preview-body">
            <span className="muted">
              {values.region || "活動地區"} ·{" "}
              {values.type === "SOCIAL" ? "社交揪團" : "正式活動"}
            </span>
            <h2>{values.title || "你的活動名稱"}</h2>
            <p>
              {values.startAt
                ? values.startAt.replace("T", " ")
                : "活動時間待設定"}
            </p>
            <div className="tags">
              {values.categories.map((c) => (
                <span key={c}>{categoryOptions.find((x) => x.id === c)?.name}</span>
              ))}
            </div>
            <div className="owner">
              <Avatar user={state.user} small />
              {state.user.nickname} 發起
            </div>
          </div>
          <div className="preview-help">
            <ShieldCheck size={20} />
            <p>
              發布前請確認時間與審核方式。
              <br />
              尚未準備好？先儲存草稿。
            </p>
          </div>
        </aside>
      </div>
      {leaveDialog}
    </>
  );
}
