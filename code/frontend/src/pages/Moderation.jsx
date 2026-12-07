import { useEffect, useState } from "react";
import { Button, Dialog, Field, Notice, PageTitle, useApp } from "../ui.jsx";

const statuses = { PENDING: "未處理", IN_PROGRESS: "處理中", CLOSED: "已結案" };
const pollModes = { PUBLIC: "公開", PRIVATE_ROOM: "私人房間", INVITATION_ONLY: "指定名單" };
const auditActions = {
  TAKE_DOWN_EVENT: "下架活動",
  NOMINATE_OWNER: "提名接任主辦",
  RESPOND_OWNERSHIP_NOMINATION: "回覆接任提名",
  TRANSFER_OWNER: "移轉主辦權",
  REOPEN_EVENT: "重新開啟活動",
  SUSPEND_MEMBER: "停權會員",
  RESTORE_MEMBER: "恢復帳號",
  CORRECT_MEMBER: "更正會員資料",
  HANDLE_REPORT: "更新檢舉案件",
  REMOVE_REVIEW: "管理刪除評論",
  CREATE_OPTION: "新增選項",
  UPDATE_OPTION: "修改選項",
  APPOINT_COHOST: "指派共同主辦",
  REMOVE_COHOST: "移除共同主辦",
  CANCEL_EVENT: "取消活動",
  DELETE_DRAFT: "刪除草稿",
  CLOSE_REGISTRATION_EARLY: "提前截止報名",
  MANUAL_OFFER: "人工發出邀請",
  AUTO_OFFER: "系統發出遞補邀請",
  MANUAL_CHECK_IN: "人工簽到",
  SELF_CANCEL_REGISTRATION: "自行取消報名",
  CANCEL_REQUEST_APPROVE: "核准取消報名",
  CANCEL_REQUEST_REJECT: "婉拒取消報名",
  CANCEL_REQUEST_APPROVED: "核准取消報名",
  CANCEL_REQUEST_REJECTED: "婉拒取消報名",
  CANCEL_REQUEST_AUTO_APPROVED: "系統自動核准取消報名",
};
const auditTargets = {
  EVENT: "活動",
  USER: "會員",
  REPORT: "檢舉案件",
  REVIEW: "評論",
  CATEGORY: "活動分類",
  REPORT_REASON: "檢舉原因",
  REGISTRATION: "報名",
};
const caseTime = value => value ? new Date(value).toLocaleString("zh-TW", { timeZone: "Asia/Taipei", hour12: false }) : "—";
const validText = (s, min = 1) => [...s.trim().replace(/\r\n?/g, "\n")].length >= min && [...s.trim().replace(/\r\n?/g, "\n")].length <= 1000;
export function AdminNav() {
  return <nav className="admin-tabs" aria-label="平台管理">{[
    ["reports", "檢舉處理"],
    ["events", "活動管理"],
    ["members", "會員管理"],
    ["options", "分類與原因"],
    ["audit", "操作稽核"],
    ["polls", "調查聚合統計"],
  ].map(([path, label]) => <a key={path} href={`#/admin/${path}`} aria-current={location.hash.split("?")[0] === `#/admin/${path}` ? "page" : undefined}>{label}</a>)}</nav>;
}

