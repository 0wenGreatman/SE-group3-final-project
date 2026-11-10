import { useEffect, useState } from "react";
import { REGIONS } from "../domain.js";
import { Avatar, Back, Button, Field, Notice, PageTitle, useApp } from "../ui.jsx";
import { useRequestScope } from "../useRequestScope.js";

export function PublicProfile({ id }) {
  const { api } = useApp();
  const [profile, setProfile] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { let active = true; setProfile(null); setError(""); api.profile(id).then(p => active && setProfile(p)).catch(e => active && setError(e.message)); return () => { active = false; }; }, [api, id]);
  return <><Back /><PageTitle title="公開 Profile" />{error && <Notice error>{error}</Notice>}{profile && <section className="form-section"><Avatar user={profile} /><h2>{profile.nickname}</h2><p>{profile.city || "未設定所在地"}</p><p className="preserve-lines">{profile.bio || "還沒有自我介紹。"}</p></section>}</>;
}

export function Profile() {
  const { state, api, refresh, toast } = useApp();
  const user = state.user;
  const [values, setValues] = useState({ nickname: user.nickname, bio: user.bio || "", city: user.city || "", name: user.name, email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const scope = useRequestScope();
  const bind = key => ({ name: key, value: values[key], errors, onChange: e => setValues(v => ({ ...v, [key]: e.target.value })) });
  const save = async (e, kind) => {
    e.preventDefault(); setBusy(true); setError(""); setErrors({});
    try {
      if (kind === "profile") await api.updateProfile({ nickname: values.nickname, bio: values.bio, city: values.city });
      if (kind === "name") await api.updateName(values.name);
      if (kind === "email") { await api.changeEmail(values.email, values.password); if (scope.current.active) setSent(true); }
      if (!scope.current.active) return;
      await refresh(); if (scope.current.active) toast(kind === "email" ? "新信箱驗證信已寄出" : "資料已儲存");
    } catch (failure) { if (scope.current.active) { setError(failure.message); setErrors(failure.fields || {}); } }
    finally { if (scope.current.active) { setValues(v => ({ ...v, password: "" })); setBusy(false); } }
  };
  return <><PageTitle title="我的 Profile 與帳號" subtitle="介紹自己，也照顧好你的帳號。" />{error && <Notice error>{error}</Notice>}
    <div className="editor-form"><form className="form-section" onSubmit={e => save(e, "profile")} noValidate>
      <h2>公開 Profile</h2><p>其他人只會在公開 Profile 看到暱稱、自我介紹與所在地。</p>
      <Field label="公開暱稱 *" hint="1～30 字" {...bind("nickname")} />
      <Field label="自我介紹" hint="最多 100 字，可清空" {...bind("bio")}><textarea id="bio" value={values.bio} onChange={bind("bio").onChange} /></Field>
      <Field label="所在地" name="city" errors={errors}><select id="city" value={values.city} onChange={bind("city").onChange}><option value="">不公開所在地</option>{REGIONS.map(r => <option key={r}>{r}</option>)}</select></Field>
      <Button type="submit" disabled={busy}>儲存公開 Profile</Button> <a href={`#/profiles/${user.id}`}>查看公開頁面</a>
    </form><form className="form-section" onSubmit={e => save(e, "name")} noValidate>
      <h2>私人帳號資料</h2><Field label="真實姓名 *" hint="1～50 字，不顯示於公開 Profile" {...bind("name")} />
      <p>性別：{{ MALE: "男", FEMALE: "女", OTHER: "其它" }[user.gender]}　生日：{user.birthday}</p>
      <Notice>性別與生日為唯讀資料。如需更正，請聯絡 Admin。</Notice><Button type="submit" disabled={busy}>儲存真實姓名</Button>
    </form><form className="form-section" onSubmit={e => save(e, "email")} noValidate>
      <h2>更換登入 Email</h2><p>目前 Email：{user.email}</p><p>新信箱驗證完成前，請繼續使用目前信箱登入。重新申請會使先前連結失效。</p>
      {sent && <Notice>請在 30 分鐘內開啟新信箱的驗證連結。完成後會通知舊信箱。</Notice>}
      <Field label="新的 Email *" type="email" autoComplete="email" {...bind("email")} />
      <Field label="目前密碼 *" type="password" autoComplete="current-password" {...bind("password")} />
      <Button type="submit" disabled={busy}>寄送新信箱驗證信</Button>
    </form></div></>;
}
