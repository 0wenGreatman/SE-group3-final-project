import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Bell,
  BookOpen,
  Bookmark,
  CalendarDays,
  Check,
  CheckCheck,
  Clock3,
  Compass,
  Coffee,
  Dices,
  Ellipsis,
  Footprints,
  GraduationCap,
  LoaderCircle,
  Mail,
  MapPin,
  Mic2,
  Mountain,
  Plus,
  Search,
  Settings2,
  Ticket,
  Users,
  Wrench,
} from "lucide-react";
import {
  ACTIVE,
  CATEGORIES,
  EXPLORE_STATUSES,
  REGIONS,
  ROOM_CODE_ERROR,
  MINUTE,
  STATUS,
  approvedCount,
  canReview,
  cancelMode,
  eventStatus,
  sortRegistrations,
  filterEvents,
  formatTime,
  invitationStatus,
  isFull,
  isRoomCode,
  length,
  openOffer,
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
  RequireMember,
  Status,
  go,
  images,
  useApp,
} from "../ui.jsx";
import { ReportButton } from "./Moderation.jsx";
import { OwnershipNominations } from "../OwnershipNominations.jsx";
const categoryIcons = [
  Wrench,
  Mic2,
  GraduationCap,
  Dices,
  Footprints,
  Mountain,
  Coffee,
  BookOpen,
  Ellipsis,
];

function FavoriteButton({ event, compact = false }) {
  const { api, run } = useApp();
  const [busy, setBusy] = useState(false);
  if (!event.canFavorite) return null;
  const label = event.isFavorite ? "取消收藏" : "收藏活動";
  return <button type="button" className={compact ? "icon-button" : "button secondary compact"}
    aria-label={compact ? `${label}「${event.title}」` : label} title={label}
    aria-pressed={event.isFavorite} disabled={busy} onClick={async () => {
      setBusy(true);
      try { await run(() => api.setFavorite(event.id, !event.isFavorite), event.isFavorite ? "已取消收藏" : "已加入收藏"); }
      finally { setBusy(false); }
    }}>
    <Bookmark size={17} fill={event.isFavorite ? "currentColor" : "none"} />
    {!compact && label}
  </button>;
}

export function Favorites() {
  const { state } = useApp();
  const events = state.events.filter(event => event.isFavorite && event.canFavorite);
  return <>
    <PageTitle title="我的收藏" />
    {events.length ? <div className="events-grid">
      {events.map(event => <EventCard key={event.id} event={event} />)}
    </div> : <Empty icon={Bookmark} title="目前沒有收藏的活動"
      action={<a className="button secondary" href="#/">探索活動</a>}>
      在活動卡片或詳情頁點選收藏，就能在這裡找到。
    </Empty>}
  </>;
}