export function ReportButton({ eventId, reviewId, title }) {
  const { state, api, toast } = useApp();
  const [open, setOpen] = useState(false), [reasonId, setReason] = useState(""), [explanation, setExplanation] = useState("");
  const [reasons, setReasons] = useState([]), [busy, setBusy] = useState(false), [error, setError] = useState("");
  if (!state.user?.active || !state.user?.verified) return null;
  const target = reviewId ? "REVIEW" : "EVENT";
  return <><Button secondary onClick={async () => {
    setOpen(true); setError(""); setReason(""); setExplanation(""); setBusy(true);
    try { setReasons((await api.options()).reasons.filter(r => r.active && r.targets.includes(target))); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }}>{reviewId ? "檢舉評論" : "檢舉活動"}</Button>
    {open && <Dialog title={reviewId ? "檢舉評論" : "檢舉活動"} onClose={() => !busy && setOpen(false)}>
      <p>{title}</p>{error && <Notice error>{error}</Notice>}
      <form onSubmit={async e => { e.preventDefault(); setBusy(true); setError(""); try {
        await api.submitReport({ ...(reviewId ? { reviewId } : { eventId }), reasonId, explanation });
        setOpen(false); toast("檢舉已送出，將由管理員處理");
      } catch (err) { setError(err.message); } finally { setBusy(false); } }}>
        <Field label="檢舉原因" name="reportReason"><select id="reportReason" value={reasonId} disabled={busy} onChange={e => setReason(e.target.value)} required><option value="">選擇原因</option>{reasons.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select></Field>
        <Field label="檢舉說明（1～1,000 字）" name="reportExplanation"><textarea id="reportExplanation" value={explanation} disabled={busy} onChange={e => setExplanation(e.target.value)} required /></Field>
        {!busy && !reasons.length && <Notice>目前沒有適用的檢舉原因。</Notice>}
        <Button disabled={busy || !reasonId || !validText(explanation)}>送出檢舉</Button>
      </form>
    </Dialog>}
  </>;
}

export function RemoveReview({ reviewId, title, onRemoved }) {
  const { state, api, toast } = useApp();
  const [open, setOpen] = useState(false), [reason, setReason] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState("");
  if (state.user?.role !== "ADMIN" || !state.user?.active || !state.user?.verified) return null;
  return <><Button secondary onClick={() => { setOpen(true); setReason(""); setError(""); }}>管理刪文</Button>
    {open && <Dialog title="確認管理刪文" onClose={() => !busy && setOpen(false)}>
      <p>{title}：刪除後保留處置歷史，作者不能再對同場活動發文。</p>{error && <Notice error>{error}</Notice>}
      <Field label="刪文原因（1～1,000 字）" name="removeReason"><textarea id="removeReason" value={reason} onChange={e => setReason(e.target.value)} disabled={busy} /></Field>
      <Button disabled={busy || !validText(reason)} onClick={async () => { setBusy(true); setError(""); try {
        await api.removeReview(reviewId, { reason, confirmed: true }); setOpen(false); toast("已管理刪除評論"); await onRemoved?.();
      } catch (e) { setError(e.message); } finally { setBusy(false); } }}>確認刪除評論</Button>
    </Dialog>}
  </>;
}

export function AdminReports() {
  const { state, api, toast } = useApp();
  const [data, setData] = useState(null), [error, setError] = useState(""), [filter, setFilter] = useState("");
  const [selected, setSelected] = useState(null), [status, setStatus] = useState("PENDING"), [result, setResult] = useState(""), [note, setNote] = useState(""), [busy, setBusy] = useState(false);
  const authorized = state.user?.active && state.user?.verified && state.user?.role === "ADMIN";
  const load = async () => {
    try {
      const next = await api.reports();
      setData({
        reports: next.reports || [],
        activeReviews: next.activeReviews || [],
        deletedReviews: next.deletedReviews || [],
      });
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => { if (authorized) load(); }, [authorized]);
  if (!authorized) return <Notice error>沒有管理權限</Notice>;
  const rows = data?.reports;
  const visible = rows?.filter(r => !filter || r.status === filter);
  return <div className="admin-page"><PageTitle title="檢舉處理" subtitle="查看檢舉內容並記錄判定；結案不會自動下架、停權或刪文。" /><AdminNav />
    {error && <Notice error>{error}<Button secondary onClick={load}>重新載入案件</Button></Notice>}
    <section className="admin-section">
      <h2>檢舉案件</h2>
      <Field label="案件狀態" name="caseFilter"><select id="caseFilter" value={filter} onChange={e => setFilter(e.target.value)}><option value="">全部</option>{Object.entries(statuses).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></Field>
      <p>{rows ? `${visible.length} 件檢舉` : !error && "正在載入案件…"}</p>
      {visible?.length === 0 && <Notice>目前沒有符合狀態的檢舉案件。</Notice>}
      <div className="admin-case-list">{visible?.map(r => <article className="admin-case" key={r.id}>
        <div><h3>{r.title}</h3><p>{r.reviewId ? "評論" : "活動"} · {r.reasonName}{!r.reasonActive && "（已停用）"} · {statuses[r.status]}</p><p className="admin-prose">{r.explanation}</p></div>
        <Button secondary onClick={() => { setSelected(r); setStatus(r.status); setResult(r.result || ""); setNote(r.note); }}>處理案件</Button>
      </article>)}</div>
    </section>
    <section className="admin-section">
      <h2>評論內容管理</h2>
      {data && !data.activeReviews.length && <p className="muted">尚無可處理的公開評論。</p>}
      <div className="admin-case-list">{data?.activeReviews.map(r => <article className="admin-case" key={r.id}>
        <div><h3>{r.eventTitle}</h3><p>{r.authorNickname} · {"★".repeat(r.rating)}</p><p className="admin-prose">{r.text || "僅評星，未填評論文字"}</p></div>
        <RemoveReview reviewId={r.id} title={r.eventTitle} onRemoved={load} />
      </article>)}</div>
    </section>
    <section className="admin-section">
      <h2>已移除貼文紀錄</h2>
      <div className="admin-table-wrap">
        <table className="admin-table">
          <thead><tr><th>活動</th><th>作者</th><th>刪除狀態</th><th>時間（台灣）</th></tr></thead>
          <tbody>
            {data?.deletedReviews.length ? data.deletedReviews.map(r => <tr key={r.id}>
              <td>{r.eventTitle}</td>
              <td>{r.authorNickname}</td>
              <td>{r.deleteSource === "ADMIN" ? "管理刪除：本場不可重發" : "本人已刪除：合格時可重發"}</td>
              <td className="tabular">{caseTime(r.deletedAt)}</td>
            </tr>) : <tr><td colSpan="4">{data ? "尚無移除紀錄。" : !error ? "正在載入移除紀錄…" : "無法載入移除紀錄。"}</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
    {selected && <Dialog title="處理檢舉案件" onClose={() => !busy && setSelected(null)}>
      <h2>{selected.title}</h2>
      <dl className="admin-prose"><dt>案件 ID</dt><dd>{selected.id}</dd><dt>{selected.reviewId ? "評論 ID" : "活動 ID"}</dt><dd>{selected.reviewId || selected.eventId}</dd><dt>建立時間（台灣時間）</dt><dd>{caseTime(selected.createdAt)}</dd><dt>處理時間（台灣時間）</dt><dd>{caseTime(selected.handledAt)}</dd><dt>處理者 ID</dt><dd>{selected.handledBy || "—"}</dd></dl>
      <p className="admin-prose">{selected.explanation}</p>{selected.reviewId && <blockquote className="admin-prose">評分：{selected.reviewRating ?? "—"} / 5<p>{selected.reviewText || "僅評星，未填評論文字"}</p></blockquote>}
      {error && <Notice error>{error}</Notice>}
      <Field label="處理狀態" name="caseStatus"><select id="caseStatus" value={status} onChange={e => setStatus(e.target.value)}>{Object.entries(statuses).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></Field>
      <Field label="結案判定" name="caseResult"><select id="caseResult" value={result} onChange={e => setResult(e.target.value)}><option value="">尚未判定</option><option value="SUBSTANTIATED">成立</option><option value="UNSUBSTANTIATED">不成立</option></select></Field>
      <Field label="處理說明（最多 1,000 字，結案必填）" name="caseNote"><textarea id="caseNote" value={note} onChange={e => setNote(e.target.value)} /></Field>
      <Button disabled={busy || !validText(note, status === "CLOSED" ? 1 : 0) || (status === "CLOSED" && !result)} onClick={async () => {
        setBusy(true); setError(""); try { await api.handleReport(selected.id, { status, result: result || null, note }); setSelected(null); toast("案件處理已儲存"); await load(); }
        catch(e) { setError(e.message); } finally { setBusy(false); }
      }}>儲存案件處理</Button>
      {selected.reviewId && !selected.reviewDeleted && <RemoveReview reviewId={selected.reviewId} title={selected.title} onRemoved={async () => { setSelected(null); await load(); }} />}
    </Dialog>}
  </div>;
}

export function AdminOptions() {
  const { state, api, refresh, toast } = useApp();
  const [data, setData] = useState(null), [kind, setKind] = useState("categories"), [editing, setEditing] = useState(null);
  const [name, setName] = useState(""), [active, setActive] = useState(true), [targets, setTargets] = useState(["EVENT", "REVIEW"]), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const authorized = state.user?.active && state.user?.verified && state.user?.role === "ADMIN";
  const load = async () => { try { setData(await api.options()); setError(""); } catch(e) { setError(e.message); } };
  useEffect(() => { if (authorized) load(); }, [authorized]);
  if (!authorized) return <Notice error>沒有管理權限</Notice>;
  return <div className="admin-page"><PageTitle title="分類與檢舉原因" subtitle="修改名稱沿用同一 ID；停用後保留既有活動與案件歷史。" /><AdminNav />
    {error && <Notice error>{error}<Button secondary onClick={load}>重新載入選項</Button></Notice>}
    <Field label="選項類型" name="optionKind"><select id="optionKind" value={kind} onChange={e => setKind(e.target.value)}><option value="categories">活動分類</option><option value="reasons">檢舉原因</option></select></Field>
    <Button onClick={() => { setEditing({}); setName(""); setActive(true); setTargets(["EVENT", "REVIEW"]); }}>新增選項</Button>
    {!data && <p>正在載入選項…</p>}
    <div className="admin-option-list">{data?.[kind].map(r => <article className="admin-option" key={r.id}>
      <div><h2>{r.name}</h2><p>{r.active ? "啟用中" : "已停用"}{r.targets && ` · ${r.targets.map(t => t === "EVENT" ? "活動" : "評論").join("、")}`}</p><small>ID：{r.id}</small></div>
      <Button secondary onClick={() => { setEditing(r); setName(r.name); setActive(r.active); setTargets(r.targets || []); }}>編輯選項</Button>
    </article>)}</div>
    {editing && <Dialog title={editing.id ? "編輯選項" : "新增選項"} onClose={() => !busy && setEditing(null)}>
      {error && <Notice error>{error}</Notice>}{editing.id && <p className="admin-prose">ID：{editing.id}</p>}
      <Field label="選項名稱（1～30 字）" name="optionName" value={name} disabled={busy} onChange={e => setName(e.target.value)} />
      {kind === "reasons" && <fieldset><legend>適用檢舉目標（至少一種）</legend>{["EVENT", "REVIEW"].map(t => <label key={t}><input type="checkbox" checked={targets.includes(t)} onChange={e => setTargets(e.target.checked ? [...targets, t] : targets.filter(v => v !== t))} />{t === "EVENT" ? "活動" : "評論"}</label>)}</fieldset>}
      <label className="admin-check"><input type="checkbox" checked={active} onChange={e => setActive(e.target.checked)} />啟用選項</label>
      <Button disabled={busy || !name.trim() || [...name.trim()].length > 30 || (kind === "reasons" && !targets.length)} onClick={async () => {
        setBusy(true); setError(""); try { await api.saveOption(kind, editing.id, { name, active, targets: kind === "reasons" ? targets : [] }); setEditing(null); toast("選項已儲存"); await load(); await refresh(); }
        catch(e) { setError(e.message); } finally { setBusy(false); }
      }}>儲存選項</Button>
    </Dialog>}
  </div>;
}

export function AdminAudit() {
  const { state, api } = useApp();
  const [logs, setLogs] = useState(null), [error, setError] = useState("");
  const authorized = state.user?.active && state.user?.verified && state.user?.role === "ADMIN";
  const load = async () => { try { setLogs((await api.adminAudit()).logs || []); setError(""); } catch (e) { setError(e.message); } };
  useEffect(() => { if (authorized) load(); }, [authorized]);
  if (!authorized) return <Notice error>沒有管理權限</Notice>;
  return <div className="admin-page"><PageTitle title="操作稽核" subtitle="檢視平台管理處置、選項維護與關鍵操作紀錄（台灣時間）。" /><AdminNav />
    {error && <Notice error>{error}<Button secondary onClick={load}>重新載入稽核</Button></Notice>}
    <section className="admin-section">
      <h2>管理操作稽核</h2>
      <div className="admin-table-wrap">
        <table className="admin-table">
          <thead><tr><th>時間（台灣）</th><th>操作者</th><th>動作／目標</th><th>原因／結果</th></tr></thead>
          <tbody>
            {logs?.length ? logs.map(log => <tr key={log.id}>
              <td className="tabular">{caseTime(log.occurredAt)}</td>
              <td>{log.actorNickname}</td>
              <td>{log.legacyCombinedReopen ? "指派並復開" : auditActions[log.action] || log.action} · {auditTargets[log.targetType] || log.targetType}（<span className="tabular">{log.targetId}</span>）</td>
              <td className="admin-prose">{log.summary || "—"}{log.outcome === "FAILED" ? "（失敗）" : ""}</td>
            </tr>) : <tr><td colSpan="4">{logs ? "尚無管理操作紀錄。" : !error ? "正在載入稽核紀錄…" : "無法載入稽核紀錄。"}</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  </div>;
}

export function AdminPolls() {
  const { state, api, now } = useApp();
  const [polls, setPolls] = useState(null), [error, setError] = useState("");
  const authorized = state.user?.active && state.user?.verified && state.user?.role === "ADMIN";
  const load = async () => { try { setPolls((await api.polls()).polls || []); setError(""); } catch (e) { setError(e.message); } };
  useEffect(() => { if (authorized) load(); }, [authorized]);
  if (!authorized) return <Notice error>沒有管理權限</Notice>;
  return <div className="admin-page"><PageTitle title="調查聚合統計" subtitle="只呈現各時段總人數與分開的參與名單，不揭露他人個別選擇或代建活動草稿。" /><AdminNav />
    {error && <Notice error>{error}<Button secondary onClick={load}>重新載入調查</Button></Notice>}
    <Notice>Admin 查看權只包含統計熱度與參與名單，不授予從他人調查建立活動草稿的權限。</Notice>
    <section className="admin-section">
      <h2>全站時間調查列表</h2>
      {!polls && !error && <p>正在載入時間調查…</p>}
      {polls?.length === 0 && <Notice>目前沒有已開放的時間調查。</Notice>}
      <div className="admin-case-list">{polls?.map(p => <article className="admin-case" key={p.id}>
        <div>
          <h3>{p.title}</h3>
          <p>{pollModes[p.accessMode] || p.accessMode} · {now >= p.deadline ? "已截止" : "回覆中"} · 建立者：{p.creator.nickname}</p>
          <p className="tabular muted">截止：{caseTime(p.deadline)}（台灣時間）</p>
        </div>
        <a className="button secondary compact" href={`#/polls/${p.id}`}>查看聚合統計</a>
      </article>)}</div>
    </section>
  </div>;
}
