import { useEffect, useState } from "react";
import { OWNERSHIP_NOMINATION_STATUS, STATUS } from "../domain.js";
import { Button, Dialog, Field, Notice, PageTitle, Status, useApp } from "../ui.jsx";
import { useRequestScope } from "../useRequestScope.js";

import { AdminNav } from "./Moderation.jsx";

export function AdminEvents() {
  const { state, api } = useApp();
  const [events, setEvents] = useState(null);
  const [listError, setListError] = useState("");
  const [selection, setSelection] = useState(null);
  const authorized = state.user?.active && state.user?.verified && state.user?.role === "ADMIN";
  const loadEvents = async () => {
    try {
      const next = await api.adminEvents();
      if (Array.isArray(next?.events)) {
        setEvents(next.events);
        setListError("");
      }
    } catch (e) {
      if (e.status && e.status !== 404) setListError(e.message);
    }
  };
  useEffect(() => { if (authorized) loadEvents(); }, [authorized]);
  if (!authorized) return <Notice error>沒有管理權限</Notice>;
  return <div className="admin-page">
    <PageTitle title="活動管理" subtitle="選取活動以執行下架、主辦權移轉或重新開啟。" />
    <AdminNav />
    {listError && <Notice error>{listError}<Button secondary onClick={loadEvents}>重新載入活動清單</Button></Notice>}
    {events && <section className="admin-section">
      <h2>活動清單</h2>
      <div className="admin-table-wrap">
        <table className="admin-table">
          <thead><tr><th>活動</th><th>主辦</th><th>目前狀態</th><th>操作</th></tr></thead>
          <tbody>
            {events.length ? events.map((event) => <tr key={event.id}>
              <td><strong>{event.title}</strong><small className="muted block tabular">ID：{event.id}</small></td>
              <td>{event.ownerNickname}</td>
              <td>{STATUS[event.status] || event.status}</td>
              <td><Button secondary compact onClick={() => setSelection(prev => ({ kind: "event", id: event.id, seq: (prev?.seq || 0) + 1 }))}>管理活動</Button></td>
            </tr>) : <tr><td colSpan="4">目前沒有活動紀錄。</td></tr>}
          </tbody>
        </table>
      </div>
    </section>}
    <GovernancePanel defaultKind="event" externalSelection={selection} onMutated={loadEvents} />
  </div>;
}

