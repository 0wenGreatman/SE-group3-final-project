import { useEffect, useState } from "react";
import { Back, Button, Dialog, Empty, Field, Notice, PageTitle, go, useApp } from "../ui.jsx";
import { formatTime } from "../domain.js";
import { PollGrid } from "../PollGrid.jsx";
import { continuousSelection, halfHourTimes } from "../poll-grid.js";
import { useRequestScope } from "../useRequestScope.js";

const modes = { PUBLIC: "公開", PRIVATE_ROOM: "私人房間", INVITATION_ONLY: "指定名單" };

export function Polls() {
  const { api, state, now } = useApp();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const scope = useRequestScope();
  const load = async () => {
    const sequence = ++scope.current.sequence;
    try {
      const next = await api.polls();
      if (scope.current.active && sequence === scope.current.sequence) setData(next);
    } catch (error) {
      if (scope.current.active && sequence === scope.current.sequence) throw error;
    }
  };
  useEffect(() => { load().catch(e => { if (scope.current.active) setError(e.message); }); }, [api, state.user?.id]);
  const respond = async (id, action) => { setBusy(true); setError(""); try { await api.respondPollInvitation(id, action); if (scope.current.active) await load(); } catch (e) { if (scope.current.active) setError(e.message); } finally { if (scope.current.active) setBusy(false); } };
  return <><PageTitle title="一起找個好時間" subtitle="選出能相聚的時段，再決定下一場活動。" action={<a className="button primary" href="#/polls/create">建立時間調查</a>} />
    {error && <Notice error>{error}</Notice>}
    {data?.invitations.length > 0 && <section className="form-section"><h2>我的調查邀請</h2>{data.invitations.map(i => <div className="poll-card" key={i.id}><strong>{i.title}</strong><p>{{ ISSUED: "等待回覆", ACCEPTED: "已接受", DECLINED: "已拒絕" }[i.status]}</p>{i.status === "ISSUED" && now < i.deadline && <div className="actions"><Button disabled={busy} onClick={() => respond(i.id, "accept")}>接受邀請</Button><Button secondary disabled={busy} onClick={() => respond(i.id, "decline")}>拒絕邀請</Button></div>}{i.status !== "DECLINED" && <a href={`#/polls/${i.pollId}`}>查看調查</a>}</div>)}</section>}
    <div className="poll-list">{data?.polls.map(p => <article className="poll-card" key={p.id}><span>{modes[p.accessMode]} · {now >= p.deadline ? "已截止" : "回覆中"}{p.canManage ? " · 可查看統計" : ""}</span><h2><a href={`#/polls/${p.id}`}>{p.title}</a></h2><p>截止：{formatTime(p.deadline)}</p><a href={`#/profiles/${p.creator.id}`}>{p.creator.nickname} 發起</a></article>)}</div>
    {data && !data.polls.length && <Empty title="目前沒有可查看的調查">可以建立一份調查，或輸入夥伴分享的房間碼。</Empty>}
  </>;
}

