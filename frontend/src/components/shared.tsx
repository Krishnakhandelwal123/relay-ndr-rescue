import { useEffect, useRef, type ReactNode } from "react";
import {
  X,
  AlertCircle,
  Inbox,
  RotateCw,
  CheckCircle2,
  Clock3,
  CircleDashed,
} from "lucide-react";
import { title, displayError } from "@/lib/api";
export function Logo() {
  return (
    <div className="logo">
      <svg
        aria-hidden="true"
        width="31"
        height="31"
        viewBox="0 0 24 24"
        fill="none"
        strokeWidth="3.5"
      >
        <path d="M3 15V3H15" stroke="currentColor" />
        <path d="M9 21H21V9" stroke="#65e8cf" />
      </svg>
      Relay
    </div>
  );
}
export function Loading() {
  return (
    <div aria-label="Loading" role="status" className="loading">
      <i />
      <i />
      <i />
    </div>
  );
}
export function ErrorNote({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  return (
    <div role="alert" className="error">
      <AlertCircle />
      {displayError(error)}
      {retry && (
        <button className="link" onClick={retry}>
          <RotateCw />
          Retry
        </button>
      )}
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Inbox />
      {children}
    </div>
  );
}
export function Modal({
  label,
  close,
  children,
}: {
  label: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    el?.showModal();
    return () => el?.close();
  }, []);
  return (
    <dialog ref={ref} aria-label={label} onCancel={close}>
      <div className="row">
        <h2>{label}</h2>
        <button aria-label="Close" className="icon" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function Badge({ value }: { value?: string | null }) {
  if (!value) return <span className="muted">—</span>;
  const tone = ["resolved", "verified", "Healthy"].includes(value)
    ? "ok"
    : [
          "manual_review",
          "escalated",
          "verification_required",
          "Throttled",
        ].includes(value)
      ? "warn"
      : ["opted_out", "rejected", "Degraded"].includes(value)
        ? "bad"
        : "neutral";
  const Icon =
    tone === "ok"
      ? CheckCircle2
      : tone === "warn"
        ? Clock3
        : tone === "bad"
          ? AlertCircle
          : CircleDashed;
  return (
    <span className={"badge " + tone}>
      <Icon />
      {title(value)}
    </span>
  );
}
export function Select({
  label,
  options,
  value,
  onChange,
  empty = true,
}: {
  label: string;
  options: Record<string, string>;
  value: string;
  onChange: (s: string) => void;
  empty?: boolean;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {empty && <option value="">{label}</option>}
      {Object.entries(options).map(([k, v]) => (
        <option key={k} value={k}>
          {v}
        </option>
      ))}
    </select>
  );
}
