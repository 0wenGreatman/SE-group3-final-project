import { useEffect, useState } from "react";
import { OWNERSHIP_NOMINATION_STATUS, formatTime } from "./domain.js";
import { Button, Notice, Status, useApp } from "./ui.jsx";
import { useRequestScope } from "./useRequestScope.js";

export function OwnershipNominations({ noticeIds }) {
  const { api, refresh, state, toast } = useApp();
  const userId = state.user.id;
  const scope = useRequestScope();
  const [nominations, setNominations] = useState([]);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [replyError, setReplyError] = useState("");

  const load = async () => {
    const sequence = ++scope.current.sequence;
    const isCurrent = () => scope.current.active && scope.current.sequence === sequence;
    try {
      const result = await api.ownershipNominations();
      if (!isCurrent()) return;
      if (result.userId !== userId) {
        setNominations([]);
        await refresh({ quiet: true });
        return;
      }
      setNominations(result.nominations);
      setLoadError("");
    } catch (e) {
      if (isCurrent()) setLoadError(e.message);
    }
  };
  useEffect(() => { load(); }, [api, noticeIds, userId]);
  const hasOpenNomination = nominations.some(({ status }) => status === "PENDING" || status === "ACCEPTED");
  useEffect(() => {
    if (!hasOpenNomination) return;
    const interval = window.setInterval(load, 15_000);
    return () => window.clearInterval(interval);
  }, [api, userId, hasOpenNomination]);

  const respond = async (id, accept) => {
    setBusy(true);
    setReplyError("");
    try {
      await api.respondOwnershipNomination(id, accept);
      if (!scope.current.active) return;
      // Keep the completed reply visible if the following refresh fails.
      setNominations((items) => items.map((item) => item.id === id
        ? { ...item, status: accept ? "ACCEPTED" : "DECLINED" }
        : item));
      toast(accept ? "已接受接任提名" : "已拒絕接任提名");
    } catch (e) {
      if (scope.current.active) setReplyError(e.message);
    } finally {
      if (scope.current.active) {
        await load();
        if (scope.current.active) setBusy(false);
      }
    }
  };

  if (!nominations.length && !loadError) return null;
  return <section className="ownership-inbox" aria-labelledby="ownership-inbox-title">
    <h2 id="ownership-inbox-title">主辦接任提名</h2>
    {loadError && <Notice error>
      {loadError}
      <Button secondary disabled={busy} onClick={load}>重新載入接任提名</Button>
    </Notice>}
    {replyError && <Notice error>{replyError}</Notice>}
    {!!nominations.length && <ul className="governance-nominations">
      {nominations.map(({ id, title, status, createdAt }) => <li key={id}>
        <div>
          <strong>{title}</strong>
          <small className="muted block">{formatTime(createdAt, { year: "numeric" })}</small>
        </div>
        <Status value={status}>{OWNERSHIP_NOMINATION_STATUS[status]}</Status>
        {status === "PENDING" && <div className="actions">
          <Button secondary disabled={busy} onClick={() => respond(id, false)}>拒絕提名</Button>
          <Button disabled={busy} onClick={() => respond(id, true)}>接受提名</Button>
        </div>}
      </li>)}
    </ul>}
  </section>;
}
