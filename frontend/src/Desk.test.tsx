import { render, screen, cleanup, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, vi, expect, it } from "vitest";
import { App } from "./Shell";
import { Transcript } from "./Cases";
import { duration, api } from "./lib/api";
import { Badge } from "./components/shared";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function mount() {
  render(
    <MemoryRouter initialEntries={["/ops"]}>
      <QueryClientProvider client={new QueryClient()}>
        <App />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}
it("gates the application on the session", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({ error: "secret-value" }, { status: 401 }),
    ),
  );
  mount();
  expect(await screen.findByText("Operator sign in")).toBeVisible();
  expect(screen.queryByText("Operations overview")).toBeNull();
  expect(screen.queryByText("secret-value")).toBeNull();
  fireEvent.change(screen.getByLabelText("Username"), {
    target: { value: "operator" },
  });
  fireEvent.change(screen.getByLabelText("Passphrase"), {
    target: { value: "untrusted" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText(/Check your username/)).toBeVisible();
});
it("renders multilingual turns without interpreting html", () => {
  render(
    <Transcript
      language="ta"
      messages={[
        {
          role: "bot",
          text: "காலை",
          sequence: 1,
          template: null,
          at: "2026-01-01T02:30Z",
        },
        {
          role: "customer",
          text: "<script>test</script>",
          sequence: 2,
          template: null,
          at: "2026-01-01T02:31Z",
        },
      ]}
    />,
  );
  expect(screen.getByText("காலை")).toHaveAttribute("lang", "ta");
  expect(screen.getByText("<script>test</script>")).toBeVisible();
  expect(screen.getByText("08:00")).toBeVisible();
});
it("distinguishes unverified states and absent durations", () => {
  render(<Badge value="manual_review" />);
  expect(screen.getByText("Manual review")).toHaveClass("warn");
  expect(duration(null)).toBe("N/A");
  expect(duration(3900)).toBe("1h 5m");
});
it("keeps exact lookup values in the request body and masks errors", async () => {
  const fake = vi.fn<(path: string, params: RequestInit) => Promise<Response>>(
    async () => Response.json({ private: "untrusted" }, { status: 409 }),
  );
  vi.stubGlobal("fetch", fake);
  await expect(api("ops/cases", { search: "canary" })).rejects.toThrow(
    /case changed/,
  );
  expect(fake.mock.calls[0]?.[0]).toBe("/api/ops/cases");
  expect(fake.mock.calls[0]?.[1].body).toContain("canary");
});
