import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  Bell,
  Bookmark,
  CheckCircle2,
  Compass,
  KeyRound,
  MessageSquare,
  FlaskConical,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  Menu,
  Plus,
  Ticket,
  UserRound,
  X,
} from "lucide-react";
import { createRepository } from "./repository.js";
import {
  Avatar,
  Brand,
  Button,
  Context,
  Dialog,
  Empty,
  Notice,
  RequireMember,
  go,
  useApp,
} from "./ui.jsx";
import {
  CheckInPage,
  EnterRoom,
  Explore,
  InvitationLink,
  EventDetail,
  Favorites,
  Registrations,
  Notifications,
} from "./pages/Explore.jsx";
import { Hosting, ManageEvent, EventEditor } from "./pages/Hosting.jsx";
import { AuthPage, DemoTools } from "./pages/Account.jsx";
import { SharingBoard } from "./pages/Board.jsx";
import { createReadTracker } from "./notification-state.js";
import { AdminReports, AdminOptions, AdminAudit, AdminPolls } from "./pages/Moderation.jsx";
import { AdminEvents, AdminMembers } from "./pages/AdminMembers.jsx";
import { Profile, PublicProfile } from "./pages/Profile.jsx";
import { Polls, CreatePoll, PollDetail } from "./pages/Polls.jsx";

