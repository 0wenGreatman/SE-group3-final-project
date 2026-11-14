import { useEffect, useState } from "react";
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

// Deduplicate only pending consumes. Revisiting a used link must hit the server
// again so it signs out this browser and reports the token as already used.
const verifications = new Map();
function verifyOnce(api, token) {
  if (!verifications.has(token)) {
    const operation = api.verify(token);
    verifications.set(token, operation);
    operation.then(() => verifications.delete(token), () => verifications.delete(token));
  }
  return verifications.get(token);
}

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
  const [refreshError, setRefreshError] = useState("");
  useEffect(() => {
    if (!verify || !token) return;
    let active = true;
    setBusy(true); setError(""); setDone(false); setRefreshError("");
    const refreshSession = async () => {
      try { await refresh({ quiet: true }); }
      catch { if (active) setRefreshError("登入狀態暫時無法更新，請重新整理頁面後登入。"); }
    };
    verifyOnce(api, token).then(async () => {
      if (active) { setDone(true); setBusy(false); }
      await refreshSession();
    }, async failure => {
      if (active) { setError(failure.message); setBusy(false); }
      await refreshSession();
    });
    return () => { active = false; };
    // Session refresh must not restart token consumption or erase completion.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api, verify, token]);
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
            : token ? error ? "信箱驗證未完成" : "正在驗證電子信箱" : "請查收驗證信"
          : "好久不見，一起出發。";
  const submit = async (e) => {
    e.preventDefault();
    if (busy || (verify && token)) return;
    setBusy(true);
    setError("");
    setErrors({});
    try {
      if (registration) {
        await api.register(values);
        await refresh();
        go("/verify");
      } else if (forgot) {
        await api.requestMail(values.email, "RESET");
        await refresh();
        setSent(true);
      } else if (reset) {
        await api.resetPassword(token, values.password, values.confirmPassword);
        await refresh();
        setDone(true);
      } else if (verify) {
        await api.requestMail(state.user?.email || values.email, "VERIFY");
        await refresh();
        setSent(true);
      } else {
        await api.login(values.email, values.password);
        await refresh();
        toast("登入成功");
        const next = new URLSearchParams(route.split("?")[1]).get("next");
        go(
          next &&
            (["/board", "/profile", "/polls", "/hosting", "/registrations", "/notifications", "/room", "/create"].includes(next) ||
              /^\/(events|invitations|checkin|polls|hosting|edit)\/[a-zA-Z0-9-]+$/.test(next))
            ? next
            : "/",
        );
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
                      ? "信箱已完成驗證，請重新登入。"
                      : token ? error ? "驗證連結無法完成，請重新申請驗證信。" : "已開啟驗證連結，正在登出目前帳號並驗證信箱。" : "點擊驗證信中的連結，完成最後一步。連結在 30 分鐘後到期。"
                    : "登入 JoinPal，把想參加的事變成真的。"}
          </p>
          {error && <Notice error>{error}</Notice>}
          {refreshError && <Notice>{refreshError}</Notice>}
          {registration && (
            <p className="registration-policy">
              建立帳號前，請閱讀我們的<a href="/privacy/" target="_blank" rel="noreferrer">隱私權政策</a>與<a href="/terms/" target="_blank" rel="noreferrer">服務條款</a>（另開分頁）。
            </p>
          )}
          {error && (verify || reset) && (
            <a className="text-button" href={verify ? "#/verify" : "#/forgot"}>
              重新申請{verify ? "驗證信" : "重設連結"}
            </a>
          )}
          {done ? (
            <div className="auth-success">
              <CheckCircle2 size={42} />
              <p>
                {reset
                  ? "密碼已更新，先前的登入已失效。"
                  : "Email 已成功驗證。"}
              </p>
              <Button onClick={() => go("/login")}>
                前往登入
                <ArrowRight size={16} />
              </Button>
            </div>
          ) : verify && token ? (
            <div aria-live="polite">{busy && <p role="status"><LoaderCircle className="spin" size={18} /> 正在驗證信箱…</p>}{!busy && error && <a className="button secondary" href="#/login">返回登入</a>}</div>
          ) : sent ? (
            <div>
              <Notice>
                若此 Email 符合寄送條件，將收到信件。請稍候並檢查收件匣。
              </Notice>
              {state.devTools && (
                <a
                  href={state.mailpitUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="button secondary wide"
                >
                  <Mail size={17} />
                  開啟本機收件匣
                </a>
              )}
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
          {(verify || forgot) && !done && state.devTools && (
            <div className="auth-demo-note">
              <FlaskConical size={16} />
              <p>
                後端會把信件寄到
                <a href={state.mailpitUrl} target="_blank" rel="noreferrer">
                  本機 Mailpit 收件匣
                </a>
                ，不會寄到外部信箱。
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
          {!registration && !verify && !forgot && !reset && state.devTools && (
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
  const { state, api, run } = useApp();
  const [busy, setBusy] = useState(false);
  const login = async (email) => {
    setBusy(true);
    const result = await run(
      () => api.login(email, DEMO_PASSWORD),
      "已登入測試帳號",
    );
    setBusy(false);
    if (result) go("/");
  };
  return (
    <>
      <PageTitle
        title="開發測試工具"
        subtitle="切換角色，測試公開招募與報名流程。"
      />
      <Notice>
        已連接 Python API 與
        MySQL。資料會保留在伺服器，重新整理或換瀏覽器不會清空。驗證與重設信由後端寄到本機
        Mailpit，不會寄至外部信箱。
      </Notice>
      <section className="demo-section">
        <h2>01　選一個角色，開始試走</h2>
        <p className="muted">
          測試帳號皆已驗證。初始密碼：<code>{DEMO_PASSWORD}</code>
          ；若已改密碼，請至登入頁輸入新密碼。
        </p>
        <div className="demo-accounts">
          {state.demoAccounts.map((u) => (
            <button
              key={u.id}
              disabled={busy}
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
                    : "其他測試會員"}
              </span>
              <small>{u.email}</small>
              {state.user?.id === u.id && <Check size={16} />}
            </button>
          ))}
        </div>
        <div className="demo-walkthrough">
          <h3>流程 A 試走</h3>
          <ol>
            <li>註冊新帳號 → 開啟本機收件匣 → 點擊驗證信連結。</li>
            <li>登入魯夫 → 發起並發布公開活動。</li>
            <li>登入索隆 → 搜尋分類 → 報名 Auto 活動，查看已核准。</li>
            <li>報名 Manual 活動 → 切回魯夫審核 → 索隆查看報名與通知。</li>
            <li>報名已額滿的海岸健走，確認候補狀態與順位。</li>
          </ol>
        </div>
      </section>
      <section className="demo-section">
        <h2>02　本機測試收件匣</h2>
        <p>
          註冊或申請重設後，信件通常會在數秒內送達。驗證／重設連結一次有效，30
          分鐘後過期。
        </p>
        <a
          className="button secondary"
          href={state.mailpitUrl}
          target="_blank"
          rel="noreferrer"
        >
          開啟 Mailpit 收件匣 <ArrowUpRight size={16} />
        </a>
      </section>
    </>
  );
}