export function AdminMembers() {
  const { state, api, toast } = useApp();
  const [members, setMembers] = useState(null);
  const [listError, setListError] = useState("");
  const [selection, setSelection] = useState(null);
  const [reference, setReference] = useState("");
  const [target, setTarget] = useState(null);
  const [gender, setGender] = useState("");
  const [birthday, setBirthday] = useState("");
  const [reason, setReason] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const authorized = state.user?.active && state.user?.verified && state.user?.role === "ADMIN";
  const loadMembers = async () => {
    try {
      const next = await api.adminMembers();
      if (Array.isArray(next?.members)) {
        setMembers(next.members);
        setListError("");
      }
    } catch (e) {
      if (e.status && e.status !== 404) setListError(e.message);
    }
  };
  useEffect(() => { if (authorized) loadMembers(); }, [authorized]);
  if (!authorized) return <Notice error>沒有管理權限</Notice>;
  const attempt = async (fn) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const syncMemberTarget = (found) => {
    setTarget(found);
    setGender(found.gender);
    setBirthday(found.birthday);
    setReason("");
    setReference(found.id);
    setError("");
  };
  const changes = { ...(gender !== target?.gender ? { gender } : {}), ...(birthday !== target?.birthday ? { birthday } : {}) };
  return <div className="admin-page">
    <PageTitle title="會員管理" subtitle="選取或查詢會員，執行停權／恢復或協助更正性別與生日。" />
    <AdminNav />
    {listError && <Notice error>{listError}<Button secondary onClick={loadMembers}>重新載入會員清單</Button></Notice>}
    {members && <section className="admin-section">
      <h2>會員清單</h2>
      <div className="admin-table-wrap">
        <table className="admin-table">
          <thead><tr><th>暱稱</th><th>Email（Admin 可見）</th><th>狀態</th><th>操作</th></tr></thead>
          <tbody>
            {members.length ? members.map((member) => <tr key={member.id}>
              <td>{member.nickname}{member.role === "ADMIN" ? "（平台管理員）" : ""}</td>
              <td className="tabular">{member.email}</td>
              <td>{member.status === "SUSPENDED" ? "已停權" : member.verified ? "有效會員" : "待驗證"}</td>
              <td><Button secondary compact onClick={() => setSelection(prev => ({ kind: "member", id: member.id, seq: (prev?.seq || 0) + 1 }))}>管理會員</Button></td>
            </tr>) : <tr><td colSpan="4">目前沒有會員紀錄。</td></tr>}
          </tbody>
        </table>
      </div>
    </section>}
    <GovernancePanel defaultKind="member" externalSelection={selection} onMutated={loadMembers} onMemberLoaded={syncMemberTarget} />
    <section className="admin-section" aria-label="會員資料更正">
      <h2>會員資料更正</h2>
      {error && <Notice error>{error}</Notice>}
      <form onSubmit={(e) => { e.preventDefault(); setTarget(null); attempt(async () => {
        const found = await api.lookupMember(reference.trim()); setTarget(found); setGender(found.gender); setBirthday(found.birthday); setReason("");
      }); }}>
        <Field label="完整 Email 或會員 ID" name="memberReference" value={reference} disabled={busy} onChange={(e) => { setReference(e.target.value); setTarget(null); }} />
        <Button disabled={busy || !reference.trim()}>查詢會員</Button>
      </form>
      {target && <form onSubmit={(e) => { e.preventDefault(); setConfirm(true); }}>
        <h3>{target.nickname}</h3><p className="tabular">會員 ID：{target.id}</p>
        <Field label="性別" name="correctionGender"><select id="correctionGender" value={gender} onChange={(e) => setGender(e.target.value)}><option value="MALE">男</option><option value="FEMALE">女</option><option value="OTHER">其它</option></select></Field>
        <Field label="生日" name="correctionBirthday" type="date" value={birthday} onChange={(e) => setBirthday(e.target.value)} required />
        <Field label="更正原因（1～500 字）" name="correctionReason"><textarea id="correctionReason" value={reason} onChange={(e) => setReason(e.target.value)} required /></Field>
        <p className="hint">生日更正為未滿 18 歲不會自動停權、取消報名或清除驗證；是否停權須另走上方治理流程。</p>
        <Button disabled={busy || !Object.keys(changes).length || !reason.trim() || [...reason.trim()].length > 500}>確認更正內容</Button>
      </form>}
    </section>
    {confirm && <Dialog title="確認會員資料更正" onClose={() => !busy && setConfirm(false)}>
      {error && <Notice error>{error}</Notice>}
      <p>更正 {target.nickname}（{target.id}）</p>
      {changes.gender && <p>性別：{{MALE:"男",FEMALE:"女",OTHER:"其它"}[gender]}</p>}
      {changes.birthday && <p>生日：{birthday}</p>}
      <p>原因：{reason}</p>
      <Button disabled={busy} onClick={() => attempt(async () => {
        const saved = await api.correctMember(target.id, { ...changes, reason, confirmed: true });
        setTarget(saved); setGender(saved.gender); setBirthday(saved.birthday); setReason(""); setConfirm(false); toast("會員資料已更正"); loadMembers();
      })}>確認並儲存</Button>
    </Dialog>}
  </div>;
}

