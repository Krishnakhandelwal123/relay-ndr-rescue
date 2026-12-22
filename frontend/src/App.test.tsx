import { render, screen, cleanup, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { expect, it, afterEach, vi } from "vitest";
import { Status as App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function show() {
  render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient()}>
        <App />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}
it("distinguishes API liveness and unready database", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      url === "/health/live"
        ? Response.json({ status: "ok" })
        : Response.json({ status: "unavailable" }, { status: 503 }),
    ),
  );
  show();
  expect(screen.getAllByText("Checking…")).toHaveLength(2);
  expect(await screen.findByText("Available")).toBeVisible();
  expect(await screen.findByText("Not ready")).toBeVisible();
});
it("does not show raw failures", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("private")));
  show();
  await waitFor(() => {
    expect(screen.getAllByText("Unable to connect")).toHaveLength(2);
  });
  expect(screen.queryByText(/private/)).toBeNull();
});
