import { useQuery } from "@tanstack/react-query";
export type Profile = {
  name: string;
  lead: boolean;
  scope: string;
  brands: string[];
  mode: string;
  health: string;
  permits: number;
  last: string | null;
  scan: string | null;
};
export type Operation = {
  id: string;
  kind: string;
  state: string;
  attempts: number;
  checks: number;
  issued: string;
  dispatch: string | null;
  finished: string | null;
  error: string | null;
};
export type Case = {
  id: string;
  ref: string;
  brand: string;
  reason: string;
  language: string;
  attempt: number;
  at: string;
  status: string;
  owner: string | null;
  assigned: string | null;
  mine: boolean;
  stopped: boolean;
  outcome: string | null;
  op: Operation | null;
  active: boolean;
};
export type ChatMessage = {
  role: string;
  text: string;
  at: string;
  sequence: number;
  template: string | null;
};
export type Thread = {
  messages: ChatMessage[];
  version: number;
  epoch: number;
  proposal: string | null;
  revision: number;
  pending: boolean;
  reminded: boolean;
  language: string;
  reason: string;
  owner: string | null;
  brand: string;
  stopped: boolean;
  status: string;
};
export type Customer = Thread & {
  languages: string[];
  actions: string[];
  dates: string[];
  slots: string[];
  missing: string[];
};
export type Detail = Thread &
  Case & {
    events: { event: string; at: string }[];
    templates: Record<string, string>;
    history: Operation[];
    change?: { kind: string; status: string; summary: string | null };
  };
export type Metrics = {
  events: number;
  shipments: number;
  contacted: number;
  opened: number;
  answered: number;
  resolved: number;
  verified: number;
  escalations: number;
  uncertain: number;
  late: number;
  median: number | null;
  p90: number | null;
  measured: number;
  reasons: Record<string, number>;
  daily: { day: string; count: number }[];
  updated: string;
};
export type Page = { items: Case[]; total: number };
export type Rules = {
  tone: string;
  languages: string[];
  actions: string[];
  remind_minutes: number;
  escalate_minutes: number;
};
export type Policy = {
  id: string;
  name: string;
  revision: number;
  rules: Rules;
};
export type Report = {
  dataset: string;
  mode: string;
  transport: string;
  source: string;
  total: number;
  correct: number;
  groups: number;
  groupAccuracy: number;
  structured: number[];
  unsafe: number;
  duplicates: number;
  tokens: number;
  cost: number;
  languages: Record<string, number[]>;
  outcomes: Record<string, number[]>;
};
export class Failure extends Error {
  constructor(public status: number) {
    super(
      (
        {
          401: "Your session expired. Sign in again.",
          403: "You don’t have access to this action.",
          404: "This case is unavailable.",
          409: "This case changed. Review the latest details before continuing.",
          422: "Check the values and try again.",
          429: "Too many attempts. Try again in five minutes.",
        } as Record<number, string>
      )[status] ??
        "Unable to connect. Check the latest state before trying again.",
    );
  }
}
export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      "X-Relay": "browser",
      ...(path.startsWith("chat/")
        ? { "X-Chat-Scope": sessionStorage.getItem("chat-scope") ?? "" }
        : {}),
    },
    credentials: "same-origin",
    cache: "no-store",
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!res.ok) {
    if (
      path.startsWith("ops/") &&
      !["ops/login", "ops/session"].includes(path) &&
      res.status === 401
    )
      window.dispatchEvent(new Event("expired"));
    throw new Failure(res.status);
  }
  const obj: unknown = await res.json();
  if (!obj || typeof obj !== "object" || Array.isArray(obj))
    throw new Failure(502);
  return obj as T;
}
export function useData<T>(
  key: unknown[],
  path: string,
  interval = 5000,
  body?: unknown,
) {
  return useQuery<T>({
    queryKey: key,
    queryFn: ({ signal }) => api<T>(path, body, signal),
    retry: false,
    refetchInterval: interval || false,
    refetchOnReconnect: "always",
    refetchOnWindowFocus: "always",
    gcTime: 0,
  });
}
export const reason: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Customer unreachable",
  ADDRESS_ISSUE: "Address issue",
  FUTURE_DELIVERY_REQUESTED: "Future delivery",
  CUSTOMER_REFUSED: "Customer refused",
  COD_NOT_READY: "COD not ready",
};
export const langs: Record<string, string> = {
  en: "English",
  hi: "हिंदी",
  ta: "தமிழ்",
  hinglish: "Hinglish",
  unknown: "Unknown",
};
export const actions: Record<string, string> = {
  reattempt: "Re-attempt",
  address: "Address update",
  "payment-mode": "Switch to prepaid",
  rto: "Return to origin",
  "opt-out": "Opt-out",
};
export const title = (v?: string | null) =>
  v ? v.replaceAll("_", " ").replace(/^./, (s) => s.toUpperCase()) : "—";
export const stamp = (v?: string | null, short = false) =>
  v
    ? new Date(v).toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata",
        ...(short ? {} : { day: "numeric", month: "short" }),
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      })
    : "Not available";
export function duration(seconds: number | null) {
  if (seconds === null) return "N/A";
  if (seconds < 60) return "<1m";
  const min = Math.floor(seconds / 60);
  if (min < 60) return min + "m";
  if (min < 1440) return Math.floor(min / 60) + "h " + (min % 60) + "m";
  return Math.floor(min / 1440) + "d " + Math.floor((min % 1440) / 60) + "h";
}
export const age = (row: Case) =>
  duration((Date.now() - Date.parse(row.at)) / 1000);
export type Filters = Record<string, string | number>;
export function displayError(e: unknown) {
  return e instanceof Failure
    ? e.message
    : "Unable to connect. Check the latest state before trying again.";
}