const GOVERNANCE_ACTIONS = {
  nominate: ["提名接任主辦", "候選人會收到接任提名，並可在通知中心回覆。", "已送出接任提名"],
  transfer: ["主辦權移轉", "移轉後由候選人擔任現任主辦，活動維持原狀態。", "已完成主辦權移轉"],
  reopen: ["重新開啟活動", "活動將沿用現任主辦、原訂時程及仍有效的參與資格。", "活動已重新開啟"],
  takedown: ["下架活動", "下架後停止報名、審核、遞補與簽到，原期限繼續計算。"],
  "prepare-suspension": ["停權前：下架全部未結束活動", "下架後停止報名、審核、遞補與簽到，原期限繼續計算。"],
  suspend: ["停權會員", "將取消尚未開始活動的有效報名與候補，帳號無法執行會員操作。"],
  restore: ["恢復帳號", "解停後須另行處理活動復開。原報名維持處置後的狀態。"],
};
const TRANSFER_BASIS = {
  OWNER_SUSPENDED: "現任主辦停權",
  OWNER_CONSENT: "現任主辦明確同意交接",
  OTHER_VERIFIABLE: "其他可查證的依據",
};
const REOPEN_RESOLUTION = {
  REASON_RESOLVED: "下架原因已排除",
  ORIGINAL_DECISION_INCORRECT: "原下架處置有誤",
};
const TAKEDOWN_REASON = {
  OWNER_SUSPENDED: "主辦停權",
  OTHER_VIOLATION: "一般治理下架",
};

