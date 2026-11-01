import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  FlaskConical,
  LoaderCircle,
  Mail,
  ShieldCheck,
  Users,
} from "lucide-react";
import { DEMO_PASSWORD, formatTime } from "../domain.js";
import {
  Avatar,
  Back,
  Button,
  Dialog,
  Empty,
  Field,
  Notice,
  PageTitle,
  go,
  useApp,
} from "../ui.jsx";

export function AuthPage({ route }) {
  const { state, api, refresh, toast } = useApp();
  const pathname = route.split("?")[0];
  const registration = pathname === "/register";
  const forgot = pathname === "/forgot";
  const reset = pathname.startsWith("/reset/");
  const verify = pathname.startsWith("/verify");
  const token = pathname.split("/")[2];
  const [values, setValues] = useState({
    name: "",
    nickname: "",
    email: "",
    password: "",
    confirmPassword: "",
    birthday: "",
    gender: "",
  });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [done, setDone] = useState(false);
  const update = (k, v) => {
    setValues((s) => ({ ...s, [k]: v }));
    setErrors((s) => ({ ...s, [k]: "" }));
    setError("");
  };
  const bind = (key) => ({
    value: values[key],
    onChange: (e) => update(key, e.target.value),
    errors,
    name: key,
  });
  const title = registration
    ? "讓下一場相聚，有你。"
    : forgot
      ? "找回你的帳號"
      : reset
        ? "設定新的密碼"
        : verify
          ? done
            ? "信箱驗證完成"
            : "確認你的電子信箱"
          : "好久不見，一起出發。";
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    setErrors({});
    try {
      if (registration) {
        await api.register(values);
        refresh();
        go("/verify");
      } else if (forgot) {
        api.requestMail(values.email, "RESET");
        refresh();
        setSent(true);
      } else if (reset) {
        await api.resetPassword(token, values.password, values.confirmPassword);
        refresh();
        setDone(true);
      } else if (verify) {
        if (token) {
          api.verify(token);
          refresh();
          setDone(true);
        } else {
          api.requestMail(state.user?.email || values.email, "VERIFY");
          refresh();
          setSent(true);
        }
      } else {
        await api.login(values.email, values.password);
        refresh();
        toast("登入成功");
        const next = new URLSearchParams(route.split("?")[1]).get("next");
        go(next && /^\/events\/[a-zA-Z0-9-]+$/.test(next) ? next : "/");
      }
    } catch (err) {
      setError(err.message);
      setErrors(err.fields || {});
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <Back />
      <div className="auth-layout">
        <section className="auth-form">
          <div className="auth-symbol">
            {verify ? (
              <Mail size={30} />
            ) : reset || forgot ? (
              <ShieldCheck size={30} />
            ) : (
              <Users size={30} />
            )}
          </div>
          <h1>{title}</h1>
          <p className="auth-lead">
            {registration
              ? "建立帳號，找到一起做喜歡的事的人。"
              : forgot
                ? "我們會將重設連結寄到你已驗證的登入信箱。"
                : reset
                  ? "新密碼須與目前密碼不同，完成後請重新登入。"
                  : verify
                    ? done
                      ? "現在可以報名活動，也能發起自己的相聚。"
                      : "點擊驗證信中的連結，完成最後一步。連結在 30 分鐘後到期。"
                    : "登入 JoinPal，把想參加的事變成真的。"}
          </p>
          {error && <Notice error>{error}</Notice>}
          {error && (verify || reset) && <a className="text-button" href={verify ? '#/verify' : '#/forgot'}>重新申請{verify ? '驗證信' : '重設連結'}</a>}
          {done ? (
            <div className="auth-success">
              <CheckCircle2 size={42} />
              <p>
                {reset
                  ? "密碼已更新，先前的登入已失效。"
                  : "Email 已成功驗證。"}
              </p>
              <Button onClick={() => go(reset || !state.user ? "/login" : "/")}>
                {reset || !state.user ? "前往登入" : "開始探索"}
                <ArrowRight size={16} />
              </Button>
            </div>
          ) : sent ? (
            <div>
              <Notice>
                若此 Email 符合寄送條件，將收到信件。請稍候並檢查收件匣。
              </Notice>
              <a href="#/demo" className="button secondary wide">
                <Mail size={17} />
                開啟示範收件匣
              </a>
              <button className="text-button" onClick={() => setSent(false)}>
                返回
              </button>
            </div>
          ) : (
            <form onSubmit={submit} noValidate>
              {registration && (
                <div className="form-grid">
                  <Field
                    label="真實姓名 *"
                    {...bind("name")}
                    autoComplete="name"
                    hint="1～50 字，非公開資料"
                  />
                  <Field
                    label="公開暱稱 *"
                    {...bind("nickname")}
                    autoComplete="nickname"
                    hint="1～30 字，可與他人同名"
                  />
                </div>
              )}
              {!reset && !(verify && (token || state.user)) && (
                <Field
                  label="Email *"
                  type="email"
                  {...bind("email")}
                  autoComplete="email"
                  placeholder="輸入你的電子信箱"
                />
              )}
              {!verify && !forgot && (
                <Field
                  label={reset ? "新密碼 *" : "密碼 *"}
                  type="password"
                  {...bind("password")}
                  autoComplete={
                    registration || reset ? "new-password" : "current-password"
                  }
                  hint={
                    registration || reset
                      ? "15～64 字，不限制字元組合，保留空格"
                      : ""
                  }
                />
              )}
              {(registration || reset) && (
                <Field
                  label="確認密碼 *"
                  type="password"
                  {...bind("confirmPassword")}
                  autoComplete="new-password"
                />
              )}
              {registration && (
                <div className="form-grid">
                  <Field
                    label="生日 *"
                    type="date"
                    {...bind("birthday")}
                    autoComplete="bday"
                    hint="須年滿 18 歲；生日不公開"
                  />
                  <Field label="性別 *" name="gender" errors={errors}>
                    <select
                      id="gender"
                      value={values.gender}
                      onChange={(e) => update("gender", e.target.value)}
                    >
                      <option value="">請選擇</option>
                      <option value="MALE">男</option>
                      <option value="FEMALE">女</option>
                      <option value="OTHER">其它</option>
                    </select>
                  </Field>
                </div>
              )}
              {verify && state.user && !token && (
                <div className="verification-email">
                  <Mail size={18} />
                  {state.user.email}
                </div>
              )}
              {!registration && !forgot && !reset && !verify && (
                <div className="forgot-link">
                  <a href="#/forgot">忘記密碼？</a>
                </div>
              )}
              <Button className="wide" type="submit" disabled={busy}>
                {busy && <LoaderCircle className="spin" size={18} />}{" "}
                {registration
                  ? "註冊並寄送驗證信"
                  : forgot
                    ? "寄送重設連結"
                    : reset
                      ? "更新密碼"
                      : verify
                        ? token
                          ? "確認驗證 Email"
                          : "重新寄送驗證信"
                        : "登入"}
                <ArrowRight size={17} />
              </Button>
            </form>
          )}
          {verify && !done && (
            <div className="auth-demo-note">
              <FlaskConical size={16} />
              <p>
                目前為前端試用，信件會出現在<a href="#/demo">示範收件匣</a>
                ，不會寄到真實信箱。
              </p>
            </div>
          )}
          {!reset && !verify && (
            <div className="auth-switch">
              {registration ? (
                <>
                  已經有帳號？<a href="#/login">立即登入</a>
                </>
              ) : forgot ? (
                <a href="#/login">返回登入</a>
              ) : (
                <>
                  第一次來？<a href="#/register">建立帳號</a>
                </>
              )}
            </div>
          )}
          {!registration && !verify && !forgot && !reset && (
            <div className="demo-login">
              <span>只想先逛逛？</span>
              <a href="#/demo">
                使用示範帳號 <ArrowUpRight size={14} />
              </a>
            </div>
          )}
        </section>
        <aside className="auth-story">
          <img src="/images/forest.jpg" alt="走進自然的活動情境示意" />
          <div>
            <span>Go together.</span>
            <h2>
              風景很好，
              <br />
              一起更好。
            </h2>
            <p>
              從一次相遇，
              <br />
              開始一段不一樣的日常。
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
export function DemoTools() {
  const { state, api, run, refresh, toast } = useApp();
  const [reset, setReset] = useState(false);
  const [mailFilter, setMailFilter] = useState(state.user?.email || "");
  const login = async (email) => {
    const result = await run(async () => {
      await api.login(email, DEMO_PASSWORD);
      return true;
    }, "已登入示範帳號");
    if (result) go("/");
  };
  const mails = state.mails.filter(
    (m) => !mailFilter || m.email === mailFilter,
  );
  return (
    <>
      <PageTitle
        title="前端試用工具"
        subtitle="僅用於本機演練；與正式產品功能分開。"
      />
      <Notice>
        目前尚未串接 Python、MySQL
        或寄信服務。資料只存在此瀏覽器，可自行修改或清除；請勿輸入真實個資或慣用密碼。下方收件匣是可跨示範帳號查看的測試工具。
      </Notice>
      <section className="demo-section">
        <h2>01　選一個角色，開始試走</h2>
        <p className="muted">
          帳號皆已驗證。共用初始密碼：<code>{DEMO_PASSWORD}</code>
          ；若曾重設密碼，請使用新密碼登入。
        </p>
        <div className="demo-accounts">
          {state.users
            .filter((u) => u.demo)
            .map((u) => (
              <button
                key={u.id}
                onClick={() => login(u.email)}
                className={`demo-account ${state.user?.id === u.id ? "selected" : ""}`}
              >
                <Avatar user={u} />
                <strong>{u.nickname}</strong>
                <span>
                  {u.id === "luffy"
                    ? "主要主辦人"
                    : u.id === "zoro"
                      ? "參與者"
                      : "其他示範會員"}
                </span>
                <small>{u.email}</small>
                {state.user?.id === u.id && <Check size={16} />}
              </button>
            ))}
        </div>
        <div className="demo-walkthrough">
          <h3>流程 A 試走</h3>
          <ol>
            <li>註冊新帳號 → 下方開啟驗證信 → 驗證 Email。</li>
            <li>登入魯夫 → 主辦工作台 → 建立並發布公開活動。</li>
            <li>登入索隆 → 依分類搜尋 → 報名 Auto 活動，查看已核准。</li>
            <li>報名 Manual 活動 → 切回魯夫審核 → 索隆查看報名與通知。</li>
            <li>報名已額滿的「海岸健走」，確認候補狀態與順位。</li>
          </ol>
        </div>
      </section>
      <section className="demo-section">
        <div className="list-heading">
          <div>
            <h2>02　示範收件匣</h2>
            <p>
              信件沒有真正寄出。驗證／重設連結 30 分鐘內有效，且只能使用一次。
            </p>
          </div>
          <select
            aria-label="篩選示範收件人"
            value={mailFilter}
            onChange={(e) => setMailFilter(e.target.value)}
          >
            <option value="">所有示範帳號</option>
            {state.users.map((u) => (
              <option key={u.id} value={u.email}>
                {u.email}
              </option>
            ))}
          </select>
        </div>
        {mails.length ? (
          <div className="mail-list">
            {mails.map((m) => (
              <article key={m.id}>
                <Mail size={22} />
                <div>
                  <h3>
                    {m.purpose === "VERIFY"
                      ? "驗證你的 JoinPal 電子信箱"
                      : m.purpose === "RESET"
                        ? "重設你的 JoinPal 密碼"
                        : "你的密碼已重設"}
                  </h3>
                  <p>收件人：{m.email}</p>
                  <small>
                    {formatTime(m.createdAt)}
                    {m.expiresAt
                      ? ` · 有效至 ${formatTime(m.expiresAt)}`
                      : ""}{" "}
                    {m.usedAt ? "· 已使用" : m.revoked ? "· 已失效" : ""}
                  </small>
                </div>
                {m.token && (
                  <a
                    className="button secondary compact"
                    href={`#/${m.purpose === "VERIFY" ? "verify" : "reset"}/${m.token}`}
                  >
                    開啟連結
                    <ArrowUpRight size={15} />
                  </a>
                )}
              </article>
            ))}
          </div>
        ) : (
          <Empty icon={Mail} title="收件匣目前是空的">
            註冊、重寄驗證信或申請忘記密碼後，信件會出現在這裡。
          </Empty>
        )}
      </section>
      <section className="demo-section reset-section">
        <div>
          <h2>重新開始演練</h2>
          <p>
            刪除這個瀏覽器的示範帳號、活動、報名與信件，還原預設資料。其他專案資料不受影響。
          </p>
        </div>
        <Button secondary onClick={() => setReset(true)}>
          重置示範資料
        </Button>
      </section>
      {reset && (
        <Dialog title="確定重置示範資料？" onClose={() => setReset(false)}>
          <p>你在這個前端建立的活動、帳號及報名會被清除，無法復原。</p>
          <div className="dialog-actions">
            <Button secondary onClick={() => setReset(false)}>
              取消
            </Button>
            <Button
              danger
              onClick={() => {
                api.resetDemo();
                refresh();
                setReset(false);
                setMailFilter("");
                toast("已還原示範資料");
              }}
            >
              確認重置
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
