export type Probe = "live" | "ready";
export type Health = "ok" | "unavailable";
export async function getHealth(
  probe: Probe,
  signal: AbortSignal,
): Promise<Health> {
  const response = await fetch("/health/" + probe, {
    cache: "no-store",
    credentials: "omit",
    signal: AbortSignal.any([signal, AbortSignal.timeout(6000)]),
  });
  const result: unknown = await response.json();
  if (result && typeof result === "object" && "status" in result) {
    if (response.status === 200 && result.status === "ok") return "ok";
    if (
      probe === "ready" &&
      response.status === 503 &&
      result.status === "unavailable"
    )
      return "unavailable";
  }
  throw new Error("Health check failed");
}
