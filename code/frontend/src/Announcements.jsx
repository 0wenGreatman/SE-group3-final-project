import { useEffect, useRef, useState } from "react";
import { Button, Dialog, Field, Notice, useApp } from "./ui.jsx";
import { formatTime, length } from "./domain.js";
import { useRequestScope } from "./useRequestScope.js";

export function Announcements({ event }) {
  const { api, refresh, toast } = useApp();
  const [draft, setDraft] = useState(null);
  const [preview, setPreview] = useState(null);
  const [records, setRecords] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fields, setFields] = useState({});
  const pending = useRef(false);
  const scope = useRequestScope();
  const canSend = event.canAnnounce ?? (Boolean(event.publishedAt) && !["DRAFT", "CANCELLED", "TAKEN_DOWN"].includes(event.status));

  useEffect(() => {
    if (!canSend) { setDraft(null); setPreview(null); }
  }, [canSend]);

  useEffect(() => {
    const invalid = ["title", "body"].find(name => fields[name]);
    if (!busy && invalid) document.getElementById(invalid)?.focus();
  }, [busy, fields]);

  async function request(action) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setFields({});
    try {
      await action();
    } catch (failure) {
      if (scope.current.active) {
        const denied = [401, 403, 404].includes(failure.status);
        if (denied) {
          setDraft(null);
          setPreview(null);
          setRecords(null);
        }
        if (denied || failure.status === 409) {
          await refresh();
          if (!scope.current.active) return;
        }
        setError(failure.message);
        setFields(failure.fields || {});
      }
    } finally {
      pending.current = false;
      if (scope.current.active) setBusy(false);
    }
  }

  async function loadRecords() {
    const data = await api.announcements(event.id);
    if (scope.current.active) setRecords(data.records);
  }

  function close() {
    if (pending.current) return;
    setDraft(null);
    setPreview(null);
    setError("");
    setFields({});
  }

  function send() {
    request(async () => {
      const { title, body, confirmationId } = preview;
      const result = await api.sendAnnouncement(event.id, { title, body, confirmationId });
      if (!scope.current.active) return;
      setDraft(null);
      setPreview(null);
      toast(`公告已送達 ${result.recipientCount} 人`);
      await loadRecords();
    });
  }

  return <section className="form-section" aria-labelledby="announcement-heading">
    <h2 id="announcement-heading">活動公告</h2>
    <div className="actions">
      {canSend && <Button secondary disabled={busy} onClick={() => {
        setError(""); setFields({}); setDraft({ title: "", body: "" });
      }}>撰寫公告</Button>}
      <Button ghost disabled={busy} onClick={() => request(loadRecords)}>
        {records === null ? "查看發送紀錄" : "更新發送紀錄"}
      </Button>
    </div>
    {error && (!canSend || !draft) && <Notice error>{error}</Notice>}
    {records?.length === 0 && <p>尚未發送公告。</p>}
    {records?.map(record => <details key={record.id} className="announcement-record">
      <summary><strong>{record.title}</strong> · 已送達 {record.delivered} 人，已讀 {record.read} 人</summary>
      <small>{record.sender} · {formatTime(record.publishedAt, { year: "numeric" })}</small>
      <p className="announcement-text">{record.body}</p>
    </details>)}
    {canSend && draft && <Dialog title={preview ? "預覽活動公告" : "撰寫活動公告"} onClose={close}>
      {preview ? <>
        <h3 className="announcement-text">{preview.title}</h3>
        <p className="announcement-text">{preview.body}</p>
        <p>目前符合資格 {preview.recipientCount} 人。確認時依當下的待審核、候補及已核准報名名單發送站內通知。</p>
        {error && <Notice error>{error}</Notice>}
        <div className="dialog-actions">
          <Button secondary disabled={busy} onClick={() => { setPreview(null); setError(""); }}>返回修改</Button>
          <Button disabled={busy} onClick={send}>確認發送</Button>
        </div>
      </> : <form onSubmit={e => {
        e.preventDefault();
        request(async () => {
          const data = await api.previewAnnouncement(event.id, draft);
          if (scope.current.active) setPreview(data);
        });
      }}>
        {error && <Notice error>{error}</Notice>}
        <Field name="title" label="公告標題" value={draft.title} errors={fields}
          hint={`${length(draft.title.trim())}／100 字`} required disabled={busy}
          onChange={e => setDraft({ ...draft, title: e.target.value })} />
        <Field name="body" label="公告內容" errors={fields} hint={`${length(draft.body.trim())}／2,000 字`}>
          <textarea id="body" rows={5} required disabled={busy} value={draft.body}
            onChange={e => setDraft({ ...draft, body: e.target.value })} />
        </Field>
        <p>收件對象為本場待審核、候補及已核准的報名者。</p>
        <div className="dialog-actions">
          <Button secondary type="button" disabled={busy} onClick={close}>取消</Button>
          <Button type="submit" disabled={busy}>預覽公告</Button>
        </div>
      </form>}
    </Dialog>}
  </section>;
}
