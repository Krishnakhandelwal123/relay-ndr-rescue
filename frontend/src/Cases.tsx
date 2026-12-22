import { useState, useRef, useEffect, type FormEvent } from "react";
import { useQueryClient, useMutation } from "@tanstack/react-query";
import { Link, useParams, useLocation } from "react-router";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Search,
  SlidersHorizontal,
  UserRoundCheck,
  Send,
  ScanSearch,
  Bot,
  Package,
  PanelRight,
  Link2,
  MessageCircle,
  Clock3,
} from "lucide-react";
import {
  api,
  age,
  langs,
  reason,
  stamp,
  title,
  useData,
  actions,
  type Filters,
  type Case,
  type Page,
  type Detail,
  type Operation,
  type Profile,
  type ChatMessage,
} from "./lib/api";
import {
  Badge,
  Empty,
  ErrorNote,
  Loading,
  Modal,
  Select,
} from "./components/shared";
import { Button } from "./components/ui/button";
import { Cohort } from "@/components/Cohort";
const options = (names: string) =>
  Object.fromEntries(names.split(" ").map((k) => [k, title(k)]));
const write = options(
  "pending executing verification_required verified rejected manual_review",
);
function Evidence({ op }: { op: Operation }) {
  const read = useMutation({
    mutationFn: () =>
      api<{ result: string }>("ops/operations/" + op.id + "/verify", {}),
  });
  return (
    <section className="evidence">
      <h3>
        {actions[op.kind]} <Badge value={op.state} />
      </h3>
      <p>
        Requested {stamp(op.issued)}
        <br />
        Dispatches {op.attempts} · Checks {op.checks}
      </p>
      <p>
        Dispatched {stamp(op.dispatch)}
        <br />
        Finished {stamp(op.finished)}
      </p>
      {op.error && <p>{title(op.error)}</p>}
      {["manual_review", "verification_required", "executing"].includes(
        op.state,
      ) && (
        <p className="warning">
          The update may have taken effect. Keep the case on hold and check with
          your lead.
        </p>
      )}
      <button
        className="link"
        disabled={read.isPending}
        onClick={() => read.mutate()}
      >
        <ScanSearch />
        {read.isPending ? "Checking…" : "Check TMS evidence"}
      </button>
      {read.data && (
        <p role="status">
          {read.data.result.replace(/\.$/, "")}. Read only. The ledger is
          unchanged.
        </p>
      )}
      {read.error && <ErrorNote error={read.error} />}
    </section>
  );
}
export function Transcript({
  messages,
  language,
}: {
  messages: ChatMessage[];
  language: string;
}) {
  const ref = useRef<HTMLDivElement>(null),
    bottom = useRef(true);
  const [unread, setUnread] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (el && bottom.current) el.scrollTop = el.scrollHeight;
    else setUnread(true);
  }, [messages.length]);
  return (
    <div
      className="transcript"
      role="log"
      aria-label="Conversation history"
      tabIndex={0}
      ref={ref}
      onScroll={(e) => {
        const el = e.currentTarget;
        bottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 50;
        if (bottom.current) setUnread(false);
      }}
    >
      {messages.map((m) => (
        <div key={m.sequence} className={"bubble " + m.role}>
          <div>
            <b>
              {m.role === "customer"
                ? "Customer"
                : m.role === "operator"
                  ? "Support"
                  : "Relay AI"}
            </b>
            <time>{stamp(m.at, true)}</time>
          </div>
          <span lang={language === "hinglish" ? "hi-Latn" : language}>
            {m.text}
          </span>
        </div>
      ))}
      {unread && (
        <button
          className="outline newer"
          onClick={() => {
            if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
          }}
        >
          New messages
        </button>
      )}
    </div>
  );
}
function Workspace({ id, profile }: { id: string; profile: Profile }) {
  const q = useData<Detail>([profile.scope, "case", id], "ops/cases/" + id);
  const qc = useQueryClient();
  const [context, show] = useState(false);
  const [confirm, ask] = useState<{
    action: string;
    version: number;
    epoch: number;
  } | null>(null);
  const [link, invite] = useState("");
  const cmd = useMutation({
    mutationFn: (body: object) =>
      api<{ token?: string }>("ops/cases/" + id, body),
    onSettled: async (res) => {
      ask(null);
      if (res?.token) invite(res.token);
      await qc.invalidateQueries({ queryKey: [profile.scope] });
    },
  });
  const d = q.data;
  if (!d || d.id !== id)
    return q.error ? (
      <ErrorNote error={q.error} retry={() => void q.refetch()} />
    ) : (
      <Loading />
    );
  const frozen = cmd.isPending || q.isError;
  const blocked =
    d.stopped || ["closed", "resolved", "opted_out"].includes(d.status);
  const execute = (action: string, template?: string) =>
    cmd.mutate({
      action,
      template,
      epoch: d.epoch ?? 0,
      version: d.version ?? 0,
    });
  const control = (action: string) =>
    ask({ action, version: d.version, epoch: d.epoch });
  const details = (
    <>
      <section>
        <h3>
          <Package />
          Shipment context
        </h3>
        <dl>
          {[
            ["Brand", d.brand],
            ["Reason", reason[d.reason]],
            ["Attempt", d.attempt + " · " + stamp(d.at)],
            ["Language", langs[d.language]],
            [
              "Owner",
              d.assigned ||
                (d.owner === "desk" ? "Needs an operator" : "Relay AI"),
            ],
            ["Delivery", "Unconfirmed"],
          ].map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
        {d.active && !blocked && (
          <>
            {" "}
            {d.mine ? (
              <div className="controls">
                <button
                  disabled={frozen}
                  className="outline"
                  onClick={() => control("release")}
                >
                  Release
                </button>
                <button
                  disabled={frozen || d.pending}
                  className="outline"
                  onClick={() => control("resume")}
                >
                  <Bot />
                  Return to AI
                </button>
              </div>
            ) : (
              d.owner !== "human" && (
                <Button disabled={frozen} onClick={() => control("take")}>
                  <UserRoundCheck />
                  Take over
                </Button>
              )
            )}
            {profile.lead && (
              <button
                className="link"
                disabled={frozen}
                onClick={() => execute("invite")}
              >
                <Link2 />
                Create customer link
              </button>
            )}
          </>
        )}
      </section>
      <section>
        <h3>Latest proposal</h3>
        {d.change ? (
          <>
            <b>
              {actions[d.change.kind]} · rev {d.revision}
            </b>
            <p>{d.change.summary}</p>
            <small>{d.change.status}</small>
          </>
        ) : (
          <p>No change proposed</p>
        )}
      </section>
      {d.history.map((op) => (
        <Evidence key={op.id} op={op} />
      ))}
      <section>
        <h3>
          <Clock3 />
          Activity timeline
        </h3>
        <ol className="timeline">
          {d.events
            .slice()
            .reverse()
            .map((e, i) => (
              <li key={i}>
                {title(e.event)}
                <small>{stamp(e.at)} IST</small>
              </li>
            ))}
        </ol>
      </section>
    </>
  );
  return (
    <>
      <div className="thread">
        <div className="threadhead">
          <Link
            className="icon back"
            aria-label="Back to conversations"
            to="/ops/conversations"
          >
            <ArrowLeft />
          </Link>
          <div className="spacer">
            <h2>
              {d.ref} · {d.brand}
            </h2>
            <small>
              {reason[d.reason]} · {langs[d.language]}
            </small>
          </div>
          <Badge
            value={
              d.stopped
                ? "opted_out"
                : d.owner === "bot"
                  ? ["closed", "resolved"].includes(d.status)
                    ? d.status
                    : "AI active"
                  : (d.assigned ?? "Escalated")
            }
          />
          <button
            className="icon contexttoggle"
            aria-label="Shipment context"
            onClick={() => show(true)}
          >
            <PanelRight />
          </button>
        </div>
        {q.error && (
          <ErrorNote error={q.error} retry={() => void q.refetch()} />
        )}
        {cmd.error && <ErrorNote error={cmd.error} />}
        {d.op &&
          ["verification_required", "manual_review", "executing"].includes(
            d.op.state,
          ) && (
            <div className="warning">
              Checking update · Avoid a second booking
            </div>
          )}
        {d.active ? (
          <Transcript messages={d.messages} language={d.language} />
        ) : (
          <Empty>
            No opening yet
            {d.status === "open" && !d.stopped && (
              <Button disabled={frozen} onClick={() => execute("open")}>
                Open conversation
              </Button>
            )}
          </Empty>
        )}
        {d.active &&
          (d.mine && !blocked ? (
            <Composer
              key={d.version + "-" + d.epoch}
              d={d}
              disabled={frozen}
              send={(v) => execute("reply", v)}
            />
          ) : (
            <div className="footnote">
              {blocked
                ? "Conversation closed · Replies disabled"
                : d.owner === "bot"
                  ? "Take over to send approved replies."
                  : d.owner === "desk"
                    ? "Waiting for a human operator."
                    : "Assigned to " + d.assigned}
            </div>
          ))}
      </div>
      <div className="context">{details}</div>
      {context && (
        <Modal label={d.ref} close={() => show(false)}>
          <div className="context mobilecontext">{details}</div>
        </Modal>
      )}
      {confirm && (
        <Modal
          label={
            {
              take: "Take over",
              release: "Release to desk",
              resume: "Return to AI",
            }[confirm.action] +
            " · " +
            d.ref
          }
          close={() => ask(null)}
        >
          <p>
            {confirm.action === "take"
              ? "AI replies will pause and unconfirmed proposals will expire. Dispatched updates will still be checked."
              : confirm.action === "release"
                ? "This case will return to the unassigned desk."
                : "AI replies will resume on the next customer message. Old proposals and timers will stay cancelled."}
          </p>
          <div className="controls">
            <button className="outline" onClick={() => ask(null)}>
              Cancel
            </button>
            <Button
              disabled={
                frozen ||
                confirm.version !== d.version ||
                confirm.epoch !== d.epoch
              }
              onClick={() => cmd.mutate(confirm)}
            >
              Confirm
            </Button>
          </div>
        </Modal>
      )}
      {link && (
        <Modal label="One-time invitation" close={() => invite("")}>
          <p>
            For the intended recipient only. Expires in 30 minutes. Opening the
            link consumes it.
          </p>
          <a
            className="link"
            href={"/chat#" + link}
            target="_blank"
            rel="noreferrer"
            onClick={() => invite("")}
          >
            Open customer chat
          </a>
          <button
            className="outline"
            onClick={async (e) => {
              const b = e.currentTarget;
              try {
                await navigator.clipboard.writeText(
                  location.origin + "/chat#" + link,
                );
                b.innerText = "Copied";
              } catch {
                b.innerText = "Use the chat link above";
              }
            }}
          >
            Copy link
          </button>
        </Modal>
      )}
    </>
  );
}
function Composer({
  d,
  disabled,
  send,
}: {
  d: Detail;
  disabled: boolean;
  send: (v: string) => void;
}) {
  const [v, set] = useState("");
  return (
    <div className="composer">
      <span>Approved reply · {d.ref}</span>
      <div className="controls">
        <Select
          label="Select a reply"
          value={v}
          options={{
            human: "Offer support",
            redirect: "Delivery assistance",
            clarify: "Ask for clarification",
          }}
          onChange={set}
        />
        <Button disabled={!v || disabled} onClick={() => send(v)}>
          <Send />
          Send
        </Button>
      </div>
      <p>{d.templates[v]}</p>
    </div>
  );
}
function label(c: Case) {
  return c.stopped ? "opted_out" : c.owner === "desk" ? "escalated" : c.status;
}
export function Cases({ profile, view }: { profile: Profile; view: string }) {
  const { id } = useParams(),
    location = useLocation();
  const [filters, set] = useState<Filters>(() => ({
    ...Object.fromEntries(new URLSearchParams(location.search)),
    page: 1,
  }));
  const [search, term] = useState({ value: "", key: 0 });
  const chat = view === "chat",
    review = view === "review";
  const [open, toggle] = useState(false);
  const [op, inspect] = useState<Operation | null>(null);
  const page = Number(filters.page ?? 1);
  const body = { view, ...filters, search: search.value };
  const q = useData<Page>(
    [profile.scope, "cases", view, filters, search.key],
    "ops/cases",
    5000,
    body,
  );
  function change(f: Filters) {
    set({ ...f, page: 1 });
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    term({
      value: String(new FormData(e.currentTarget).get("search")).trim(),
      key: search.key + 1,
    });
    change(filters);
  }
  const d = q.data;
  const list = (
    <div className={"queue " + (chat ? "narrow" : "")}>
      <div className="row">
        <h1>
          {chat ? "Conversations" : review ? "Reconciliation" : "Shipments"}
        </h1>
        <span className="muted">
          {d?.total ?? "…"}{" "}
          {review
            ? d?.total === 1
              ? "operation"
              : "operations"
            : d?.total === 1
              ? "case"
              : "cases"}
        </span>
      </div>
      <form onSubmit={submit} className="searchbar">
        <label>
          <Search />
          <input
            name="search"
            aria-label="Shipment number"
            placeholder="Search exact AWB"
            autoComplete="off"
            maxLength={128}
          />
          <button aria-label="Search" className="icon">
            <ChevronRight />
          </button>
        </label>
        <button
          className="outline"
          type="button"
          aria-expanded={open}
          onClick={() => toggle(!open)}
        >
          <SlidersHorizontal />
          Filters
        </button>
        {(search.value || Object.keys(filters).some((k) => k !== "page")) && (
          <button
            className="link"
            type="reset"
            onClick={() => {
              change({});
              term({ value: "", key: search.key + 1 });
            }}
          >
            Clear
          </button>
        )}
      </form>
      {open && (
        <>
          <Cohort profile={profile} filters={filters} set={change} />
          <div className="filters">
            {Object.entries({
              status: options(
                "open waiting collecting awaiting_confirmation escalated resolved opted_out closed",
              ),
              write,
              owner: { mine: "Mine", free: "Unassigned" },
              age: { "20": "20m+", "30": "30m+", "120": "2h+" },
              outcome: options(
                "reattempt address_update prepaid rto no_reply close_politely opt_out",
              ),
            }).map(([k, opts]) => (
              <Select
                key={k}
                label={title(k)}
                value={String(filters[k] ?? "")}
                options={opts as Record<string, string>}
                onChange={(val) => change({ ...filters, [k]: val })}
              />
            ))}
          </div>
        </>
      )}
      {q.error && <ErrorNote error={q.error} retry={() => void q.refetch()} />}
      {!d && !q.error && <Loading />}
      {d && !d.items.length && <Empty>No cases match this view.</Empty>}
      {d && d.items.length > 0 && (
        <div className="results">
          {!chat && (
            <div className="listhead">
              <span>Shipment / Brand</span>
              <span>Reason / Language</span>
              <span>Attempt / Age</span>
              <span>Conversation</span>
              <span>Outcome / Owner</span>
              <span>Write-back</span>
            </div>
          )}
          {d.items.map((c) => {
            const path = "/ops/conversations/" + c.id;
            return chat ? (
              <Link
                to={path}
                key={c.id}
                className={"mini " + (id === c.id ? "selected" : "")}
              >
                <div className="row">
                  <b>{c.ref}</b>
                  <small>{age(c)}</small>
                </div>
                <span>
                  {c.brand} · {langs[c.language]}
                </span>
                <small>{reason[c.reason]}</small>
                <Badge
                  value={
                    c.op?.state === "manual_review" ? "manual_review" : label(c)
                  }
                />
              </Link>
            ) : (
              <div className="listrow" key={c.op?.id ?? c.id}>
                <Link to={path}>
                  <strong>{c.ref}</strong>
                  <small>{c.brand}</small>
                </Link>
                <span>
                  {reason[c.reason]}
                  <small>{langs[c.language]}</small>
                </span>
                <span>
                  {stamp(c.at)}
                  <small>{age(c)} ago</small>
                </span>
                <span>
                  <Badge value={label(c)} />
                </span>
                <span>
                  {title(c.outcome)}
                  <small>
                    {c.assigned ??
                      (c.owner === "bot" ? "Relay AI" : "Unassigned")}
                  </small>
                </span>
                <span>
                  {review && c.op ? (
                    <button className="link" onClick={() => inspect(c.op)}>
                      <Badge value={c.op.state} />
                      <ChevronRight />
                    </button>
                  ) : (
                    <Badge value={c.op?.state} />
                  )}
                  <small>{c.op && actions[c.op.kind]}</small>
                </span>
              </div>
            );
          })}
        </div>
      )}
      {d && (
        <div className="pagination">
          <button
            className="icon outline"
            aria-label="Previous page"
            disabled={page <= 1}
            onClick={() => set({ ...filters, page: page - 1 })}
          >
            <ChevronLeft />
          </button>
          Page {page} of {Math.max(1, Math.ceil(d.total / 15))}
          <button
            className="icon outline"
            aria-label="Next page"
            disabled={page * 15 >= d.total}
            onClick={() => set({ ...filters, page: page + 1 })}
          >
            <ChevronRight />
          </button>
        </div>
      )}
      {op && (
        <Modal label="Operation history" close={() => inspect(null)}>
          <Evidence op={op} />
        </Modal>
      )}
    </div>
  );
  return chat ? (
    <div className={"workspace " + (id ? "chosen" : "")}>
      {list}
      {id ? (
        <Workspace id={id} key={id} profile={profile} />
      ) : (
        <Empty>
          <MessageCircle />
          Select a conversation to review its history.
        </Empty>
      )}
    </div>
  ) : (
    <div className="page">{list}</div>
  );
}
