import { useEffect, useState } from "react";
import { STATUS } from "../domain.js";
import { Button, Dialog, Field, Notice, PageTitle, useApp } from "../ui.jsx";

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
    <PageTitle title="活動管理" subtitle="從活動清單選取或輸入活動 ID，執行下架或指派既有共同主辦並重新開啟。" />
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

function GovernancePanel({ defaultKind = "member", externalSelection = null, onMutated = null, onMemberLoaded = null }) {
  const { api, toast } = useApp();
  const [kind, setKind] = useState(defaultKind);
  const [reference, setReference] = useState("");
  const [target, setTarget] = useState(null);
  const [reason, setReason] = useState("");
  const [action, setAction] = useState(null);
  const [refreshNeeded, setRefreshNeeded] = useState(false);
  const [successorId, setSuccessor] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (fn) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  useEffect(() => {
    if (!externalSelection?.id) return;
    const nextKind = externalSelection.kind || defaultKind;
    setKind(nextKind);
    setReference(externalSelection.id);
    setTarget(null);
    run(async () => {
      if (nextKind === "event") {
        setTarget(await api.lookupGovernanceEvent(externalSelection.id));
      } else {
        const member = await api.lookupMember(externalSelection.id);
        setTarget({ ...member, ...(await api.memberGovernance(member.id)) });
        onMemberLoaded?.(member);
      }
      setReason("");
      setSuccessor("");
      setRefreshNeeded(false);
    });
  }, [externalSelection?.seq]);
  const labels = { reopen: "指派並重新開啟", takedown: "下架活動", "prepare-suspension": "停權前：下架全部未結束活動", suspend: "停權會員", restore: "恢復帳號" };
  const valid = [...reason.trim()].length >= 1 && [...reason.trim()].length <= 1000;
  return <section className="admin-section" aria-label="帳號與活動治理">
    <h2>{defaultKind === "event" && kind === "event" ? "活動下架與接任復開" : "帳號與活動治理"}</h2>
    {error && <Notice error>{error}</Notice>}
    <form onSubmit={(e) => { e.preventDefault(); setTarget(null); run(async () => {
      if (kind === "event") setTarget(await api.lookupGovernanceEvent(reference.trim()));
      else {
        const member = await api.lookupMember(reference.trim());
        setTarget({ ...member, ...await api.memberGovernance(member.id) });
        onMemberLoaded?.(member);
      }
      setReason(""); setSuccessor(""); setRefreshNeeded(false);
    }); }}>
      <Field label="管理目標" name="governanceKind"><select id="governanceKind" disabled={busy} value={kind} onChange={(e) => { setKind(e.target.value); setTarget(null); }}><option value="member">會員</option><option value="event">活動</option></select></Field>
      <Field label={kind === "member" ? "治理會員完整 Email 或 ID" : "活動 ID"} name="governanceReference" disabled={busy} value={reference} onChange={(e) => { setReference(e.target.value); setTarget(null); }} />
      <Button disabled={busy || !reference.trim()}>查詢管理目標</Button>
    </form>
    {target && <>
      <h3>{target.nickname || target.title}</h3><p className="tabular">ID：{target.id} · 狀態：{target.status}</p>
      {target.requiredEvents?.length > 0 && <><p>停權前須先下架以下所有未結束活動（包含草稿）：</p><ul>{target.requiredEvents.map((event) => <li key={event.id}>{event.title}（{event.id} / {event.status}）</li>)}</ul></>}
      {refreshNeeded && <Button disabled={busy} onClick={() => run(async () => {
        const fresh = await api.memberGovernance(target.id);
        setTarget({ ...target, ...fresh }); setRefreshNeeded(false);
      })}>重新載入管理狀態</Button>}
      <Field label="管理原因（1～1,000 字）" name="governanceReason"><textarea id="governanceReason" disabled={busy} value={reason} onChange={(e) => setReason(e.target.value)} required /></Field>
      {kind === "event" && target.status === "TAKEN_DOWN" && target.takedownReason === "OWNER_SUSPENDED" && <>
        <Field label="新 Owner（現任共同主辦）" name="successorId"><select id="successorId" value={successorId} disabled={busy} onChange={e => setSuccessor(e.target.value)}><option value="">選擇有效共同主辦人</option>{target.successors?.map(c => <option key={c.id} value={c.id}>{c.nickname}（{c.id}）</option>)}</select></Field>
        {!target.successors?.length && <Notice>目前沒有有效的既有共同主辦人可接任。</Notice>}
        <Button disabled={busy || !valid || !successorId || (target.endAt && target.endAt <= Date.now())} onClick={() => setAction("reopen")}>指派並重新開啟</Button>
      </>}
      {kind === "event" ? <Button disabled={busy || refreshNeeded || !valid || !target.published || target.status === "TAKEN_DOWN"} onClick={() => setAction("takedown")}>下架活動</Button> : target.status === "SUSPENDED" ?
        <Button disabled={busy || refreshNeeded || !valid} onClick={() => setAction("restore")}>恢復帳號</Button> : <>
          {!!target.requiredEvents?.length && <Button disabled={busy || refreshNeeded || !valid} onClick={() => setAction("prepare-suspension")}>停權前：下架全部未結束活動</Button>}
          <Button disabled={busy || refreshNeeded || !valid || !!target.requiredEvents?.length} onClick={() => setAction("suspend")}>停權會員</Button>
        </>}
    </>}
    {action && <Dialog title={`確認${labels[action]}`} onClose={() => !busy && setAction(null)}>
      {error && <Notice error>{error}</Notice>}
      <p>目標：{target.nickname || target.title}（{target.id}）</p><p>原因：{reason}</p>
      <p>{action === "reopen" ? `由 ${target.successors?.find(c => c.id === successorId)?.nickname} 接任並復開，沿用原訂時間，不解除原 Owner 停權或恢復過期資格。` : action === "suspend" ? "將取消尚未開始活動的有效報名與候補，帳號無法執行會員操作。" : action === "restore" ? "解停不會恢復任何原報名或已下架活動。" : "下架後停止報名、審核、遞補與簽到，原期限繼續計算。此操作不會自動接任或重新開啟活動。"}</p>
      <Button disabled={busy} onClick={() => run(async () => {
        const values = { reason, confirmed: true };
        if (action === "reopen") { const result = await api.reopenEvent(target.id, { ...values, successorId }); setTarget({ ...target, ...result }); onMutated?.(); }
        else if (action === "takedown") { await api.takeDownEvent(target.id, values); setTarget({ ...target, status: "TAKEN_DOWN" }); onMutated?.(); }
        else {
          const result = await api.governMember(target.id, action, values);
          // The write committed. A failed read must never leave its confirmation retryable.
          toast("管理處置已完成"); setAction(null); setReason("");
          if (action === "prepare-suspension") {
            setRefreshNeeded(true);
            try {
              const fresh = await api.memberGovernance(target.id);
              setTarget({ ...target, ...fresh }); setRefreshNeeded(false);
            } catch { setError("處置已完成，但狀態更新失敗，請重新載入管理狀態。"); }
          } else setTarget({ ...target, ...result });
          onMutated?.();
          return;
        }
        toast("管理處置已完成"); setAction(null); setReason("");
      })}>確認執行</Button>
    </Dialog>}
  </section>;
}