function GovernancePanel({ defaultKind = "member", externalSelection = null, onMutated = null, onMemberLoaded = null }) {
  const { api, now, toast } = useApp();
  const scope = useRequestScope();
  const [kind, setKind] = useState(defaultKind);
  const [reference, setReference] = useState("");
  const [target, setTarget] = useState(null);
  const [reason, setReason] = useState("");
  const [action, setAction] = useState(null);
  const [refreshNeeded, setRefreshNeeded] = useState(false);
  const [successorId, setSuccessor] = useState("");
  const [basis, setBasis] = useState("");
  const [resolution, setResolution] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const clearInputs = () => {
    setReason("");
    setSuccessor("");
    setBasis("");
    setResolution("");
  };
  const run = async (operation) => {
    const sequence = ++scope.current.sequence;
    const isCurrent = () => scope.current.active && scope.current.sequence === sequence;
    setBusy(true);
    setError("");
    try {
      await operation(isCurrent);
    } catch (e) {
      if (isCurrent()) setError(e.message);
    } finally {
      if (isCurrent()) setBusy(false);
    }
  };
  const lookup = (nextKind, nextReference) => {
    setAction(null);
    setTarget(null);
    clearInputs();
    setRefreshNeeded(false);
    return run(async (isCurrent) => {
      if (nextKind === "event") {
        const event = await api.lookupGovernanceEvent(nextReference);
        if (isCurrent()) setTarget(event);
      } else {
        const member = await api.lookupMember(nextReference);
        if (!isCurrent()) return;
        const governance = await api.memberGovernance(member.id);
        if (!isCurrent()) return;
        setTarget({ ...member, ...governance });
        onMemberLoaded?.(member);
      }
    });
  };
  useEffect(() => {
    if (!externalSelection?.id) return;
    const nextKind = externalSelection.kind || defaultKind;
    setKind(nextKind);
    setReference(externalSelection.id);
    lookup(nextKind, externalSelection.id);
  }, [externalSelection?.seq]);

  const refreshTarget = async (isCurrent) => {
    const fresh = kind === "event"
      ? await api.lookupGovernanceEvent(target.id)
      : await api.memberGovernance(target.id);
    if (!isCurrent()) return;
    setTarget({ ...target, ...fresh });
    setRefreshNeeded(false);
  };
  const execute = () => run(async (isCurrent) => {
    const values = { reason, confirmed: true };
    let result;
    if (action.type === "nominate") {
      await api.nominateOwner(target.id, { ...values, successorId, basis });
    } else if (action.type === "transfer") {
      await api.transferOwner(target.id, action.nomination.id);
    } else if (action.type === "reopen") {
      result = await api.reopenEvent(target.id, { ...values, resolution, version: target.version });
    } else if (action.type === "takedown") {
      await api.takeDownEvent(target.id, values);
    } else {
      result = await api.governMember(target.id, action.type, values);
    }
    if (!isCurrent()) return;
    // The write has committed, even if the follow-up read fails.
    setAction(null);
    clearInputs();
    toast(action.type === "reopen" && result?.status === "CANCELLED"
      ? "已解除下架處置，活動維持已取消。"
      : GOVERNANCE_ACTIONS[action.type][2] || "管理處置已完成");
    onMutated?.();
    if (kind !== "event" && action.type !== "prepare-suspension") {
      setTarget({ ...target, ...result });
      return;
    }
    setRefreshNeeded(true);
    try {
      await refreshTarget(isCurrent);
    } catch {
      if (isCurrent()) setError("處置已完成，但狀態更新失敗，請重新載入管理狀態。");
    }
  });

  const disabled = busy || refreshNeeded;
  const valid = [...reason.trim()].length >= 1 && [...reason.trim()].length <= 1000;
  const selectedCandidate = target?.successors?.find((candidate) => candidate.id === successorId);
  const deadlinePassed = target?.endAt != null && target.endAt <= now;
  const actionCopy = action && GOVERNANCE_ACTIONS[action.type];
  return <section className="admin-section" aria-label="帳號與活動治理">
    <h2>{defaultKind === "event" && kind === "event" ? "活動治理" : "帳號與活動治理"}</h2>
    {error && !action && <Notice error>{error}</Notice>}
    <form onSubmit={(e) => { e.preventDefault(); lookup(kind, reference.trim()); }}>
      <Field label="管理目標" name="governanceKind">
        <select id="governanceKind" disabled={busy} value={kind} onChange={(e) => { setKind(e.target.value); setTarget(null); }}>
          <option value="member">會員</option><option value="event">活動</option>
        </select>
      </Field>
      <Field label={kind === "member" ? "治理會員完整 Email 或 ID" : "活動 ID"} name="governanceReference" disabled={busy} value={reference} onChange={(e) => { setReference(e.target.value); setTarget(null); }} />
      <Button disabled={busy || !reference.trim()}>查詢管理目標</Button>
    </form>
    {target && <>
      <h3>{target.nickname || target.title}</h3>
      <p className="tabular">ID：{target.id} · 狀態：{STATUS[target.status] || target.status}</p>
      {kind === "event" && target.ownerId && <p>現任主辦：{target.ownerNickname || target.ownerId}</p>}
      {target.requiredEvents?.length > 0 && <><p>停權前須先下架以下所有未結束活動（包含草稿）：</p><ul>{target.requiredEvents.map((event) => <li key={event.id}>{event.title}（{event.id} / {event.status}）</li>)}</ul></>}
      {(kind === "event" || refreshNeeded) && <Button secondary disabled={busy} onClick={() => run(refreshTarget)}>重新載入管理狀態</Button>}
      <Field label="管理原因（1～1,000 字）" name="governanceReason">
        <textarea id="governanceReason" disabled={busy} value={reason} onChange={(e) => setReason(e.target.value)} required />
      </Field>
      {kind === "event" ? <>
        <section className="governance-action" aria-labelledby="ownership-transfer-heading">
          <h4 id="ownership-transfer-heading">主辦權移轉</h4>
          <Field label="交接依據" name="transferBasis">
            <select id="transferBasis" value={basis} disabled={disabled} onChange={(e) => setBasis(e.target.value)}>
              <option value="">選擇交接依據</option>
              {Object.entries(TRANSFER_BASIS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </Field>
          <Field label="接任候選人" name="successorId" hint={target.hasCohosts ? "候選人須為合格的在任共同主辦人。" : "此活動無在任共同主辦人，可提名合格會員。"}>
            <select id="successorId" value={successorId} disabled={disabled || !target.successors?.length} onChange={(e) => setSuccessor(e.target.value)}>
              <option value="">選擇接任候選人</option>
              {target.successors?.map(({ id, nickname }) => <option key={id} value={id}>{nickname}（{id}）</option>)}
            </select>
          </Field>
          {!target.successors?.length && <p className="muted">目前沒有符合資格的候選人。</p>}
          <Button disabled={disabled || !valid || !basis || !selectedCandidate} onClick={() => setAction({ type: "nominate" })}>提名接任主辦</Button>
          {!!target.nominations?.length && <ul className="governance-nominations">
            {target.nominations.map((nomination) => <li key={nomination.id}>
              <strong>{nomination.candidateNickname}（{nomination.candidateId}）</strong>
              <Status value={nomination.status}>{OWNERSHIP_NOMINATION_STATUS[nomination.status]}</Status>
              {nomination.status === "ACCEPTED" && <Button secondary disabled={disabled} onClick={() => setAction({ type: "transfer", nomination })}>確認主辦權移轉</Button>}
            </li>)}
          </ul>}
        </section>
        {target.status === "TAKEN_DOWN" && <section className="governance-action" aria-labelledby="reopen-event-heading">
          <h4 id="reopen-event-heading">重新開啟活動</h4>
          {target.takedownReason && <p>原下架原因：{TAKEDOWN_REASON[target.takedownReason] || target.takedownReason}</p>}
          {target.takedownExplanation && <p className="admin-prose">{target.takedownExplanation}</p>}
          {!target.ownerEligible && <p className="muted">現任主辦須具管理資格，才能重新開啟活動。</p>}
          {deadlinePassed && <p className="muted">活動已到原訂結束時間。</p>}
          <Field label="復開判定" name="reopenResolution">
            <select id="reopenResolution" value={resolution} disabled={disabled} onChange={(e) => setResolution(e.target.value)}>
              <option value="">選擇復開判定</option>
              {Object.entries(REOPEN_RESOLUTION).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </Field>
          <Button disabled={disabled || !valid || !target.ownerEligible || deadlinePassed || !resolution} onClick={() => setAction({ type: "reopen" })}>重新開啟活動</Button>
        </section>}
        <Button secondary disabled={disabled || !valid || !target.published || target.status === "TAKEN_DOWN"} onClick={() => setAction({ type: "takedown" })}>下架活動</Button>
      </> : target.status === "SUSPENDED" ?
        <Button disabled={disabled || !valid} onClick={() => setAction({ type: "restore" })}>恢復帳號</Button> : <>
          {!!target.requiredEvents?.length && <Button disabled={disabled || !valid} onClick={() => setAction({ type: "prepare-suspension" })}>停權前：下架全部未結束活動</Button>}
          <Button disabled={disabled || !valid || !!target.requiredEvents?.length} onClick={() => setAction({ type: "suspend" })}>停權會員</Button>
        </>}
    </>}
    {action && <Dialog title={`確認${actionCopy[0]}`} onClose={() => !busy && setAction(null)}>
      {error && <Notice error>{error}</Notice>}
      <p>目標：{target.nickname || target.title}（{target.id}）</p>
      {action.type !== "transfer" && <p>原因：{reason}</p>}
      {action.type === "nominate" && <><p>候選人：{selectedCandidate.nickname}</p><p>交接依據：{TRANSFER_BASIS[basis]}</p></>}
      {action.type === "transfer" && <>
        <p>接任主辦：{action.nomination.candidateNickname}</p>
        <p>請重新確認交接依據仍有效。</p>
        {action.nomination.basis && <p>交接依據：{TRANSFER_BASIS[action.nomination.basis]}</p>}
        {action.nomination.reason && <p className="admin-prose">提名原因：{action.nomination.reason}</p>}
      </>}
      {action.type === "reopen" && <p>復開判定：{REOPEN_RESOLUTION[resolution]}</p>}
      <p>{actionCopy[1]}</p>
      <Button disabled={busy} onClick={execute}>確認執行</Button>
    </Dialog>}
  </section>;
}
