import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { MessageSquare, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { formatTime, length, validateShare } from "../domain.js";
import {
  Button,
  Dialog,
  Empty,
  Field,
  Notice,
  PageTitle,
  go,
  useApp,
} from "../ui.jsx";

import { ReportButton, RemoveReview } from "./Moderation.jsx";

function Stars({ value }) {
  return (
    <span className="stars" aria-label={`5 顆星中的 ${value} 顆`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} size={16} className={n <= value ? "on" : ""} />
      ))}
    </span>
  );
}

function ShareText({ text }) {
  const ref = useRef(null);
  const [open, setOpen] = useState(false);
  const [long, setLong] = useState(false);
  useLayoutEffect(() => {
    // Measure only while clamped: an open text no longer overflows.
    const element = ref.current;
    if (!element || open) return;
    const check = () =>
      setLong(element.scrollHeight > element.clientHeight + 1);
    check();
    const observer = new ResizeObserver(check);
    observer.observe(element);
    return () => observer.disconnect();
  }, [text, open]);
  return (
    <>
      <p
        ref={ref}
        className={`share-text ${open ? "open" : ""} ${text ? "" : "muted"}`}
      >
        {text || "只留下了評分。"}
      </p>
      {/* Always rendered so every collapsed card keeps the same height. */}
      <div className="share-more">
        <button
          type="button"
          className={long || open ? "" : "hidden"}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "收合" : "展開全文"}
        </button>
      </div>
    </>
  );
}

