import { useState, type FormEvent } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import {
  Send,
  Hand,
  MessageCircle,
  Headset,
  MapPin,
  CalendarDays,
  LockKeyhole,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Loading, Empty, ErrorNote, Select } from "@/components/shared";
import { api, Failure, langs, useData, type Customer } from "./lib/api";
import { Transcript } from "./Cases";

const ticket = location.pathname === "/chat" ? location.hash.slice(1) : "";
if (ticket) history.replaceState(null, "", "/chat");
let redeemed: Promise<{ scope: string }> | undefined;
export function CustomerChat() {
  const access = useQuery({
    queryKey: ["exchange"],
    retry: false,
    staleTime: Infinity,
    queryFn: async () => {
      if (ticket) {
        const result = await (redeemed ??= api<{ scope: string }>(
          "chat/exchange",
          { token: ticket },
        ));
        sessionStorage.setItem("chat-scope", result.scope);
      }
      return true;
    },
  });
  if (access.isError)
    return (
      <Empty>
        Invalid or expired invitation. Ask your delivery support team for a new
        link.
      </Empty>
    );
  return access.data ? <Chat /> : <Loading />;
}
function Chat() {
  const q = useData<Customer>(["chat"], "chat/thread", 2000);
  const [draft, type] = useState(""),
    [day, pick] = useState(""),
    [address, edit] = useState(false);
  const d = q.data;
  async function post(text: string) {
    if (!d) return;
    await api("chat/messages", {
      text,
      version: d.version,
      epoch: d.epoch,
      proposal: d.proposal,
      token: crypto.randomUUID(),
    });
  }
  const send = useMutation({
    mutationFn: post,
    onSuccess: async () => {
      type("");
      pick("");
      const fresh = await q.refetch();
      if (fresh.data?.proposal) edit(false);
    },
    onError: async () => {
      await q.refetch();
    },
  });
  const stop = useMutation({
    mutationFn: () => post("STOP"),
    onSuccess: async () => {
      await q.refetch();
    },
  });
  if (q.error instanceof Failure && q.error.status === 401)
    return (
      <Empty>
        <LockKeyhole />
        Session ended. Request a fresh link from delivery support.
      </Empty>
    );
  if (!d)
    return q.error ? (
      <ErrorNote error={q.error} retry={() => void q.refetch()} />
    ) : (
      <Loading />
    );
  const busy = send.isPending || stop.isPending || q.isError || d.pending;
  const active = !d.stopped && !["closed", "resolved"].includes(d.status);
  const auto = d.owner === "bot";
  const propose = (s: string) => {
    if (!busy) send.mutate(s);
  };
  function form(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const values = new FormData(e.currentTarget);
    propose(
      String(values.get("line")) +
        ", landmark " +
        values.get("landmark") +
        ", city " +
        values.get("city") +
        ", PIN " +
        values.get("pin"),
    );
  }
  const locale =
    d.language === "hi"
      ? 1
      : d.language === "ta"
        ? 2
        : d.language === "hinglish"
          ? 3
          : 0;
  const translate = (a: string, b: string, c: string, h: string) =>
    [a, b, c, h][locale]!;
  const slots =
    d.actions.includes("reattempt") &&
    (!d.missing.length ||
      d.missing.some((k) => k === "date" || k === "slot")) &&
    d.reason !== "ADDRESS_ISSUE";
  return (
    <main className="customer">
      <div className="phone">
        <header>
          <span className="brandicon">
            <MessageCircle />
          </span>
          <div className="spacer">
            <h2>{d.brand}</h2>
            <small>
              <i className={"dot " + (q.isError ? "gray" : "")} />
              {q.isError
                ? "Reconnecting"
                : d.stopped
                  ? "Contact stopped"
                  : auto
                    ? "Relay delivery help"
                    : d.owner === "desk"
                      ? "Waiting for support"
                      : "Support connected"}
            </small>
          </div>
          {active && auto && (
            <Select
              label="Language"
              options={Object.fromEntries(
                d.languages.map((k) => [k, langs[k]!]),
              )}
              empty={false}
              value={d.language}
              onChange={(v) => propose(langs[v]!)}
            />
          )}
        </header>
        <Transcript messages={d.messages} language={d.language} />
        {q.error && (
          <ErrorNote error={q.error} retry={() => void q.refetch()} />
        )}
        {send.error && <ErrorNote error={send.error} />}
        {stop.error && (
          <p className="error" role="alert">
            We couldn't verify your stop request. Reconnect and try again.
          </p>
        )}
        {active ? (
          <div className="chatControls">
            {busy && <p role="status">Checking for an update…</p>}
            <fieldset disabled={busy}>
              {auto && (
                <div className="quick">
                  {d.proposal ? (
                    <>
                      <Button
                        onClick={() =>
                          propose(translate("Yes", "हाँ", "ஆம்", "Haan"))
                        }
                      >
                        {translate(
                          "Confirm change",
                          "पुष्टि करें",
                          "உறுதி செய்",
                          "Haan, confirm",
                        )}
                      </Button>
                      <button
                        onClick={() =>
                          propose(translate("No", "नहीं", "இல்லை", "Nahi"))
                        }
                      >
                        {translate("Change details", "बदलें", "மாற்று", "Badlein")}
                      </button>
                    </>
                  ) : (
                    <>
                      {slots && (
                        <>
                          <label className="range">
                            <CalendarDays />
                            <select
                              aria-label="Delivery date"
                              value={day}
                              onChange={(e) => pick(e.target.value)}
                            >
                              <option value="">Choose date · IST</option>
                              {d.dates.map((v) => (
                                <option key={v} value={v}>
                                  {new Date(v + "T12:00:00").toLocaleDateString(
                                    "en-GB",
                                    {
                                      weekday: "short",
                                      day: "numeric",
                                      month: "short",
                                    },
                                  )}
                                </option>
                              ))}
                            </select>
                          </label>
                          {d.slots.map((s) => (
                            <button
                              key={s}
                              onClick={() =>
                                propose((day ? day + " " : "") + s)
                              }
                            >
                              {s}
                            </button>
                          ))}
                        </>
                      )}
                      {d.actions.includes("address") &&
                        d.reason === "ADDRESS_ISSUE" && (
                          <button onClick={() => edit(!address)}>
                            <MapPin />
                            {address ? "Close form" : "Correct address"}
                          </button>
                        )}
                      {d.reason === "COD_NOT_READY" &&
                        d.actions.includes("payment-mode") && (
                          <button onClick={() => propose("prepaid")}>
                            Switch to prepaid
                          </button>
                        )}
                      {d.reason === "CUSTOMER_REFUSED" &&
                        d.actions.includes("rto") && (
                          <button onClick={() => propose("return it")}>
                            Return order
                          </button>
                        )}
                    </>
                  )}
                </div>
              )}
              {address && auto && !d.proposal && (
                <form className="address" onSubmit={form}>
                  <input
                    name="line"
                    aria-label="House and street"
                    placeholder="House number and street"
                    required
                  />
                  <input
                    name="landmark"
                    aria-label="Landmark"
                    placeholder="Landmark"
                    required
                  />
                  <input
                    name="city"
                    aria-label="City"
                    placeholder="City"
                    required
                  />
                  <input
                    inputMode="numeric"
                    name="pin"
                    aria-label="Pincode"
                    placeholder="6-digit PIN"
                    maxLength={6}
                    required
                  />
                  <Button>Review address</Button>
                </form>
              )}
              <form
                className="send"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (draft.trim()) propose(draft);
                }}
              >
                <input
                  value={draft}
                  maxLength={2000}
                  aria-label="Message"
                  placeholder={translate(
                    "Type a message…",
                    "संदेश लिखें…",
                    "செய்தி எழுதவும்…",
                    "Message likhein…",
                  )}
                  onChange={(e) => type(e.target.value)}
                />
                <Button aria-label="Send message" disabled={!draft.trim()}>
                  <Send />
                </Button>
              </form>
            </fieldset>
            <div className="row">
              {auto && (
                <button
                  className="link"
                  disabled={busy}
                  onClick={() => propose("human")}
                >
                  <Headset />
                  Ask a person
                </button>
              )}
              <button
                className="link stop"
                disabled={stop.isPending}
                onClick={() => stop.mutate()}
              >
                <Hand />
                Stop messages
              </button>
            </div>
          </div>
        ) : (
          <div className="footnote">
            {d.stopped
              ? "Messages stopped"
              : d.status === "resolved"
                ? "Delivery decision verified"
                : "Conversation closed"}
          </div>
        )}
      </div>
    </main>
  );
}
