import { useEffect, useState, type FormEvent, lazy, Suspense } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Routes,
  Route,
  Link,
  NavLink,
  useLocation,
  Navigate,
} from "react-router";
import {
  LayoutDashboard,
  Package,
  MessagesSquare,
  GitPullRequest,
  ChartNoAxesCombined,
  Settings2,
  PanelLeft,
  ChevronRight,
  Sun,
  Moon,
  Monitor,
  LogOut,
  Activity,
  RefreshCw,
  LockKeyhole,
  ArrowRight,
  Route as RouteIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { ErrorNote, Logo, Modal, Loading } from "@/components/shared";
import { api, useData, Failure, stamp, type Profile } from "@/lib/api";
import { Cases } from "./Cases";
import { CustomerChat } from "./Customer";
import { Brands, Analytics } from "./Settings";
const Overview = lazy(() => import("./Overview"));
const nav = [
  ["Overview", "/ops", LayoutDashboard],
  ["Shipments", "/ops/shipments", Package],
  ["Conversations", "/ops/conversations", MessagesSquare],
  ["Reconciliation", "/ops/reconciliation", GitPullRequest],
  ["Brand settings", "/ops/brands", Settings2],
  ["Evaluation", "/ops/evaluation", ChartNoAxesCombined],
] as const;
function Theme() {
  const [value, set] = useState(
    () => localStorage.getItem("appearance") ?? "system",
  );
  useEffect(() => {
    document.documentElement.className = value;
    localStorage.setItem("appearance", value);
  }, [value]);
  return (
    <div className="themes" aria-label="Appearance">
      {[Monitor, Sun, Moon].map((Icon, i) => {
        const option = ["system", "light", "dark"][i]!;
        return (
          <button
            key={option}
            aria-label={option + " theme"}
            title={option + " theme"}
            aria-pressed={value === option}
            onClick={() => set(option)}
          >
            <Icon />
          </button>
        );
      })}
    </div>
  );
}
function SignIn({ done, expired }: { done: () => void; expired: boolean }) {
  const login = useMutation({
    mutationFn: (values: object) => api("ops/login", values),
    onSuccess: done,
  });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    login.mutate(Object.fromEntries(new FormData(e.currentTarget)));
  }
  return (
    <main className="signin">
      <header>
        <Logo />
        <Theme />
      </header>
      <form className="card" onSubmit={submit}>
        <div className="loginmark">
          <RouteIcon />
        </div>
        <h1>Operator sign in</h1>
        <p>Access your Dellivery recovery desk.</p>
        {expired && <p role="alert">Session expired. Please sign in again.</p>}
        <label>
          Username
          <input required autoComplete="username" name="username" />
        </label>
        <label>
          Passphrase
          <input
            required
            name="password"
            type="password"
            autoComplete="current-password"
          />
        </label>
        {login.isError && (
          <p className="error" role="alert">
            {login.error instanceof Failure && login.error.status === 401
              ? "Check your username and passphrase."
              : login.error.message}
          </p>
        )}
        <Button disabled={login.isPending}>
          {login.isPending ? "Signing in…" : "Sign in"}
          <ArrowRight />
        </Button>
        <small>
          <LockKeyhole />
          For authorized operators only
        </small>
      </form>
    </main>
  );
}
function Desk() {
  const qc = useQueryClient(),
    loc = useLocation();
  const [expired, setExpired] = useState(false),
    [mobile, setMobile] = useState(false),
    [health, setHealth] = useState(false);
  const user = useData<Profile>(["session"], "ops/session", 10000);
  const logout = useMutation({
    mutationFn: () => api("ops/logout", {}),
    onSuccess: () => {
      qc.clear();
      window.location.replace("/");
    },
  });
  useEffect(() => {
    const end = () => {
      qc.clear();
      setExpired(true);
    };
    window.addEventListener("expired", end);
    return () => window.removeEventListener("expired", end);
  }, [qc]);
  if ((user.error instanceof Failure && user.error.status === 401) || expired)
    return (
      <SignIn
        expired={expired}
        done={() => {
          qc.clear();
          window.location.replace("/ops");
        }}
      />
    );
  if (user.isError)
    return <ErrorNote error={user.error} retry={() => void user.refetch()} />;
  if (!user.data) return <Loading />;
  const p = user.data;
  const current =
    nav.find(
      ([, url]) =>
        url === loc.pathname ||
        (url != "/ops" && loc.pathname.startsWith(url + "/")),
    )?.[0] ?? "Overview";
  const links = (
    <>
      <Logo />
      <nav aria-label="Workspace">
        {nav.map(([name, url, Icon], i) =>
          name === "Evaluation" && !p.lead ? null : (
            <div key={name}>
              {(i === 0 || i === 4) && (
                <small>{i === 0 ? "Workspace" : "Management"}</small>
              )}
              <NavLink to={url} end={i === 0} onClick={() => setMobile(false)}>
                <Icon />
                {name}
              </NavLink>
            </div>
          ),
        )}
      </nav>
      <div className="account">
        <span className="avatar">
          {p.name
            .split(" ")
            .map((x) => x[0])
            .join("")
            .slice(0, 2)}
        </span>
        <div>
          <strong>{p.name}</strong>
          <small>{p.lead ? "Operations lead" : "Desk operator"}</small>
        </div>
        <button
          aria-label="Sign out"
          title="Sign out"
          className="icon"
          onClick={() => logout.mutate()}
        >
          <LogOut />
        </button>
      </div>
    </>
  );
  return (
    <div className="shell" key={p.scope}>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <aside>{links}</aside>
      {mobile && (
        <Modal label="Navigation" close={() => setMobile(false)}>
          <div className="drawer">{links}</div>
        </Modal>
      )}
      <div className="body">
        <header className="top">
          <button
            className="icon hamburger"
            aria-label="Navigation"
            onClick={() => setMobile(true)}
          >
            <PanelLeft />
          </button>
          <div className="crumb">
            <Link to="/ops">Operations</Link>
            <ChevronRight />
            {current}
          </div>
          <div className="spacer" />
          <button className="health" onClick={() => setHealth(true)}>
            <span className={p.health === "Healthy" ? "dot" : "dot gray"} />
            TMS · {p.health}
          </button>
          <Theme />
        </header>
        {health && (
          <Modal label="Integration health" close={() => setHealth(false)}>
            <h3>
              <Activity /> {p.mode} TMS · {p.health}
            </h3>
            <p>Requests in the last minute · {p.permits} / 30</p>
            <p>Last successful call · {stamp(p.last)}</p>
            <p>Last completed scan · {stamp(p.scan)}</p>
            <p>
              Times in IST. Health reflects the latest call, cooldown and
              ten-minute freshness threshold.
            </p>
            <Button onClick={() => void user.refetch()}>
              <RefreshCw />
              Refresh
            </Button>
          </Modal>
        )}
        {logout.isError && <ErrorNote error={logout.error} />}
        <main id="content">
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route path="/ops" element={<Overview profile={p} />} />
              <Route
                path="/ops/shipments"
                element={<Cases key="list" profile={p} view="all" />}
              />
              <Route
                path="/ops/reconciliation"
                element={<Cases key="review" profile={p} view="review" />}
              />
              <Route
                path="/ops/conversations/:id?"
                element={<Cases key="chat" profile={p} view="chat" />}
              />
              <Route path="/ops/brands" element={<Brands profile={p} />} />
              <Route
                path="/ops/evaluation"
                element={p.lead ? <Analytics /> : <p>Access restricted</p>}
              />
              <Route
                path="*"
                element={
                  <Navigate replace to={p.lead ? "/ops" : "/ops/shipments"} />
                }
              />
            </Routes>
          </Suspense>
        </main>
      </div>
    </div>
  );
}
export function App() {
  return (
    <Routes>
      <Route path="/chat" element={<CustomerChat />} />
      <Route path="*" element={<Desk />} />
    </Routes>
  );
}