function StarPicker({ value, onChange }) {
  return (
    <div className="star-picker" role="radiogroup" aria-label="評分">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} 顆星`}
          className={n <= value ? "on" : ""}
          onClick={() => onChange(n)}
        >
          <Star size={24} />
        </button>
      ))}
    </div>
  );
}

function ShareForm({ initial, eligible, submitLabel, onSubmit, onCancel }) {
  const [eventId, setEventId] = useState(initial.eventId ?? "");
  const [rating, setRating] = useState(initial.rating ?? 0);
  const [text, setText] = useState(initial.text ?? "");
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    const found = validateShare({ eventId, rating, text }, !!eligible);
    setErrors(found);
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      await onSubmit({ eventId, rating, text });
    } catch (failure) {
      setErrors({ ...failure.fields, form: failure.message });
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="share-form" onSubmit={submit} noValidate>
      {errors.form && <Notice error>{errors.form}</Notice>}
      {eligible && (
        <Field label="活動 *" name="eventId" errors={errors}>
          <select
            id="eventId"
            value={eventId}
            onChange={(e) => setEventId(e.target.value)}
          >
            <option value="">選擇你參加過的活動</option>
            {eligible.map((e) => (
              <option key={e.eventId} value={e.eventId}>
                {e.title}
              </option>
            ))}
          </select>
        </Field>
      )}
      <Field label="評分 *" name="rating" errors={errors}>
        <StarPicker value={rating} onChange={setRating} />
      </Field>
      <Field
        label="心得"
        name="text"
        errors={errors}
        hint={`${length(text)} / 300 字・可以只評分`}
      >
        <textarea
          id="text"
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="分享這場活動的感受，讓更多人認識它。"
        />
      </Field>
      <div className="actions">
        {onCancel && (
          <Button secondary type="button" onClick={onCancel}>
            取消
          </Button>
        )}
        <Button type="submit" disabled={busy}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}

export function SharingBoard() {
  const { state, api, toast } = useApp();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [composing, setComposing] = useState(false);
  const [editing, setEditing] = useState(null);
  const opened = useRef(false);
  const [deleting, setDeleting] = useState(null);
  const preset = new URLSearchParams(location.hash.split("?")[1]).get("event");
  const load = async () => {
    try {
      setData(await api.board());
      setError("");
    } catch (failure) {
      setError(failure.message);
    }
  };
  useEffect(() => {
    load();
  }, [state.user?.id]);
  useEffect(() => {
    // Arriving from an event page opens the form with that event chosen.
    if (!opened.current && data?.eligible.some((e) => e.eventId === preset)) {
      opened.current = true;
      setComposing(true);
    }
  }, [data]);
  const create = async ({ eventId, rating, text }) => {
    await api.createShare(eventId, { rating, text });
    setComposing(false);
    await load();
    toast("評價已發表");
  };
  const update = async ({ rating, text }) => {
    await api.updateShare(editing.id, { rating, text });
    setEditing(null);
    await load();
    toast("評價已更新");
  };
  const remove = async () => {
    try {
      await api.deleteShare(deleting.id);
      setDeleting(null);
      await load();
      toast("評價已刪除，之後可以重新發表");
    } catch (failure) {
      setError(failure.message);
      setDeleting(null);
    }
  };
  return (
    <>
      <PageTitle
        title="分享討論"
        subtitle="活動結束後，已簽到的參與者可以留下評分與心得。"
        action={
          state.user ? (
            <Button onClick={() => setComposing(true)} disabled={!data}>
              <Plus size={16} />
              發表評價
            </Button>
          ) : (
            <Button secondary onClick={() => go("/login?next=/board")}>
              登入後發表評價
            </Button>
          )
        }
      />
      {error && <Notice error>{error}</Notice>}
      {state.user && data && !data.eligible.length && (
        <p className="muted share-hint">
          目前沒有可以評價的活動。活動結束後，已核准並完成簽到的參與者才能發表，每場活動一篇。
        </p>
      )}
      <h2 className="list-heading">大家的分享</h2>
      {!data ? null : data.shares.length ? (
        <div className="share-list">
          {data.shares.map((share) => (
            <article className="share-card" key={share.id}>
              <header>
                <div className="share-title">
                  {share.event.id ? (
                    <a href={`#/events/${share.event.id}`}>
                      <h3>{share.event.title}</h3>
                    </a>
                  ) : (
                    <h3>{share.event.title}</h3>
                  )}
                  <small className="muted">
                    {share.event.visibility === "PUBLIC"
                      ? `${share.event.region}・`
                      : share.event.visibility === "PRIVATE_ROOM"
                        ? "私人活動・"
                        : "指定名單活動・"}
                    <a href={`#/profiles/${share.event.hostId}`}>{share.event.hostNickname}</a> 發起
                  </small>
                </div>
                <Stars value={share.rating} />
              </header>
              <ShareText
                key={share.updatedAt ?? share.createdAt}
                text={share.text}
              />
              <footer>
                <span className="actions"><ReportButton reviewId={share.id} title={share.event.title} /><RemoveReview reviewId={share.id} title={share.event.title} onRemoved={load} /></span>
                <small className="muted">
                  {share.authorNickname}・{formatTime(share.createdAt)}
                  {share.updatedAt && "・已編輯"}
                </small>
                {share.mine && (
                  <span className="actions">
                    <Button
                      secondary
                      className="compact"
                      onClick={() => setEditing(share)}
                    >
                      <Pencil size={14} />
                      修改
                    </Button>
                    <Button
                      secondary
                      className="compact"
                      onClick={() => setDeleting(share)}
                    >
                      <Trash2 size={14} />
                      刪除
                    </Button>
                  </span>
                )}
              </footer>
            </article>
          ))}
        </div>
      ) : (
        <Empty icon={MessageSquare} title="還沒有人分享">
          活動結束後，參與者的評價會出現在這裡。
        </Empty>
      )}
      {composing && data && !data.eligible.length && (
        <Dialog
          title="目前沒有可以評價的活動"
          onClose={() => setComposing(false)}
        >
          <p>要發表評價，需要同時符合：</p>
          <ul className="share-rules">
            {!state.user.verified && <li>已完成信箱驗證</li>}
            <li>活動已經結束</li>
            <li>你的報名已被核准</li>
            <li>你有在活動現場完成簽到</li>
          </ul>
          <p className="muted">
            每場活動只能發表一篇；你自己辦的活動不能評價。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => go("/registrations")}>
              查看我的報名
            </Button>
            <Button onClick={() => setComposing(false)}>知道了</Button>
          </div>
        </Dialog>
      )}
      {composing && data?.eligible.length > 0 && (
        <Dialog title="發表評價" onClose={() => setComposing(false)}>
          <ShareForm
            initial={{
              eventId: data.eligible.some((e) => e.eventId === preset)
                ? preset
                : "",
            }}
            eligible={data.eligible}
            submitLabel="發表評價"
            onSubmit={create}
            onCancel={() => setComposing(false)}
          />
        </Dialog>
      )}
      {editing && (
        <Dialog
          title={`修改評價：${editing.event.title}`}
          onClose={() => setEditing(null)}
        >
          <ShareForm
            initial={editing}
            submitLabel="儲存修改"
            onSubmit={update}
            onCancel={() => setEditing(null)}
          />
        </Dialog>
      )}
      {deleting && (
        <Dialog title="刪除這篇評價" onClose={() => setDeleting(null)}>
          <p>
            刪除後其他人就看不到這篇評價。你之後仍可以對同一場活動重新發表一篇。
          </p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setDeleting(null)}>
              取消
            </Button>
            <Button onClick={remove}>確認刪除</Button>
          </div>
        </Dialog>
      )}
    </>
  );
}

export const goToShare = (eventId) => go(`/board?event=${eventId}`);
