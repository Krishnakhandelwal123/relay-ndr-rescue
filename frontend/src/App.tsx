import { Component, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, Route, Routes } from "react-router";
import { CheckCircle2, CircleAlert, RefreshCw } from "lucide-react";
import { getHealth, type Probe } from "@/lib/health";
import { Button } from "@/components/ui/button";

export class ErrorBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <main className="p-6" role="alert">
        Relay could not load. <a href="/">Reload</a>
      </main>
    ) : (
      this.props.children
    );
  }
}

function ServiceRow({ probe, label }: { probe: Probe; label: string }) {
  const { data, isError, isFetching, refetch } = useQuery({
    queryKey: ["health", probe],
    queryFn: ({ signal }) => getHealth(probe, signal),
    retry: false,
  });
  const message = isFetching
    ? "Checking…"
    : isError
      ? "Unable to connect"
      : data === "ok"
        ? "Available"
        : "Not ready";
  return (
    <li className="flex flex-wrap items-center gap-3 py-5">
      <div className="mr-auto">
        <h2 className="font-semibold">{label}</h2>
        <div
          role="status"
          className="flex items-center gap-2 text-sm text-muted-foreground"
        >
          {!isFetching &&
            (data === "ok" && !isError ? (
              <CheckCircle2 aria-hidden size={16} className="text-success" />
            ) : (
              <CircleAlert aria-hidden size={16} className="text-warning" />
            ))}
          {message}
        </div>
      </div>
      <Button
        variant="outline"
        aria-label={"Check " + label}
        disabled={isFetching}
        onClick={() => void refetch()}
      >
        <RefreshCw aria-hidden size={16} />
        Check
      </Button>
    </li>
  );
}

export function Status() {
  return (
    <>
      <header className="bg-[#10243B] text-white">
        <div className="mx-auto flex h-16 max-w-3xl items-center gap-3 px-5">
          <svg
            aria-hidden="true"
            width="26"
            height="26"
            viewBox="0 0 24 24"
            fill="none"
            strokeWidth="3"
          >
            <path d="M4 15V4H15" stroke="white" />
            <path d="M9 20H20V9" stroke="#65E8CF" />
          </svg>
          <Link className="text-xl font-semibold" to="/">
            Relay
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-5 py-12">
        <Routes>
          <Route
            path="/"
            element={
              <>
                <h1 className="text-[26px] font-semibold">Service status</h1>
                <p className="mt-2 text-muted-foreground">
                  Check the API and its connection to PostgreSQL.
                </p>
                <ul className="mt-6 divide-y divide-border rounded-[10px] border border-border bg-card px-5">
                  <ServiceRow label="API" probe="live" />
                  <ServiceRow label="Database" probe="ready" />
                </ul>
              </>
            }
          />
          <Route
            path="*"
            element={
              <>
                <h1>Page unavailable</h1>
                <Link to="/" className="underline">
                  Return to service status
                </Link>
              </>
            }
          />
        </Routes>
      </main>
    </>
  );
}
