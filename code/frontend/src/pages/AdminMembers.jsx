import { useState } from "react";
import { Button, Dialog, Field, Notice, PageTitle, useApp } from "../ui.jsx";

export function AdminMembers() {
  const { state, api, toast } = useApp();
  const [reference, setReference] = useState("");
  const [target, setTarget] = useState(null);
  const [gender, setGender] = useState("");
  const [birthday, setBirthday] = useState("");
  const [reason, setReason] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!state.user?.active || !state.user?.verified || state.user?.role !== "ADMIN") return <Notice error>沒有管理權限</Notice>;
  const attempt = async (fn) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const changes = { ...(gender !== target?.gender ? { gender } : {}), ...(birthday !== target?.birthday ? { birthday } : {}) };
  return <>
    <PageTitle title="會員資料更正" subtitle="查詢指定會員，確認後更正性別或生日。" />
    {error && <Notice error>{error}</Notice>}
    <form onSubmit={(e) => { e.preventDefault(); setTarget(null); attempt(async () => {
      const found = await api.lookupMember(reference.trim()); setTarget(found); setGender(found.gender); setBirthday(found.birthday); setReason("");
    }); }}>
      <Field label="完整 Email 或會員 ID" name="memberReference" value={reference} disabled={busy} onChange={(e) => { setReference(e.target.value); setTarget(null); }} />
      <Button disabled={busy || !reference.trim()}>查詢會員</Button>
    </form>
    {target && <form onSubmit={(e) => { e.preventDefault(); setConfirm(true); }}>
      <h2>{target.nickname}</h2><p>會員 ID：{target.id}</p>
      <Field label="性別" name="correctionGender"><select id="correctionGender" value={gender} onChange={(e) => setGender(e.target.value)}><option value="MALE">男</option><option value="FEMALE">女</option><option value="OTHER">其它</option></select></Field>
      <Field label="生日" name="correctionBirthday" type="date" value={birthday} onChange={(e) => setBirthday(e.target.value)} required />
      <Field label="更正原因（1～500 字）" name="correctionReason"><textarea id="correctionReason" value={reason} onChange={(e) => setReason(e.target.value)} required /></Field>
      <Button disabled={busy || !Object.keys(changes).length || !reason.trim() || [...reason.trim()].length > 500}>確認更正內容</Button>
    </form>}
    {confirm && <Dialog title="確認會員資料更正" onClose={() => !busy && setConfirm(false)}>
      {error && <Notice error>{error}</Notice>}
      <p>更正 {target.nickname}（{target.id}）</p>
      {changes.gender && <p>性別：{{MALE:"男",FEMALE:"女",OTHER:"其它"}[gender]}</p>}
      {changes.birthday && <p>生日：{birthday}</p>}
      <p>原因：{reason}</p>
      <Button disabled={busy} onClick={() => attempt(async () => {
        const saved = await api.correctMember(target.id, { ...changes, reason, confirmed: true });
        setTarget(saved); setGender(saved.gender); setBirthday(saved.birthday); setReason(""); setConfirm(false); toast("會員資料已更正");
      })}>確認並儲存</Button>
    </Dialog>}
  </>;
}
