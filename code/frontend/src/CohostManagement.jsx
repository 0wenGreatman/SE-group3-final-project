import { useEffect, useRef, useState } from "react";
import { Button, Dialog, Field, Notice, useApp } from "./ui.jsx";
import { useRequestScope } from "./useRequestScope.js";

export function CohostManagement({ event }) {
  const { state, api, refresh, toast } = useApp();
  const [members, setMembers] = useState(null);
  const [reference, setReference] = useState("");
  const [selected, setSelected] = useState(null);
  const [confirm, setConfirm] = useState(null);
  const [error, setError] = useState("");
  const [loadingError, setLoadingError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const scope = useRequestScope();
  const allowed = state.user?.active && state.user?.verified && event.ownerId === state.user.id
    && !["CANCELLED", "TAKEN_DOWN"].includes(event.status);
  const membership = event.cohostIds.join("|");
  const load = async () => {
    const data = await api.cohosts(event.id);
    if (!Array.isArray(data.members)) throw new Error("無法載入共同主辦人名單，請重試。");
    if (scope.current.active) { setMembers(data.members); setLoadingError(""); }
  };
  useEffect(() => {
    if (!allowed) return;
    let active = true;
    api.cohosts(event.id).then(data => {
      if (!Array.isArray(data.members)) throw new Error("無法載入共同主辦人名單，請重試。");
      if (active) { setMembers(data.members); setLoadingError(""); }
    }).catch(e => { if (active) setLoadingError(e.message); });
    return () => { active = false; };
  }, [api, event.id, membership, allowed]);
  const attempt = async (fn) => {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError("");
    try { await fn(); } catch (e) { if (scope.current.active) setError(e.message); }
    finally { pending.current = false; if (scope.current.active) setBusy(false); }
  };
  const commit = () => attempt(async () => {
    const action = confirm;
    if (action.kind === "add") await api.appointCohost(event.id, action.member.id);
    else await api.removeCohost(event.id, action.member.id);
    if (!scope.current.active) return;
    setMembers(previous => action.kind === "add" ? [...(previous || []), action.member]
      : previous.filter(m => m.id !== action.member.id));
    setConfirm(null); setSelected(null); setReference(""); toast("共同主辦人已更新");
    try { await load(); await refresh({ quiet: true }); }
    catch { if (scope.current.active) setLoadingError("操作已完成，但名單更新失敗，請重新載入後再操作。"); }
  });
  if (!allowed) return null;
  return <section className="form-section" aria-labelledby={`cohosts-${event.id}`}>
    <h2 id={`cohosts-${event.id}`}>共同主辦人</h2>
    <p>目前 {members?.length ?? "—"}／4 位共同主辦。只有現任 Owner 可以任命或移除。</p>
    {loadingError && <Notice error>{loadingError}</Notice>}
    {loadingError && <Button secondary disabled={busy} onClick={() => attempt(async () => {
      await load(); await refresh({ quiet: true });
    })}>重新載入共辦名單</Button>}
    {members === null && !loadingError && <p role="status">正在載入共同主辦人…</p>}
    {members?.length === 0 && <p>尚未指定共同主辦人。</p>}
    {members?.map(member => <div key={member.id} className="cohost-row">
      <span className="preserve-lines">{member.nickname}</span>
      <Button secondary disabled={busy || !!loadingError} onClick={() => { setError(""); setConfirm({ kind: "remove", member }); }}
        aria-label={`移除共同主辦人 ${member.nickname}`}>移除</Button>
    </div>)}
    <form onSubmit={e => { e.preventDefault(); if (!reference.trim() || busy || loadingError) return; attempt(async () => {
      setSelected(null);
      const member = await api.previewCohost(event.id, reference.trim());
      if (scope.current.active) setSelected(member);
    }); }}>
      <Field label="共同主辦完整 Email 或會員 ID" name="cohost-reference" value={reference}
        disabled={busy || !!loadingError || members === null || members.length >= 4}
        onChange={e => { setReference(e.target.value); setSelected(null); setError(""); }} />
      <Button type="submit" disabled={busy || !reference.trim() || !!loadingError || members === null || members.length >= 4}>查詢共同主辦人</Button>
      {error && !confirm && <Notice error>{error}</Notice>}
      {selected && <div>
        <p>已選取：{selected.nickname}（{selected.id}）</p>
        <Button type="button" disabled={busy || !!loadingError || members.length >= 4} onClick={() => {
          setError(""); setConfirm({ kind: "add", member: selected });
        }}>任命共同主辦人</Button>
      </div>}
    </form>
    {confirm && <Dialog title={confirm.kind === "add" ? "確認任命共同主辦人" : "確認移除共同主辦人"}
      onClose={() => { if (!busy) setConfirm(null); }}>
      <p>{event.title}</p><p>{confirm.member.nickname}（{confirm.member.id}）</p>
      <p>{confirm.kind === "add" ? "確認時會重新檢查會員資格、參與狀態及共辦上限。" : "移除後不會自動建立或恢復任何報名。"}</p>
      {error && <Notice error>{error}</Notice>}
      <Button disabled={busy} onClick={commit}>確認{confirm.kind === "add" ? "任命" : "移除"}</Button>
    </Dialog>}
  </section>;
}