export function CreatePoll() {
  const { api, toast } = useApp();
  const [values, setValues] = useState({ title: "", description: "", accessMode: "PUBLIC", deadline: "", roomCode: "", dates: [{ date: "", start: "18:00", end: "21:00" }] });
  const [invitees, setInvitees] = useState([]);
  const [reference, setReference] = useState("");
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const scope = useRequestScope();
  const update = (key, value) => setValues(v => ({ ...v, [key]: value }));
  const bind = key => ({ name: key, value: values[key], errors, onChange: e => update(key, e.target.value) });
  const candidate = (index, key, value) => update("dates", values.dates.map((d, n) => n === index ? { ...d, [key]: value } : d));
  const lookup = async () => { setBusy(true); setError(""); try { const result = await api.previewPollInvitee(reference); if (scope.current.active) setPreview(result); } catch (e) { if (scope.current.active) setError(e.message); } finally { if (scope.current.active) setBusy(false); } };
  const submit = async e => { e.preventDefault(); setBusy(true); setError(""); setErrors({}); try { const result = await api.createPoll({ ...values, roomCode: values.accessMode === "PRIVATE_ROOM" ? values.roomCode : "", invitees: values.accessMode === "INVITATION_ONLY" ? invitees.map(i => i.id) : [] }); if (!scope.current.active) return; toast("調查已開放"); go(`/polls/${result.id}`); } catch (e) { if (scope.current.active) { setError(e.message); setErrors(e.fields || {}); } } finally { if (scope.current.active) setBusy(false); } };
  return <><Back href="#/polls">返回時間調查</Back><PageTitle title="建立時間調查" subtitle="所有日期與時間皆以台灣時間顯示。開放後只能修改主題與描述。" />
    <form className="editor-form" onSubmit={submit} noValidate>{error && <Notice error>{error}</Notice>}<fieldset disabled={busy}>
      <section className="form-section"><Field label="主題名稱 *" hint="1～100 字" {...bind("title")} /><Field label="描述" name="description" errors={errors} hint="最多 2,000 字，可留白"><textarea id="description" value={values.description} onChange={bind("description").onChange} /></Field></section>
      <section className="form-section"><h2>候選日期與時段</h2><p>1～5 個不同日期，每日一段範圍，每格半小時。</p>{values.dates.map((d, index) => <div className="poll-dates" key={index}>
        <Field label={`候選日期 ${index + 1}`} name={`date-${index}`} type="date" value={d.date} onChange={e => candidate(index, "date", e.target.value)} />
        <Field label="開始" name={`start-${index}`}><select id={`start-${index}`} value={d.start} onChange={e => candidate(index, "start", e.target.value)}>{halfHourTimes.slice(0, -1).map(t => <option key={t}>{t}</option>)}</select></Field>
        <Field label="結束" name={`end-${index}`}><select id={`end-${index}`} value={d.end} onChange={e => candidate(index, "end", e.target.value)}>{halfHourTimes.slice(1).map(t => <option key={t}>{t}</option>)}</select></Field>
        {values.dates.length > 1 && <Button secondary type="button" onClick={() => update("dates", values.dates.filter((_, n) => n !== index))}>移除日期 {index + 1}</Button>}
      </div>)}{values.dates.length < 5 && <Button secondary type="button" onClick={() => update("dates", [...values.dates, { date: "", start: "18:00", end: "21:00" }])}>新增候選日期</Button>}
      <Field label="調查截止 *" type="datetime-local" {...bind("deadline")} /></section>
      <section className="form-section"><Field label="存取模式 *" name="accessMode"><select id="accessMode" value={values.accessMode} onChange={bind("accessMode").onChange}>{Object.entries(modes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></Field>
        {values.accessMode === "PRIVATE_ROOM" && <Field label="六位房間碼 *" inputMode="numeric" hint="與所有活動、調查共用，已使用的碼不能重用" {...bind("roomCode")} />}
        {values.accessMode === "INVITATION_ONLY" && <><Field label="受邀會員 Email 或公開會員 ID" name="reference" value={reference} onChange={e => { setReference(e.target.value); setPreview(null); }} /><Button secondary type="button" onClick={lookup} disabled={!reference.trim()}>查詢會員</Button>{preview && <p>確認邀請 {preview.nickname}？ <Button type="button" onClick={() => { setInvitees(list => list.some(i => i.id === preview.id) ? list : [...list, preview]); setPreview(null); setReference(""); }}>加入名單</Button></p>}<ul>{invitees.map(i => <li key={i.id}>{i.nickname} <button type="button" onClick={() => setInvitees(list => list.filter(x => x.id !== i.id))}>移除</button></li>)}</ul><Notice>至少一位有效會員才能開放；開放後不能新增或撤銷名單。</Notice></>}
      </section><Button type="submit" disabled={busy}>提交並開放調查</Button>
    </fieldset></form></>;
}

export function PollDetail({ id }) {
  const { api, state, now, refresh, toast } = useApp();
  const [poll, setPoll] = useState(null);
  const [selected, setSelected] = useState([]);
  const [conversion, setConversion] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmEmpty, setConfirmEmpty] = useState(false);
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState({ title: "", description: "" });
  const scope = useRequestScope();
  const load = async ({ resetSelection = false } = {}) => {
    const sequence = ++scope.current.sequence;
    try {
      const next = await api.poll(id);
      if (!scope.current.active || sequence !== scope.current.sequence) return;
      setPoll(next);
      if (resetSelection) setSelected(next.ownReply?.slotIds || []);
      setText({ title: next.title, description: next.description });
    } catch (error) {
      if (scope.current.active && sequence === scope.current.sequence) throw error;
    }
  };
  useEffect(() => { load({ resetSelection: true }).catch(e => { if (scope.current.active) setError(e.message); }); }, [api, id, state.user?.id]);
  const attempt = async action => { setBusy(true); setError(""); try { await action(); } catch (e) { if (scope.current.active) setError(e.message); } finally { if (scope.current.active) setBusy(false); } };
  const save = () => attempt(async () => { await api.replyPoll(id, selected); if (!scope.current.active) return; await load({ resetSelection: true }); if (scope.current.active) { setConfirmEmpty(false); toast("回覆已儲存"); } });
  if (!poll) return <>{error ? <Notice error>{error}</Notice> : <p>正在載入調查…</p>}</>;
  const closed = now >= poll.deadline;
  return <><Back href="#/polls">返回時間調查</Back><PageTitle title={poll.title} subtitle={`${modes[poll.accessMode]} · 截止 ${formatTime(poll.deadline)} · ${closed ? "已截止" : "回覆中"}`} />{error && <Notice error>{error}</Notice>}
    <p className="preserve-lines">{poll.description}</p><p><a href={`#/profiles/${poll.creator.id}`}>{poll.creator.nickname}</a> 發起</p>
    {poll.canEdit && <><Button secondary onClick={() => setEditing(true)}>修改主題與描述</Button>{poll.roomCode && <p>房間碼：<strong>{poll.roomCode}</strong></p>}{poll.invitees?.length > 0 && <p>指定名單：{poll.invitees.map(i => i.nickname).join("、")}（開放後鎖定）</p>}</>}
    {poll.invitation?.status === "ISSUED" && !closed && <Notice>這份邀請只屬於你的帳號。<div className="actions"><Button disabled={busy} onClick={() => attempt(async () => { await api.respondPollInvitation(poll.invitation.id, "accept"); if (scope.current.active) await load(); })}>接受邀請</Button><Button secondary disabled={busy} onClick={() => attempt(async () => { await api.respondPollInvitation(poll.invitation.id, "decline"); if (scope.current.active) go("/polls"); })}>拒絕邀請</Button></div></Notice>}
    <section className="form-section"><h2>我的可參與時段</h2><p>點選或以滑鼠拖曳選取；鍵盤可用 Tab 移動、空白鍵切換。選取後請儲存回覆。</p><p>{poll.ownReply ? `已回覆 · ${formatTime(poll.ownReply.updatedAt)}` : "尚未回覆"} · 目前選取 {selected.length} 格</p>
      <PollGrid slots={poll.slots} selected={selected} onChange={setSelected} disabled={busy || closed || !poll.canReply} />
      {!closed && poll.canReply && <Button disabled={busy} onClick={() => selected.length ? save() : setConfirmEmpty(true)}>儲存我的回覆</Button>}{closed && <Notice>調查已截止，回覆無法再修改。</Notice>}
    </section>
    {poll.canManage && <section className="form-section"><h2>時段統計</h2><Button secondary disabled={busy} onClick={() => attempt(() => load())}>重新整理統計</Button><p>已回覆 {poll.respondents.length} 人（包含全部無法參加的回覆）。僅提供各時段人數與獨立參與名單。</p><PollGrid slots={poll.slots} counts={poll.counts} disabled label="各時段可參與人數" /><h3>已回覆名單</h3><ul className="poll-respondents">{poll.respondents.map(r => <li key={r.id}>{r.nickname}</li>)}</ul></section>}
    {poll.canEdit && closed && <section className="form-section"><h2>由調查建立活動草稿</h2><p>選擇同一候選日期的一段連續時段。每次建立都是新草稿，調查回覆不會轉成報名。</p><PollGrid slots={poll.slots} selected={conversion} onChange={setConversion} disabled={busy} label="活動草稿時間" /><Button disabled={busy || !continuousSelection(poll.slots, conversion)} onClick={() => attempt(async () => { const result = await api.convertPoll(id, conversion); if (!scope.current.active) return; await refresh(); if (scope.current.active) go(`/edit/${result.id}`); })}>建立活動草稿</Button></section>}
    {confirmEmpty && <Dialog title="確認全部無法參加" onClose={() => !busy && setConfirmEmpty(false)}>{error && <Notice error>{error}</Notice>}<p>目前未選取任何時段，儲存後仍會記錄你已回覆。</p><div className="dialog-actions"><Button secondary disabled={busy} onClick={() => setConfirmEmpty(false)}>返回選取</Button><Button disabled={busy} onClick={save}>確認全部無法參加</Button></div></Dialog>}
    {editing && <Dialog title="修改主題與描述" onClose={() => !busy && setEditing(false)}>{error && <Notice error>{error}</Notice>}<form onSubmit={e => { e.preventDefault(); attempt(async () => { await api.editPoll(id, text); if (!scope.current.active) return; await load(); if (scope.current.active) { setEditing(false); toast("調查內容已更新"); } }); }}><Field label="主題名稱 *" name="editTitle" value={text.title} onChange={e => setText(t => ({ ...t, title: e.target.value }))} /><Field label="描述" name="editDescription"><textarea id="editDescription" value={text.description} onChange={e => setText(t => ({ ...t, description: e.target.value }))} /></Field><Button type="submit" disabled={busy}>儲存內容</Button></form></Dialog>}
  </>;
}
