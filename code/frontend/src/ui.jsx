import {
  cloneElement,
  createContext,
  isValidElement,
  useContext,
  useEffect,
  useId,
  useRef,
} from "react";
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Check,
  CircleHelp,
  AlertCircle,
  X,
  ShieldCheck,
} from "lucide-react";
import { STATUS } from "./domain.js";
export const Context = createContext(null);
export const useApp = () => useContext(Context);
export const go = (path) => {
  window.location.hash = path;
};
export const images = {
  sea: "/images/coast.jpg",
  camp: "/images/camp.jpg",
  hike: "/images/forest.jpg",
  books: "/images/books.jpg",
  games: "/images/games.svg",
  talk: "/images/talk.svg",
  custom: "/images/custom.svg",
};
export function Brand() {
  return (
    <a href="#/" className="brand" aria-label="JoinPal 首頁">
      <svg
        width="35"
        height="38"
        viewBox="0 0 40 40"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M6 11v13a8 8 0 0 0 16 0V7M17 11v13a8 8 0 0 0 16 0V7"
          stroke="currentColor"
          strokeWidth="3.7"
          strokeLinecap="round"
        />
      </svg>
      <span>
        JoinPal<small>活動・與你一起</small>
      </span>
    </a>
  );
}
export function Avatar({ user, small }) {
  return (
    <span
      className={`avatar ${user?.tint || "sage"} ${small ? "small" : ""}`}
      aria-hidden="true"
    >
      {user?.nickname?.slice(0, 1) || "訪"}
    </span>
  );
}
export function Status({ value, children, className = "" }) {
  return (
    <span className={`status status-${value?.toLowerCase()} ${className}`.trim()}>
      {["APPROVED", "OPEN"].includes(value) && <span className="status-dot" />}
      {children || STATUS[value] || value}
    </span>
  );
}
export function Button({
  children,
  secondary,
  ghost,
  danger,
  className = "",
  ...props
}) {
  return (
    <button
      className={`button ${secondary ? "secondary" : ghost ? "ghost" : danger ? "danger" : "primary"} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
export function Field({ label, name, errors = {}, hint, children, ...props }) {
  const control =
    isValidElement(children) &&
    ["select", "textarea", "input"].includes(children.type)
      ? cloneElement(children, {
          "aria-invalid": !!errors[name],
          "aria-describedby": `${name}-hint`,
        })
      : children;
  return (
    <div className={`field ${errors[name] ? "invalid" : ""}`}>
      <label htmlFor={name}>{label}</label>
      {control || (
        <input
          id={name}
          name={name}
          aria-invalid={!!errors[name]}
          aria-describedby={`${name}-hint`}
          {...props}
        />
      )}
      <small id={`${name}-hint`} className={errors[name] ? "field-error" : ""}>
        {errors[name] || hint}
      </small>
    </div>
  );
}
export function Empty({
  icon: Icon = CalendarDays,
  title,
  children,
  action,
  headingLevel = 2,
}) {
  const Heading = headingLevel === 1 ? "h1" : "h2";
  return (
    <div className="empty">
      <Icon size={32} strokeWidth={1.4} />
      <Heading>{title}</Heading>
      <p>{children}</p>
      {action}
    </div>
  );
}
export function Notice({ children, error }) {
  return (
    <div
      className={`notice ${error ? "error" : ""}`}
      role={error ? "alert" : "status"}
    >
      {error ? <AlertCircle size={18} /> : <CircleHelp size={18} />}
      <div>{children}</div>
    </div>
  );
}
export function PageTitle({ title, subtitle, action }) {
  return (
    <div className="page-title">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
export function Back({ href = "#/", children = "返回探索活動" }) {
  return (
    <a className="back-link" href={href}>
      <ArrowLeft size={16} />
      {children}
    </a>
  );
}
export function Dialog({ title, onClose, children }) {
  const titleId = useId();
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    el.showModal();
    return () => {
      if (el.open) el.close();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
      aria-labelledby={titleId}
    >
      <div className="dialog-head">
        <h2 id={titleId}>{title}</h2>
        <button
          aria-label="關閉對話框"
          className="icon-button"
          onClick={onClose}
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function RequireMember({ children }) {
  const { state } = useApp();
  if (!state.user || !state.user.verified)
    return (
      <Empty
        icon={ShieldCheck}
        headingLevel={1}
        title={state.user ? "還差一步，驗證你的 Email" : "登入，讓相遇開始"}
        action={
          <Button onClick={() => go(state.user ? "/verify" : `/login?next=${encodeURIComponent(location.hash.slice(1).split("?")[0])}`)}>
            {state.user ? "前往驗證" : "登入 / 註冊"}
            <ArrowRight size={16} />
          </Button>
        }
      >
        完成登入與信箱驗證後，就能報名、建立活動與查看個人資料。
      </Empty>
    );
  return children;
}