function Shell({ route, requestDeparture, commitNavigation, children }) {
  const { state, api, run, toast } = useApp();
  const [menu, setMenu] = useState(false);
  useEffect(() => setMenu(false), [route]);
  const unread = state.notifications.filter(
    (n) => n.userId === state.user?.id && !n.readAt,
  ).length;
  const navigation = [
    ["/", Compass, "探索活動"],
    ["/room", KeyRound, "輸入房間碼"],
    ["/favorites", Bookmark, "我的收藏"],
    ["/registrations", Ticket, "我的報名"],
    ["/hosting", LayoutDashboard, "主辦工作台"],
    ["/notifications", Bell, "通知中心"],
    ["/board", MessageSquare, "分享討論"],
    ["/profile", UserRound, "我的 Profile"],
    ["/polls", LayoutDashboard, "時間調查"],
  ];
  if (state.user?.verified && state.user?.active && state.user?.role === "ADMIN") navigation.push(["/admin/members", UserRound, "Admin功能"]);
  return (
    <div className="app-shell">
      <a
        className="skip-link"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main-content").focus();
        }}
      >
        跳至主要內容
      </a>
      <div className="mobile-top">
        <Brand />
        <button
          className="icon-button"
          aria-label={menu ? "關閉選單" : "開啟選單"}
          aria-expanded={menu}
          onClick={() => setMenu(!menu)}
        >
          {menu ? <X /> : <Menu />}
        </button>
      </div>
      <aside className={`sidebar ${menu ? "mobile-open" : ""}`}>
        <div className="desktop-brand">
          <Brand />
        </div>
        <div className="sidebar-label">你的下一個好時光</div>
        <nav aria-label="主要導覽">
          {navigation.map(([url, Icon, label]) => {
            const isActive = url === "/" ? route === "/" : url.startsWith("/admin") ? route.startsWith("/admin") : route.startsWith(url);
            return (
            <a
              key={url}
              href={`#${url}`}
              className={isActive ? "active" : ""}
              aria-current={isActive ? "page" : undefined}
            >
              <Icon size={19} strokeWidth={1.7} />
              {label}
              {url === "/notifications" && unread > 0 && (
                <span className="nav-count">{unread}</span>
              )}
            </a>
            );
          })}
        </nav>
        <a className="create-link" href="#/create">
          <Plus size={18} />
          發起一場活動
        </a>
        <div className="sidebar-bottom">
          <div className="side-note">
            <span>一起，比一個人有意思。</span>
            <p>
              把喜歡的事分享出去，
              <br />
              總有人想和你一起。
            </p>
          </div>
          {state.devTools && (
            <a href="#/demo" className="demo-link">
              <FlaskConical size={16} />
              開發測試工具 <ArrowUpRight size={14} />
            </a>
          )}
          {state.user ? (
            <div className="user-row">
              <Avatar user={state.user} />
              <div>
                <strong>{state.user.nickname}</strong>
                <small>
                  {state.user.verified ? "已驗證會員" : "等待信箱驗證"}
                </small>
              </div>
              <button
                className="icon-button"
                aria-label="登出"
                onClick={() => requestDeparture(async (savedDestination) => {
                  if (await run(() => api.logout(), "已登出")) commitNavigation("/");
                  else if (savedDestination) {
                    commitNavigation(savedDestination);
                    toast("活動已儲存，登出未完成");
                  }
                })}
              >
                <LogOut size={17} />
              </button>
            </div>
          ) : (
            <div className="guest-actions">
              <a className="button primary" href="#/login">
                登入
              </a>
              <a href="#/register">
                建立帳號 <ArrowUpRight size={14} />
              </a>
            </div>
          )}
        </div>
      </aside>
      <main className="main" id="main-content" tabIndex={-1}>
        <div className="workspace-line">
          <span>
            活動與揪團 /{" "}
            {route === "/"
              ? "探索"
              : route.startsWith("/hosting")
                ? "主辦"
                : "你的旅程"}
          </span>
          {state.devTools && (
            <a href="#/demo">
              <span className="demo-dot" />
              開發測試版<span className="desktop-only">・資料已連線</span>
            </a>
          )}
        </div>
        {children}
        <footer>
          <Brand />
          <span>把喜歡的事，變成一起。</span>
          <nav className="footer-info" aria-label="網站資訊">
            <a href="/about/" target="_blank" rel="noreferrer" aria-label="關於 JoinPal（另開分頁）">關於 JoinPal ↗</a>
            <a href="/privacy/" target="_blank" rel="noreferrer" aria-label="隱私權政策（另開分頁）">隱私權政策 ↗</a>
            <a href="/terms/" target="_blank" rel="noreferrer" aria-label="服務條款（另開分頁）">服務條款 ↗</a>
          </nav>
          <small>
            所有時間皆為台灣時間 UTC+8
            <br />
            情境照片：
            <a href="https://unsplash.com" target="_blank" rel="noreferrer">
              Unsplash
            </a>
          </small>
        </footer>
      </main>
    </div>
  );
}
export default function App() {
  const [route, setRoute] = useState(() => location.hash.slice(1) || "/");
  const editorGuard = useRef(null);
  const activeLocation = useRef({
    route,
    index: history.state?.joinPalRouteIndex ?? 0,
  });
  const [api] = useState(() => createRepository());
  const [state, setState] = useState(null);
  const [fatal, setFatal] = useState("");
  const [now, setNow] = useState(Date.now());
  const [message, setMessage] = useState("");
  const [operationError, setOperationError] = useState("");
  const toastTimer = useRef(null);
  const refreshSequence = useRef(0);
  const clockOffset = useRef(0);
  const reads = useRef(createReadTracker());
  const serverState = useRef(null);
  const notificationRequests = useRef(0);
  const appliedNotifications = useRef(0);
  const identityEpoch = useRef(0);
  const fullRequests = useRef(0);
  const notificationBusy = useRef(false);
  const toast = (text) => {
    setMessage(text);
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setMessage(""), 4500);
  };
  const refresh = async ({ quiet = false } = {}) => {
    const sequence = ++refreshSequence.current;
    const notificationVersion = ++notificationRequests.current;
    fullRequests.current++;
    try {
      const next = await api.snapshot();
      if (sequence !== refreshSequence.current) return;
      clockOffset.current = next.serverTime - Date.now();
      setNow(next.serverTime);
      // A slow full snapshot must not overwrite a newer focused notification read.
      const sameIdentity = next.user?.id === serverState.current?.user?.id;
      if (sameIdentity && appliedNotifications.current > notificationVersion) next.notifications = serverState.current.notifications;
      else appliedNotifications.current = notificationVersion;
      if (!sameIdentity) identityEpoch.current++;
      serverState.current = next;
      reads.current.identity(next.user?.id);
      setState({ ...next, notifications: reads.current.project(next.notifications) });
      setFatal("");
    } catch (e) {
      if (sequence !== refreshSequence.current) return;
      if (quiet) throw e;
      if (editorGuard.current?.protecting) return;
      setFatal(e.message);
    } finally { fullRequests.current--; }
  };
  const requestDeparture = (leave, stay) => {
    if (!editorGuard.current?.requestLeave(leave, stay)) leave();
  };
  const currentHistoryIndex = () => {
    const existing = history.state?.joinPalRouteIndex;
    if (Number.isInteger(existing)) return existing;
    // New hash entries start without state. Mark them so canceling Back or Forward
    // can restore the editor without overwriting either entry.
    const index = activeLocation.current.index + 1;
    history.replaceState({ ...history.state, joinPalRouteIndex: index }, "");
    return index;
  };
  const applyRoute = () => {
    const nextRoute = location.hash.slice(1) || "/";
    const previousRoute = activeLocation.current.route;
    activeLocation.current = { route: nextRoute, index: currentHistoryIndex() };
    if (nextRoute === previousRoute) return;
    setRoute(nextRoute);
    refresh();
    window.scrollTo({ top: 0 });
  };
  const commitNavigation = (path) => {
    go(path);
    applyRoute();
  };
  useEffect(() => {
    history.replaceState({ ...history.state, joinPalRouteIndex: activeLocation.current.index }, "");
    refresh();
    const listener = () => refresh();
    const navigation = () => {
      const active = activeLocation.current;
      const hash = location.hash;
      if ((hash.slice(1) || "/") === active.route) {
        applyRoute();
        editorGuard.current?.returnedToEditor();
        return;
      }
      currentHistoryIndex();
      const restore = () => {
        const offset = active.index - history.state?.joinPalRouteIndex;
        if (offset) history.go(offset);
      };
      requestDeparture(() => {
        if (location.hash !== hash) location.hash = hash;
        applyRoute();
      }, restore);
    };
    const onLink = (event) => {
      if (!editorGuard.current?.protecting || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = event.target.closest?.('a[href^="#/"]');
      if (!link || (link.target && link.target !== "_self") || link.hasAttribute("download")) return;
      const path = link.hash.slice(1);
      if (path === activeLocation.current.route) return;
      event.preventDefault();
      requestDeparture(() => commitNavigation(path));
    };
    const timer = setInterval(() => {
      setNow(Date.now() + clockOffset.current);
    }, 1000);
    const snapshotTimer = setInterval(() => { if (!fullRequests.current) refresh(); }, 15000);
    window.addEventListener("storage", listener);
    window.addEventListener("hashchange", navigation);
    document.addEventListener("click", onLink);
    return () => {
      clearInterval(timer);
      clearInterval(snapshotTimer);
      clearTimeout(toastTimer.current);
      window.removeEventListener("storage", listener);
      window.removeEventListener("hashchange", navigation);
      document.removeEventListener("click", onLink);
    };
  }, [api]);
  useEffect(() => {
    setOperationError("");
    const titles = {
      "": "探索活動",
      events: "活動詳情",
      room: "輸入房間碼",
      invitations: "活動邀請",
      checkin: "活動簽到",
      board: "分享討論",
      profile: "我的 Profile",
      profiles: "公開 Profile",
      polls: "時間調查",
      hosting: "主辦工作台",
      favorites: "我的收藏",
      registrations: "我的報名",
      notifications: "通知中心",
      admin: route.startsWith("/admin/reports") ? "檢舉處理" : route.startsWith("/admin/events") ? "活動管理" : route.startsWith("/admin/options") ? "分類與檢舉原因" : route.startsWith("/admin/audit") ? "操作稽核" : route.startsWith("/admin/polls") ? "調查聚合統計" : "會員資料更正",
      create: "發起活動",
      edit: "編輯活動",
      login: "登入",
      register: "建立帳號",
      verify: "驗證信箱",
      forgot: "忘記密碼",
      reset: "重設密碼",
      demo: "開發測試工具",
    };
    document.title = `${titles[route.split("/")[1]?.split("?")[0]] || "活動與揪團"} | JoinPal`;
  }, [route]);
  // Each operation owns only its pending read overlay, never an app snapshot.
  const markReadLocally = (id) => {
    const settle = reads.current.begin(serverState.current?.notifications || [], id);
    setState((s) => ({ ...s, notifications: reads.current.project(serverState.current.notifications) }));
    return (success) => {
      if (!settle(success)) return;
      setState((s) => ({ ...s, notifications: reads.current.project(serverState.current.notifications) }));
    };
  };
  useEffect(() => {
    if (!state?.user?.verified) return;
    let stopped = false, timer;
    const userId = state.user.id;
    const poll = async () => {
      if (notificationBusy.current) { timer = setTimeout(poll, 2000); return; }
      notificationBusy.current = true;
      const sequence = ++notificationRequests.current;
      const epoch = identityEpoch.current;
      try {
        const result = await api.notifications();
        if (stopped || sequence < appliedNotifications.current || epoch !== identityEpoch.current || serverState.current?.user?.id !== userId) return;
        if (result.userId !== userId) { await refresh(); return; }
        appliedNotifications.current = sequence;
        serverState.current = { ...serverState.current, notifications: result.notifications };
        setState((s) => ({ ...s, notifications: reads.current.project(result.notifications) }));
        // An arriving event invitation also needs its action data and event details.
        if (result.notifications.some((n) => n.invitationId && !serverState.current.invitations.some((i) => i.id === n.invitationId))) await refresh();
      } catch (error) {
        if (!stopped && (error.status === 401 || error.status === 403 || serverState.current?.user?.id !== userId)) await refresh();
        // Other transient focused-poll failures retry without replacing the page.
      }
      finally { notificationBusy.current = false; if (!stopped) timer = setTimeout(poll, 2000); }
    };
    timer = setTimeout(poll, 2000);
    return () => { stopped = true; clearTimeout(timer); };
  }, [api, state?.user?.id, state?.user?.verified]);
  const run = async (fn, success) => {
    try {
      const result = await fn();
      await refresh();
      if (success) toast(success);
      return result;
    } catch (e) {
      setOperationError(e.message);
      return false;
    }
  };
  if (fatal)
    return (
      <div className="fatal">
        <h1>暫時無法連線到伺服器</h1>
        <Notice error>{fatal}</Notice>
        <Button onClick={refresh}>重新連線</Button>
      </div>
    );
  if (!state)
    return (
      <div className="loading-shell">
        <Brand />
        <p>
          <LoaderCircle className="spin" size={18} />
          正在準備下一場相聚…
        </p>
      </div>
    );
  let page;
  const path = route.split("?")[0];
  if (path === "/") page = <Explore />;
  else if (path.startsWith("/events/"))
    page = <EventDetail id={path.split("/")[2]} />;
  else if (path === "/hosting")
    page = (
      <RequireMember>
        <Hosting />
      </RequireMember>
    );
  else if (path.startsWith("/hosting/"))
    page = (
      <RequireMember>
        <ManageEvent id={path.split("/")[2]} />
      </RequireMember>
    );
  else if (path === "/create" || path.startsWith("/edit/"))
    page = (
      <RequireMember>
        <EventEditor id={path.split("/")[2]} />
      </RequireMember>
    );
  else if (path === "/admin/reports") page = <RequireMember><AdminReports /></RequireMember>;
  else if (path === "/admin/events") page = <RequireMember><AdminEvents /></RequireMember>;
  else if (path === "/admin/options") page = <RequireMember><AdminOptions /></RequireMember>;
  else if (path === "/admin/members") page = <RequireMember><AdminMembers /></RequireMember>;
  else if (path === "/admin/audit") page = <RequireMember><AdminAudit /></RequireMember>;
  else if (path === "/admin/polls") page = <RequireMember><AdminPolls /></RequireMember>;
  else if (path === "/board") page = <SharingBoard />;
  else if (path === "/profile") page = <RequireMember><Profile /></RequireMember>;
  else if (path.startsWith("/profiles/")) page = <PublicProfile id={path.split("/")[2]} />;
  else if (path === "/polls") page = <RequireMember><Polls /></RequireMember>;
  else if (path === "/polls/create") page = <RequireMember><CreatePoll /></RequireMember>;
  else if (path.startsWith("/polls/")) page = <RequireMember><PollDetail id={path.split("/")[2]} /></RequireMember>;
  else if (path.startsWith("/checkin/"))
    page = <CheckInPage id={path.split("/")[2]} />;
  else if (path.startsWith("/invitations/"))
    page = <InvitationLink id={path.split("/")[2]} />;
  else if (path === "/room")
    page = (
      <RequireMember>
        <EnterRoom />
      </RequireMember>
    );
  else if (path === "/favorites") page = <RequireMember><Favorites /></RequireMember>;
  else if (path === "/registrations")
    page = (
      <RequireMember>
        <Registrations />
      </RequireMember>
    );
  else if (path === "/notifications")
    page = (
      <RequireMember>
        <Notifications />
      </RequireMember>
    );
  else if (/^\/(login|register|forgot|reset|verify)(\/|$)/.test(path))
    page = <AuthPage route={route} />;
  else if (path === "/demo" && state.devTools) page = <DemoTools />;
  else
    page = (
      <Empty
        title="這個頁面不存在"
        action={
          <a href="#/" className="button secondary">
            返回探索活動
          </a>
        }
      >
        回到探索，找找下一場想參加的活動。
      </Empty>
    );
  return (
    <Context.Provider
      value={{ state, api, refresh, run, toast, now, markReadLocally, editorGuard, commitNavigation }}
    >
      <Shell route={path} requestDeparture={requestDeparture} commitNavigation={commitNavigation}>
        <div key={/^\/(login|register|forgot|reset|verify)(\/|$)/.test(path) ? route : `${route}:${state.user?.id || "guest"}`}>{page}</div>
      </Shell>
      {message && (
        <div className="toast" role="status">
          <CheckCircle2 size={18} />
          {message}
          <button onClick={() => setMessage("")} aria-label="關閉提示">
            <X size={15} />
          </button>
        </div>
      )}
      {operationError && (
        <Dialog title="這次操作未完成" onClose={() => setOperationError("")}>
          <Notice error>{operationError}</Notice>
          <div className="dialog-actions">
            <Button onClick={() => setOperationError("")}>知道了</Button>
          </div>
        </Dialog>
      )}
    </Context.Provider>
  );
}