function EventCard({ event }) {
  const { state, now } = useApp();
  const owner = state.users.find((u) => u.id === event.ownerId);
  const count = approvedCount(state, event.id);
  return (
    <article className="event-card">
      <a
        href={`#/events/${event.id}`}
        className="event-image-link"
        tabIndex={-1}
        aria-hidden="true"
      >
        <img
          className="event-image"
          src={images[event.art] || images.custom}
          alt=""
          loading="lazy"
        />
        <div className="date-ticket">
          <strong>
            {new Intl.DateTimeFormat("en", {
              timeZone: "Asia/Taipei",
              day: "2-digit",
            }).format(event.startAt)}
          </strong>
          <span>
            {new Intl.DateTimeFormat("en", {
              timeZone: "Asia/Taipei",
              month: "short",
            }).format(event.startAt)}
            .
          </span>
        </div>
        <span className="image-tag">
          {event.type === "SOCIAL" ? "社交揪團" : "正式活動"}
        </span>
      </a>
      <div className="event-card-body">
        <div className="card-meta">
          <span>
            <MapPin size={13} />
            {event.region}
          </span>
          <FavoriteButton event={event} compact />
          <span>{event.approvalMode === "AUTO" ? "自動核准" : "主辦審核"}</span>
        </div>
        <h2>
          <a href={`#/events/${event.id}`}>{event.title}</a>
        </h2>
        <p className="event-time">
          <CalendarDays size={14} />
          {formatTime(event.startAt, { weekday: "short" })}
        </p>
        <div className="tags">
          {event.categories.map((c) => (
            <span key={c}>{((state.options?.categories ?? CATEGORIES).find((v) => v.id === c)?.name || c) + ((state.options?.categories ?? CATEGORIES).find((v) => v.id === c)?.active === false ? "（已停用）" : "")}</span>
          ))}
        </div>
        <div className="card-bottom">
          <div className="owner">
            <Avatar user={owner} small />
            <span>{owner?.nickname} 發起</span>
          </div>
          <span className={`capacity ${count >= event.capacity ? "full" : ""}`}>
            {eventStatus(event, now) !== "OPEN" ? (
              STATUS[eventStatus(event, now)]
            ) : count >= event.capacity ? (
              "額滿・可候補"
            ) : (
              <>
                <Users size={14} />
                {count}
                <span> / {event.capacity} 人</span>
              </>
            )}
          </span>
        </div>
      </div>
    </article>
  );
}
export function Explore() {
  const { state, now } = useApp();
  const defaults = {
    query: "",
    categories: [],
    region: "",
    type: "",
    from: "",
    to: "",
    status: "",
    sort: "date",
  };
  const [filters, setFilters] = useState(defaults);
  const [more, setMore] = useState(false);
  const update = (key, value) => setFilters((f) => ({ ...f, [key]: value }));
  const events = filterEvents(state.events, filters, now, (e) =>
    approvedCount(state, e.id),
  );
  const invalidDates = filters.from && filters.to && filters.from > filters.to;
  const countFilters = [
    filters.region,
    filters.type,
    filters.from,
    filters.to,
    filters.status,
  ].filter(Boolean).length;
  return (
    <>
      <section className="explore-intro">
        <div className="intro-copy">
          <p className="intro-kicker">
            <span />
            為生活，留一點一起的時間
          </p>
          <h1>
            把喜歡的事，
            <br />
            變成<span className="accent-word">一起。</span>
          </h1>
          <p>
            走進山海、交換故事，或只是好好聚一聚。
            <br className="desktop-only" />
            下一段好時光，從這裡開始。
          </p>
        </div>
        <div className="intro-photo">
          <img src="/images/coast.jpg" alt="海岸與開闊的大海，活動情境示意" />
          <div className="photo-caption">
            <span>下一站，去看看世界</span>
            <ArrowUpRight size={22} />
          </div>
        </div>
      </section>
      <form
        className="search-bar"
        onSubmit={(e) => e.preventDefault()}
        role="search"
      >
        <Search size={21} />
        <input
          aria-label="搜尋活動"
          placeholder="搜尋活動、地點或關鍵字"
          value={filters.query}
          maxLength={100}
          onChange={(e) => update("query", e.target.value)}
        />
        <div className="search-divider" />
        <MapPin size={18} />
        <select
          aria-label="活動地區"
          value={filters.region}
          onChange={(e) => update("region", e.target.value)}
        >
          <option value="">所有地區</option>
          {REGIONS.map((r) => (
            <option key={r}>{r}</option>
          ))}
        </select>
        <button className="search-submit" type="submit" aria-label="搜尋">
          <ArrowRight size={20} />
        </button>
      </form>
      <div className="category-row" aria-label="活動分類，可複選">
        <button
          className={!filters.categories.length ? "selected" : ""}
          onClick={() => update("categories", [])}
        >
          <Compass size={22} />
          <span>全部活動</span>
        </button>
        {(state.options?.categories ?? CATEGORIES).filter(c => c.active !== false).map((c) => {
          const Icon = categoryIcons[CATEGORIES.findIndex(seed => seed.id === c.id)] || Ellipsis;
          return (
            <button
              key={c.id}
              className={filters.categories.includes(c.id) ? "selected" : ""}
              aria-pressed={filters.categories.includes(c.id)}
              onClick={() =>
                update(
                  "categories",
                  filters.categories.includes(c.id)
                    ? filters.categories.filter((v) => v !== c.id)
                    : [...filters.categories, c.id],
                )
              }
            >
              <Icon size={22} strokeWidth={1.5} />
              <span>{c.name}</span>
            </button>
          );
        })}
      </div>
      <div className="list-heading">
        <div>
          <h2>
            找一場，心動的活動 <span>{events.length}</span>
          </h2>
          <p>
            {filters.categories.length
              ? "符合任一所選分類的活動"
              : "每一次出發，都有新的可能。"}
          </p>
        </div>
        <div className="list-controls">
          <button
            className={`button secondary compact ${more ? "pressed" : ""}`}
            onClick={() => setMore(!more)}
            aria-expanded={more}
          >
            <Settings2 size={15} />
            篩選{countFilters ? ` (${countFilters})` : ""}
          </button>
          <select
            aria-label="活動排序"
            value={filters.sort}
            onChange={(e) => update("sort", e.target.value)}
          >
            <option value="date">活動日期：近到遠</option>
            <option value="dateDesc">活動日期：遠到近</option>
            <option value="newest">發布時間：新到舊</option>
            <option value="oldest">發布時間：舊到新</option>
          </select>
        </div>
      </div>
      {more && (
        <div className="filter-panel">
          <div className="mobile-region-filter">
            <Field label="活動地區" name="filter-region">
              <select
                id="filter-region"
                value={filters.region}
                onChange={(e) => update("region", e.target.value)}
              >
                <option value="">所有地區</option>
                {REGIONS.map((region) => (
                  <option key={region}>{region}</option>
                ))}
              </select>
            </Field>
          </div>
          <Field
            label="活動日期起"
            name="from"
            type="date"
            value={filters.from}
            onChange={(e) => update("from", e.target.value)}
          />
          <Field
            label="活動日期迄"
            name="to"
            type="date"
            value={filters.to}
            onChange={(e) => update("to", e.target.value)}
          />
          <Field label="活動狀態" name="filter-status">
            <select
              id="filter-status"
              value={filters.status}
              onChange={(e) => update("status", e.target.value)}
            >
              {EXPLORE_STATUSES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="活動類型" name="filter-type">
            <select
              id="filter-type"
              value={filters.type}
              onChange={(e) => update("type", e.target.value)}
            >
              <option value="">不限類型</option>
              <option value="SOCIAL">社交揪團</option>
              <option value="FORMAL">正式活動</option>
            </select>
          </Field>
          <Button ghost onClick={() => setFilters(defaults)}>
            清除條件
          </Button>
        </div>
      )}
      {invalidDates ? (
        <Notice error>結束日期不能早於開始日期，請調整篩選條件。</Notice>
      ) : events.length ? (
        <div className="events-grid">
          {events.map((event) => (
            <EventCard key={event.id} event={event} />
          ))}
        </div>
      ) : (
        <Empty icon={Search} title="還沒找到合適的活動">
          試試其他關鍵字、分類或日期，讓更多可能出現。
        </Empty>
      )}
      <div className="host-invitation">
        <div>
          <h2>你想做的事，也許有人也想。</h2>
          <p>發起一場免費活動，邀請同樣喜歡的人一起。</p>
        </div>
        <a href="#/create" className="button secondary">
          成為主辦人 <ArrowUpRight size={17} />
        </a>
      </div>
    </>
  );
}
function CheckInAttempt({ id }) {
  const { state, now, api, refresh } = useApp();
  const [result, setResult] = useState(null);
  const started = useRef(false);
  const event = state.events.find((e) => e.id === id);
  const attempt = async () => {
    setResult(null);
    try {
      const response = await api.checkIn(id);
      await refresh();
      setResult(response);
    } catch (failure) {
      setResult({ error: failure.message, code: failure.status });
    }
  };
  useEffect(() => {
    // The scan itself is the action: run once, without a second confirmation.
    if (!started.current) {
      started.current = true;
      attempt();
    }
  }, []);
  if (!result)
    return (
      <p className="checkin-result">
        <LoaderCircle className="spin" size={18} /> 正在確認簽到資格…
      </p>
    );
  if (result.code === 404)
    return (
      <Empty
        title="找不到這場活動"
        action={
          <a href="#/" className="button secondary">
            返回探索
          </a>
        }
      >
        活動可能尚未發布，或你沒有這場活動的存取資格。
      </Empty>
    );
  if (result.error)
    return (
      <section className="checkin-result">
        <h1>無法完成簽到</h1>
        {event && <p className="dialog-event">{event.title}</p>}
        <Notice error>{result.error}</Notice>
        {event && now < event.startAt - 30 * MINUTE && (
          <p>簽到將於 {formatTime(event.startAt - 30 * MINUTE)} 開放。</p>
        )}
        <div className="actions">
          <Button secondary onClick={attempt}>
            重新確認
          </Button>
          {event && (
            <a className="button secondary" href={`#/events/${id}`}>
              查看活動
            </a>
          )}
        </div>
      </section>
    );
  return (
    <section className="checkin-result success">
      <span className="checkin-icon">
        <Check size={30} />
      </span>
      <h1>{result.status === "ALREADY" ? "你已經簽到過了" : "簽到完成"}</h1>
      <p className="dialog-event">{event?.title}</p>
      <p>簽到時間：{formatTime(result.checkedAt, { year: "numeric" })}</p>
      <a className="button secondary" href={`#/events/${id}`}>
        查看活動
      </a>
    </section>
  );
}
export function CheckInPage({ id }) {
  const { state } = useApp();
  if (!state.user)
    return (
      <Empty
        title="登入後完成簽到"
        action={
          <Button onClick={() => go(`/login?next=/checkin/${id}`)}>
            登入 <ArrowRight size={16} />
          </Button>
        }
      >
        登入後會自動回到這場活動的簽到頁。
      </Empty>
    );
  return (
    <RequireMember>
      <CheckInAttempt id={id} />
    </RequireMember>
  );
}
function InvitationButtons({ invitation }) {
  const { api, run } = useApp();
  return (
    <div className="actions invitation-actions">
      <Button
        secondary
        className="compact"
        onClick={() =>
          run(
            () => api.respondInvitation(invitation.id, "decline"),
            "已拒絕邀請",
          )
        }
      >
        拒絕
      </Button>
      <Button
        className="compact"
        onClick={() =>
          run(
            () => api.respondInvitation(invitation.id, "accept"),
            "已同意邀請，現在可以報名了",
          )
        }
      >
        同意
      </Button>
    </div>
  );
}
function OfferButtons({ offer }) {
  const { api, run } = useApp();
  const [declining, setDeclining] = useState(false);
  return (
    <div className="actions invitation-actions">
      <Button secondary className="compact" onClick={() => setDeclining(true)}>
        放棄
      </Button>
      <Button
        className="compact"
        onClick={() =>
          run(
            () => api.respondOffer(offer.id, "accept"),
            "已接受遞補，你已正式加入活動",
          )
        }
      >
        接受遞補
      </Button>
      {declining && (
        <Dialog title="放棄這個名額？" onClose={() => setDeclining(false)}>
          <p>
            放棄後會退出候補並失去原本的順位，名額會讓給下一位。如果之後還想參加，要在報名期間重新報名、重新排隊。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setDeclining(false)}>
              返回
            </Button>
            <Button
              danger
              onClick={async () => {
                const done = await run(
                  () => api.respondOffer(offer.id, "decline"),
                  "已放棄遞補名額",
                );
                if (done !== false) setDeclining(false);
              }}
            >
              確認放棄
            </Button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
export function InvitationLink({ id }) {
  const { state } = useApp();
  if (!state.user)
    return (
      <Empty
        title="登入後查看邀請"
        action={
          <Button onClick={() => go(`/login?next=/invitations/${id}`)}>
            登入 <ArrowRight size={16} />
          </Button>
        }
      >
        邀請綁定受邀者本人的帳號，轉傳給其他帳號無法使用。
      </Empty>
    );
  // Anyone but the invitee gets the same not-found page as a wrong link.
  const invitation = state.invitations.find((i) => i.id === id);
  return <EventDetail id={invitation?.eventId} />;
}
export function EnterRoom() {
  const { api, refresh } = useApp();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (!isRoomCode(code)) {
      setError(ROOM_CODE_ERROR);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const target = await api.verifyRoom(code.trim());
      await refresh();
      if (target.pollId) go(`/polls/${target.pollId}`);
      else if (target.eventId) go(`/events/${target.eventId}`);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <PageTitle
        title="輸入房間碼"
        subtitle="輸入夥伴給你的六位數房間碼，查看私人活動或時間調查。"
      />
      <form className="room-form" onSubmit={submit} noValidate>
        <Field
          label="房間碼 *"
          name="code"
          value={code}
          errors={{ code: error }}
          onChange={(e) => {
            setCode(e.target.value);
            setError("");
          }}
          inputMode="numeric"
          autoComplete="off"
          maxLength={6}
          placeholder="例如 012345"
          hint="輸入正確只代表可以查看活動，報名是否核准仍依活動規則。"
          autoFocus
        />
        <Button type="submit" disabled={busy}>
          查看活動 <ArrowRight size={17} />
        </Button>
      </form>
    </>
  );
}
export function EventDetail({ id }) {
  const { state, now, run, api } = useApp();
  const [confirm, setConfirm] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelError, setCancelError] = useState("");
  const event = state.events.find((e) => e.id === id);
  const owner = state.users.find((u) => u.id === event?.ownerId);
  if (
    !event ||
    !event.publishedAt ||
    eventStatus(event, now) === "TAKEN_DOWN"
  )
    return (
      <Empty
        title="找不到這場活動"
        action={
          <a href="#/" className="button secondary">
            返回探索
          </a>
        }
      >
        活動可能尚未發布或已停止公開。
      </Empty>
    );
  const count = approvedCount(state, id);
  const full = isFull(event, count);
  const row = state.registrations.find(
    (r) =>
      r.eventId === id &&
      r.userId === state.user?.id &&
      ACTIVE.includes(r.status),
  );
  const missedCheckIn =
    row?.status === "APPROVED" &&
    !row.checkedInAt &&
    eventStatus(event, now) === "ENDED";
  const cancelled = eventStatus(event, now) === "CANCELLED";
  const offer = openOffer(state, id, state.user?.id, now);
  const cancelRequest = row
    ? (state.cancellationRequests || []).find(
        (q) => q.registrationId === row.id,
      )
    : null;
  const withdraw = row ? cancelMode(event, row, cancelRequest, now) : null;
  const submitCancel = async () => {
    if (withdraw === "REQUEST") {
      const text = cancelReason.trim();
      if (!text || length(text) > 500) {
        setCancelError("請填寫 1～500 字的取消申請原因");
        return;
      }
    }
    const result = await run(
      () =>
        api.cancelRegistration(
          row.id,
          withdraw === "REQUEST" ? cancelReason : "",
        ),
      withdraw === "REQUEST" ? "已送出取消申請，請等候主辦回覆" : "已取消報名",
    );
    if (result) setCancelling(false);
  };
  const cancelledRow = state.registrations.find(
    (r) =>
      r.eventId === id &&
      r.userId === state.user?.id &&
      r.closedResult === "EVENT_CANCELLED",
  );
  const managing = [event.ownerId, ...event.cohostIds].includes(state.user?.id);
  const open = eventStatus(event, now) === "OPEN";
  const inviteOnly = event.visibility === "INVITATION_ONLY";
  const invitations = state.invitations.filter(
    (i) => i.eventId === id && i.inviteeId === state.user?.id,
  );
  const issued = invitations.find((i) => i.status === "ISSUED");
  const expiredInvitation =
    issued && invitationStatus(issued, event, now) === "EXPIRED";
  const pendingInvitation =
    issued && invitationStatus(issued, event, now) === "ISSUED" ? issued : null;
  const needsInvitation =
    inviteOnly && !managing && !row && !invitations.some((i) => i.usable);
  const actionLabel =
    cancelled && !managing
      ? "已取消"
      : !state.user
        ? "登入後報名"
        : !state.user.verified
          ? "驗證 Email 後報名"
          : managing
            ? "前往管理活動"
            : row
              ? "查看我的報名"
              : needsInvitation
                ? "需要有效的邀請"
                : !open
                  ? STATUS[eventStatus(event, now)]
                  : event.approvalMode === "MANUAL"
                    ? "申請報名"
                    : full
                      ? "加入候補"
                      : "我要參加";
  const apply = async () => {
    const result = await run(() => api.apply(id), "報名結果已更新");
    if (result) setConfirm(false);
  };
  return (
    <>
      <Back />
      <div className="detail-cover">
        <img src={images[event.art] || images.custom} alt="活動情境示意" />
        <span className="image-tag">
          {event.type === "SOCIAL" ? "社交揪團" : "正式活動"}
        </span>
      </div>
      <div className="detail-columns">
        <section>
          <div className="detail-heading">
            <Status value={eventStatus(event, now)} />
            <span className="muted">
              {{ PRIVATE_ROOM: "私人活動", INVITATION_ONLY: "指定名單活動" }[
                event.visibility
              ] || "免費活動"}
            </span>
          </div>
          <h1 className="detail-title">{event.title}</h1>
          <FavoriteButton event={event} />
          {event.publishedAt && eventStatus(event, now) !== "TAKEN_DOWN" && <ReportButton eventId={event.id} title={event.title} />}
          <div className="tags">
            {event.categories.map((c) => (
              <span key={c}>{((state.options?.categories ?? CATEGORIES).find((v) => v.id === c)?.name || c) + ((state.options?.categories ?? CATEGORIES).find((v) => v.id === c)?.active === false ? "（已停用）" : "")}</span>
            ))}
          </div>
          <div className="facts">
            <div>
              <CalendarDays />
              <span>
                <small>活動時間</small>
                {formatTime(event.startAt, {
                  year: "numeric",
                  weekday: "short",
                })}
                <br />
                <span className="muted">
                  至 {formatTime(event.endAt, { year: "numeric" })}
                </span>
              </span>
            </div>
            <div>
              <MapPin />
              <span>
                <small>活動地點</small>
                {event.region}・{event.location}
              </span>
            </div>
            <div>
              <Clock3 />
              <span>
                <small>報名期間</small>
                {formatTime(event.regStartAt)} — {formatTime(event.regEndAt)}
              </span>
            </div>
          </div>
          <section className="description">
            <h2>關於這場相聚</h2>
            <p>{event.description}</p>
          </section>
          <div className="host-profile">
            <Avatar user={owner} />
            <div>
              <small>這場活動由</small>
              <h3><a href={`#/profiles/${owner?.id}`}>{owner?.nickname}</a> 發起</h3>
              {owner?.bio && <p className="preserve-lines">{owner.bio}</p>}
              {owner?.city && <p>{owner.city}</p>}
              <p>一起把喜歡的事，變成生活中的好時光。</p>
            </div>
          </div>
        </section>
        <aside className="registration-panel">
          <div className="panel-top">
            <h2>一起參加吧</h2>
            <ArrowUpRight size={22} />
          </div>
          <p>
            {event.approvalMode === "AUTO"
              ? inviteOnly
                ? "自動核准・同意邀請後即可加入"
                : "自動核准・有名額即加入"
              : "人工審核・由主辦確認資格"}
          </p>
          <div className="capacity-big">
            <strong>{count}</strong>
            <span>
              {event.capacity == null
                ? "人已加入"
                : `/ ${event.capacity} 人已加入`}
            </span>
          </div>
          {event.capacity != null && (
            <div className="capacity-track">
              <span
                style={{
                  width: `${Math.min(100, (count / event.capacity) * 100)}%`,
                }}
              />
            </div>
          )}
          <div className="registration-meta">
            <span>參加費用</span>
            <strong>免費</strong>
          </div>
          <div className="registration-meta">
            <span>報名截止</span>
            <strong>{formatTime(event.regEndAt)}</strong>
          </div>
          {cancelled && (
            <Notice error>
              這場活動已於{" "}
              {formatTime(event.cancelledAt, { year: "numeric" })} 取消。
              {event.cancelReason && (
                <>
                  <br />
                  取消原因：{event.cancelReason}
                </>
              )}
              {cancelledRow && (
                <>
                  <br />
                  你的報名已一併取消。
                </>
              )}
            </Notice>
          )}
          {offer && (
            <Notice>
              <strong>有名額為你保留！</strong>
              <br />
              請在 {formatTime(offer.expiresAt)}{" "}
              前接受，逾期視同放棄並退出候補。
              <OfferButtons offer={offer} />
            </Notice>
          )}
          {row && (
            <Notice>
              <div className="registration-tags">
                <Status value={row.status} />
                {missedCheckIn && <Status value="MISSED">未簽到</Status>}
              </div>
              <p>
                {row.closedResult === "CHECKIN_CLOSED"
                  ? "簽到已開始，這筆報名已關閉，不能再加入活動。"
                  : row.status === "WAITLISTED" && offer
                    ? "名額保留中，接受後才算正式加入。"
                    : row.status === "WAITLISTED"
                      ? `候補順位 ${waitlistRank(state, row)}，尚未取得正式名額。`
                      : row.status === "PENDING"
                        ? "申請已送出，請等候主辦審核。"
                        : row.checkedInAt
                          ? `你已於 ${formatTime(row.checkedInAt)} 完成簽到。`
                          : missedCheckIn
                            ? "活動已結束，你沒有完成簽到，所以無法發表評價。"
                            : "你已正式加入這場活動。"}
              </p>
            </Notice>
          )}
          {withdraw === "REQUESTED" && (
            <Notice>
              已送出取消申請，主辦回覆前報名仍然有效。若主辦在{" "}
              {formatTime(cancelRequest.deadlineAt)}{" "}
              前沒有回覆，會自動核准取消。
            </Notice>
          )}
          {withdraw === "REJECTED" && (
            <Notice>
              取消申請未通過：{cancelRequest.note}
              <br />
              報名維持有效，這筆報名不能再次申請取消。
            </Notice>
          )}
          {withdraw === "DAY" && (
            <small className="muted registration-note">
              活動當天不能取消報名。
            </small>
          )}
          {(withdraw === "FREE" || withdraw === "REQUEST") && (
            <Button
              secondary
              className="wide"
              onClick={() => {
                setCancelReason("");
                setCancelError("");
                setCancelling(true);
              }}
            >
              {withdraw === "REQUEST" ? "申請取消報名" : "取消報名"}
            </Button>
          )}
          {row?.checkedInAt && eventStatus(event, now) === "ENDED" && (
            <a className="button secondary wide" href={`#/board?event=${id}`}>
              到分享討論發表評價
            </a>
          )}
          {expiredInvitation && (
            <Notice>這份邀請已過期，報名截止後不能再同意或拒絕。</Notice>
          )}
          {pendingInvitation ? (
            <>
              <Notice>主辦邀請你參加這場活動，同意後才能報名。</Notice>
              <InvitationButtons invitation={pendingInvitation} />
            </>
          ) : (
            <Button
              className="wide"
              disabled={
                (!open && !row && !managing && !!state.user?.verified) ||
                (cancelled && !managing) ||
                needsInvitation
              }
              onClick={() =>
                !state.user
                  ? go(`/login?next=/events/${id}`)
                  : !state.user.verified
                    ? go("/verify")
                    : managing
                      ? go(`/hosting/${id}`)
                      : row
                        ? go("/registrations")
                        : setConfirm(true)
              }
            >
              {actionLabel}
              <ArrowRight size={17} />
            </Button>
          )}
          <small className="muted registration-note">
            {managing
              ? "主辦團隊不能報名自己管理的活動。"
              : inviteOnly
                ? "指定名單活動不設人數上限與候補。"
                : "額滿後可候補；以「已核准」為正式加入。"}
          </small>
        </aside>
      </div>
      {cancelling && withdraw === "FREE" && (
        <Dialog title="確認取消報名" onClose={() => setCancelling(false)}>
          <p className="dialog-event">{event.title}</p>
          <p>
            {row.status === "APPROVED"
              ? "取消後會釋出你的名額。如果之後還想參加，要在報名期間重新報名，並重新排隊。"
              : "取消後會撤回這筆報名。如果之後還想參加，要在報名期間重新報名，並重新排隊。"}
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCancelling(false)}>
              先不要
            </Button>
            <Button danger onClick={submitCancel}>
              確認取消報名
            </Button>
          </div>
        </Dialog>
      )}
      {cancelling && withdraw === "REQUEST" && (
        <Dialog title="申請取消報名" onClose={() => setCancelling(false)}>
          <p className="dialog-event">{event.title}</p>
          <p>
            距離活動開始不到 48
            小時，需要由主辦審核。送出後到主辦回覆前，你的報名仍然有效；主辦未在期限內回覆會自動核准。被拒絕後，這筆報名不能再次申請。
          </p>
          <Field
            label="取消原因"
            name="withdraw-reason"
            errors={{ "withdraw-reason": cancelError }}
            hint="必填，1～500 字，主辦會看到"
          >
            <textarea
              id="withdraw-reason"
              rows={3}
              value={cancelReason}
              onChange={(e) => {
                setCancelReason(e.target.value);
                setCancelError("");
              }}
            />
          </Field>
          <div className="dialog-actions">
            <Button secondary onClick={() => setCancelling(false)}>
              先不要
            </Button>
            <Button danger onClick={submitCancel}>
              送出取消申請
            </Button>
          </div>
        </Dialog>
      )}
      {confirm && (
        <Dialog
          title={
            event.approvalMode === "MANUAL"
              ? "確認送出報名申請"
              : full
                ? "確認加入候補"
                : "確認參加這場活動"
          }
          onClose={() => setConfirm(false)}
        >
          <p className="dialog-event">{event.title}</p>
          <p>
            {event.approvalMode === "MANUAL"
              ? "送出後為待審核，不占正式名額。審核後會透過站內通知告知結果。"
              : full
                ? "目前正取已額滿，加入候補不代表正式核准。"
                : "確認後將自動核准，可在「我的報名」查看結果。"}
          </p>
          <Notice>
            主辦可查看你的真實姓名、Email
            與性別，用於活動管理；生日不會提供給主辦。
          </Notice>
          <div className="dialog-actions">
            <Button secondary onClick={() => setConfirm(false)}>
              再想一下
            </Button>
            <Button onClick={apply}>
              確認送出 <Check size={16} />
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
export function Registrations() {
  const { state, now } = useApp();
  const [filter, setFilter] = useState("ALL");
  const mine = sortRegistrations(
    state.registrations.filter((r) => r.userId === state.user?.id),
    state.events,
    now,
  );
  const rows = mine.filter((r) => filter === "ALL" || r.status === filter);
  return (
    <>
      <PageTitle
        title="我的報名"
        subtitle="每一場期待的相聚，都在這裡。"
        action={
          <a href="#/" className="button secondary">
            繼續探索 <ArrowUpRight size={16} />
          </a>
        }
      />
      <div className="tabs" aria-label="篩選報名狀態">
        {[
          ["ALL", "全部"],
          ["APPROVED", "已核准"],
          ["PENDING", "待審核"],
          ["WAITLISTED", "候補中"],
          ["REJECTED", "未通過"],
          ["CANCELLED", "已取消"],
        ].map(([key, label]) => (
          <button
            key={key}
            onClick={() => setFilter(key)}
            className={filter === key ? "active" : ""}
          >
            {label}
            <span>
              {key === "ALL"
                ? mine.length
                : mine.filter((r) => r.status === key).length}
            </span>
          </button>
        ))}
      </div>
      {rows.length ? (
        <div className="registration-list">
          {rows.map((row) => {
            const event = state.events.find((e) => e.id === row.eventId);
            // A registration-only row has no event details or actions (FR-038).
            if (!event) {
              const takenDown = row.eventUnavailableReason === "TAKEN_DOWN";
              return (
                <article key={row.id} className="registration-row">
                  <img src={images.custom} alt="" />
                  <div className="registration-info">
                    <div className="registration-tags">
                      <Status value={row.status} />
                    </div>
                    <h2>{takenDown ? "活動已下架" : "受邀活動（邀請已撤銷）"}</h2>
                    <p>報名時間：{formatTime(row.appliedAt)}</p>
                    <small>
                      {takenDown
                        ? "目前無法查看活動內容。"
                        : row.closedResult === "INVITATION_REVOKED"
                          ? `主辦已撤銷邀請，報名已於 ${formatTime(row.closedAt)} 取消，活動內容已無法查看。`
                          : "邀請已撤銷，活動內容已無法查看。"}
                    </small>
                  </div>
                </article>
              );
            }
            const closed =
              ["PENDING", "WAITLISTED"].includes(row.status) &&
              !canReview(event, now);
            const phase = eventStatus(event, now);
            const missed =
              row.status === "APPROVED" && !row.checkedInAt && phase === "ENDED";
            const eventCancelled = row.closedResult === "EVENT_CANCELLED";
            const request = (state.cancellationRequests || []).find(
              (q) => q.registrationId === row.id,
            );
            const offer = openOffer(state, row.eventId, row.userId, now);
            const closedNote = offer
              ? `有名額為你保留，請在 ${formatTime(offer.expiresAt)} 前到活動頁接受`
              : eventCancelled
                ? `活動已於 ${formatTime(event.cancelledAt)} 取消` +
                  (event.cancelReason ? `・原因：${event.cancelReason}` : "")
                : {
                    INVITATION_REVOKED: `主辦已撤銷邀請，報名已於 ${formatTime(row.closedAt)} 取消`,
                    ACCOUNT_SUSPENDED: `因帳號停權，報名已於 ${formatTime(row.closedAt)} 取消；解停不會恢復此報名`,
                    SELF_CANCELLED: `你已於 ${formatTime(row.closedAt)} 取消報名`,
                    CANCEL_APPROVED: `主辦已核准取消申請（${formatTime(row.closedAt)}）`,
                    CANCEL_AUTO_APPROVED: `取消申請已於 ${formatTime(row.closedAt)} 自動核准`,
                    OFFER_DECLINED: `你已於 ${formatTime(row.closedAt)} 放棄遞補，已退出候補`,
                    OFFER_EXPIRED: `遞補邀請已於 ${formatTime(row.closedAt)} 過期，已退出候補`,
                  }[row.closedResult] ||
                  (request?.status === "PENDING"
                    ? `已申請取消，主辦回覆期限 ${formatTime(request.deadlineAt)}（逾期自動核准）`
                    : request?.status === "REJECTED"
                      ? `取消申請未通過：${request.note}`
                      : "");
            return (
              <article key={row.id} className="registration-row">
                <img src={images[event.art] || images.custom} alt="" />
                <div className="registration-info">
                  <div className="registration-tags">
                    {/* Event lifecycle first, then this member's own registration status. */}
                    <Status value={phase} className="event-phase">
                      {`活動${STATUS[phase]}`}
                    </Status>
                    <Status value={row.status}>
                      {closed ? `${STATUS[row.status]}・已關閉` : null}
                    </Status>
                    {missed && <Status value="MISSED">未簽到</Status>}
                    {offer && <Status value="OFFERED" />}
                    {request?.status === "PENDING" && !row.closedResult && (
                      <Status value="PENDING">申請取消中</Status>
                    )}
                  </div>
                  <h2>
                    <a href={`#/events/${event.id}`}>{event.title}</a>
                  </h2>
                  <p>
                    {formatTime(event.startAt)} · {event.region}
                  </p>
                  <small>
                    {closedNote ||
                      (row.reason
                      ? `主辦說明：${row.reason}`
                      : row.status === "WAITLISTED" && !closed
                        ? `候補順位 ${waitlistRank(state, row)} · 尚未取得正式名額`
                        : row.status === "PENDING" && !closed
                          ? "等待主辦審核，結果會送到通知中心。"
                          : closed
                            ? "已達簽到開啟時間，無法再核准加入。"
                            : missed
                              ? "活動已結束，沒有完成簽到，所以無法發表評價。"
                              : row.checkedInAt
                                ? `已簽到：${formatTime(row.checkedInAt)}`
                                : `報名時間：${formatTime(row.appliedAt)}`)}
                  </small>
                </div>
                <a
                  className="icon-button"
                  aria-label={`查看${event.title}`}
                  href={`#/events/${event.id}`}
                >
                  <ArrowUpRight size={20} />
                </a>
              </article>
            );
          })}
        </div>
      ) : (
        <Empty
          icon={Ticket}
          title={
            filter === "ALL"
              ? "你的第一場相聚，還在前面"
              : "目前沒有這個狀態的報名"
          }
          action={
            <a href="#/" className="button secondary">
              找一場活動 <ArrowRight size={16} />
            </a>
          }
        >
          探索感興趣的活動，報名後就會出現在這裡。
        </Empty>
      )}
    </>
  );
}
export function Notifications() {
  const { state, api, run, now, markReadLocally } = useApp();
  const [onlyUnread, setOnlyUnread] = useState(false);
  const mine = state.notifications.filter((n) => n.userId === state.user?.id);
  const rows = mine.filter((n) => !onlyUnread || !n.readAt);
  const offerFor = (n) =>
    n.offerId && (state.offers || []).find((o) => o.id === n.offerId);
  // Update the screen first, then confirm with the server (undo on failure).
  const markRead = async (id, success) => {
    const settle = markReadLocally(id);
    settle((await run(() => api.markRead(id), success)) !== false);
  };
  return (
    <>
      <PageTitle
        title="通知中心"
        subtitle="關於你的活動，每一個新消息。"
        action={
          <Button
            secondary
            onClick={() => markRead(undefined, "通知已全部標為已讀")}
            disabled={!mine.some((n) => !n.readAt)}
          >
            <CheckCheck size={16} />
            全部已讀
          </Button>
        }
      />
      <OwnershipNominations noticeIds={mine.map(({ id }) => id).join(",")} />
      <div className="tabs">
        <button
          className={!onlyUnread ? "active" : ""}
          onClick={() => setOnlyUnread(false)}
        >
          全部通知
        </button>
        <button
          className={onlyUnread ? "active" : ""}
          onClick={() => setOnlyUnread(true)}
        >
          未讀 <span>{mine.filter((n) => !n.readAt).length}</span>
        </button>
      </div>
      {rows.length ? (
        <div className="notification-list">
          {rows.map((n) => {
            const invitation = state.invitations.find(
              (i) => i.id === n.invitationId,
            );
            const shown =
              invitation &&
              invitationStatus(
                invitation,
                state.events.find((e) => e.id === invitation.eventId),
                now,
              );
            return (
              <article
                className={`notification ${!n.readAt ? "unread" : ""}`}
                key={n.id}
              >
                <span className="notification-symbol">
                  <Bell size={20} />
                </span>
                <div className={n.announcementId ? "announcement-notification" : undefined}>
                  <h2>
                    {n.title}
                    {!n.readAt && <span className="unread-dot" />}
                  </h2>
                  <p className={n.announcementId ? "announcement-text" : undefined}>{n.body}</p>
                  {offerFor(n) && (
                    <div className="notification-invitation">
                      <a href={`#/events/${offerFor(n).eventId}`}>查看活動</a>
                      {offerFor(n).status === "OFFERED" &&
                      now < offerFor(n).expiresAt ? (
                        <OfferButtons offer={offerFor(n)} />
                      ) : (
                        <Status
                          value={
                            offerFor(n).status === "ACCEPTED"
                              ? "ACCEPTED"
                              : "EXPIRED"
                          }
                        >
                          {{
                            ACCEPTED: "已接受",
                            DECLINED: "已放棄",
                            CLOSED: "已關閉",
                          }[offerFor(n).status] || "已過期"}
                        </Status>
                      )}
                    </div>
                  )}
                  {invitation && (
                    <div className="notification-invitation">
                      <a href={`#/invitations/${invitation.id}`}>邀請連結</a>
                      {shown === "ISSUED" ? (
                        <InvitationButtons invitation={invitation} />
                      ) : (
                        <Status value={shown} />
                      )}
                    </div>
                  )}
                  {n.pollInvitation && (
                    <div className="notification-invitation">
                      {n.pollInvitation.status === "ISSUED" &&
                      now < n.pollInvitation.deadline ? (
                        <div className="actions invitation-actions">
                          <Button
                            secondary
                            className="compact"
                            onClick={() =>
                              run(
                                () => api.respondPollInvitation(n.pollInvitation.id, "decline"),
                                "已拒絕調查邀請",
                              )
                            }
                          >
                            拒絕邀請
                          </Button>
                          <Button
                            className="compact"
                            onClick={() =>
                              run(
                                () => api.respondPollInvitation(n.pollInvitation.id, "accept"),
                                "已接受邀請，調查已加入「時間調查」",
                              )
                            }
                          >
                            接受邀請
                          </Button>
                        </div>
                      ) : n.pollInvitation.status === "ACCEPTED" ? (
                        <>
                          <Status value="ACCEPTED">已接受</Status>
                          <a
                            href={`#/polls/${n.pollInvitation.pollId}`}
                            onClick={() => !n.readAt && markRead(n.id)}
                          >
                            前往調查
                          </a>
                        </>
                      ) : (
                        <Status value={n.pollInvitation.status === "DECLINED" ? "DECLINED" : "EXPIRED"}>
                          {n.pollInvitation.status === "DECLINED" ? "已拒絕" : "已過期"}
                        </Status>
                      )}
                    </div>
                  )}
                  <small>{n.announcementId && "活動公告 · "}{formatTime(n.createdAt, { year: "numeric" })}</small>
                </div>
                <div className="notification-actions">
                  {!n.readAt && (
                    <button
                      className="icon-button"
                      aria-label={`將${n.title}標為已讀`}
                      onClick={() => markRead(n.id)}
                    >
                      <Check size={18} />
                    </button>
                  )}
                  {n.eventId && (
                    <a
                      className="icon-button"
                      href={`#/events/${n.eventId}`}
                      aria-label="查看相關活動"
                      onClick={() => !n.readAt && markRead(n.id)}
                    >
                      <ArrowUpRight size={18} />
                    </a>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <Empty
          icon={Bell}
          title={onlyUnread ? "所有消息都看過了" : "目前沒有新消息"}
        >
          報名結果、活動邀請與地點更新，會在這裡通知你。
        </Empty>
      )}
    </>
  );
}
