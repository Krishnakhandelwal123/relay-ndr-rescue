import { useState } from "react";
import { Link } from "react-router";
import {
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
} from "recharts";
import {
  Package,
  MessagesSquare,
  UserRoundCheck,
  ShieldCheck,
  ChevronRight,
  SlidersHorizontal,
  CalendarDays,
  RefreshCw,
  Headset,
  Clock3,
  ScanSearch,
  Info,
  ArrowUpRight,
} from "lucide-react";
import {
  duration,
  reason,
  stamp,
  useData,
  type Filters,
  type Metrics,
  type Profile,
} from "@/lib/api";
import { ErrorNote, Loading, Modal, Empty } from "@/components/shared";
import { Cohort } from "@/components/Cohort";
const colors = ["#008477", "#4976c6", "#df913a", "#916ec6", "#d76474"];

function dayKey(offset: number) {
  const d = new Date(Date.now() + 19800000 - offset * 86400000);
  return d.toISOString().slice(0, 10);
}
export default function Overview({ profile }: { profile: Profile }) {
  const [filters, set] = useState<Filters>({}),
    [expanded, show] = useState(false),
    [info, toggle] = useState(false);
  const q = useData<Metrics>(
    [profile.scope, "metrics", filters],
    "ops/overview",
    30000,
    filters,
  );
  const d = q.data;
  const params = new URLSearchParams(
    Object.entries(filters)
      .filter(([, v]) => v)
      .map(([k, v]) => [k, String(v)]),
  ).toString();
  const categories = Object.entries(d?.reasons ?? {})
    .sort((a, b) => b[1] - a[1])
    .map(([name, n], i) => ({
      name: reason[name] ?? name,
      n,
      fill: colors[i % 5],
    }));
  return (
    <div className="page">
      <div className="row intro">
        <div>
          <h1>Operations overview</h1>
          <p>
            {profile.mode} workspace <span className="sep">/</span>{" "}
            {d ? "Updated " + stamp(d.updated, true) + " IST" : "Updating"}
          </p>
        </div>
        <div className="controls">
          <label className="range">
            <CalendarDays />
            <select
              aria-label="Intake period"
              value={
                !filters.start && !filters.end
                  ? ""
                  : filters.end === dayKey(0)
                    ? ({
                        [dayKey(6)]: "7",
                        [dayKey(29)]: "30",
                        [dayKey(0)]: "1",
                      }[filters.start!] ?? "custom")
                    : "custom"
              }
              onChange={(e) => {
                const n = Number(e.target.value);
                const f = { ...filters };
                delete f.start;
                delete f.end;
                set(n ? { ...f, start: dayKey(n - 1), end: dayKey(0) } : f);
              }}
            >
              <option value="">All dates</option>
              <option value="1">Today</option>
              <option value="7">Last 7 days</option>
              <option value="30">Last 30 days</option>
              <option disabled value="custom">
                Custom dates
              </option>
            </select>
          </label>
          <button
            className="outline"
            aria-expanded={expanded}
            onClick={() => show(!expanded)}
          >
            <SlidersHorizontal /> Filters{params ? " •" : ""}
          </button>
          <button
            className="outline icon"
            aria-label="Refresh dashboard"
            onClick={() => void q.refetch()}
          >
            <RefreshCw className={q.isFetching ? "spin" : ""} />
          </button>
        </div>
      </div>
      {expanded && <Cohort profile={profile} filters={filters} set={set} />}
      {q.error && <ErrorNote error={q.error} retry={() => void q.refetch()} />}
      {!d && !q.error && <Loading />}
      {d && (
        <>
          <div className="kpis">
            {(
              [
                [
                  "NDR events",
                  d.events,
                  Package,
                  d.shipments + " distinct shipments",
                ],
                [
                  "Customers contacted",
                  d.contacted,
                  MessagesSquare,
                  d.opened + " shipments with openings",
                ],
                [
                  "Response rate",
                  d.opened
                    ? ((100 * d.answered) / d.opened).toFixed(1) + "%"
                    : "N/A",
                  UserRoundCheck,
                  d.answered + " of " + d.opened + " shipments",
                ],
                [
                  "Verified actions",
                  d.verified,
                  ShieldCheck,
                  d.resolved + " resolved conversations",
                ],
              ] as const
            ).map(([label, value, Icon, note], i) => (
              <button
                key={label}
                className="card kpi"
                onClick={() => toggle(true)}
              >
                <div>
                  <span className={"tile t" + i}>
                    <Icon />
                  </span>
                  {label}
                </div>
                <strong>{value.toLocaleString("en-IN")}</strong>
                <small>{note}</small>
              </button>
            ))}
          </div>
          <div className="charts">
            <section className="card">
              <div className="row">
                <h2>NDR volume</h2>
                <span className="muted">
                  <i className="dot" /> Daily events
                </span>
              </div>
              {d.daily.length ? (
                <>
                  <div className="plot">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart
                        data={d.daily}
                        margin={{ right: 13, left: -24, top: 10, bottom: 0 }}
                      >
                        <defs>
                          <linearGradient
                            id="volume"
                            x1="0"
                            x2="0"
                            y1="0"
                            y2="1"
                          >
                            <stop
                              offset="0%"
                              stopColor="#10ab94"
                              stopOpacity={0.25}
                            />
                            <stop
                              offset="100%"
                              stopColor="#10ab94"
                              stopOpacity={0.02}
                            />
                          </linearGradient>
                        </defs>
                        <CartesianGrid
                          vertical={false}
                          stroke="var(--border)"
                          strokeDasharray="4 4"
                        />
                        <XAxis
                          dataKey="day"
                          tickFormatter={(v) =>
                            new Date(v + "T12:00:00").toLocaleDateString(
                              "en-GB",
                              { day: "2-digit", month: "short" },
                            )
                          }
                          axisLine={false}
                          tickLine={false}
                          tickMargin={9}
                          minTickGap={15}
                        />
                        <YAxis
                          allowDecimals={false}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip
                          contentStyle={{
                            background: "var(--card)",
                            borderColor: "var(--border)",
                            borderRadius: 8,
                          }}
                        />
                        <Area
                          dataKey="count"
                          name="NDR events"
                          type="linear"
                          stroke="var(--primary)"
                          strokeWidth={2.5}
                          dot={{ r: 3, fill: "var(--card)", strokeWidth: 2 }}
                          fill="url(#volume)"
                          isAnimationActive={false}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                  <details className="notes">
                    <summary>View daily counts</summary>
                    {d.daily.map((x) => (
                      <div key={x.day} className="row">
                        {x.day}
                        <b>{x.count}</b>
                      </div>
                    ))}
                  </details>
                </>
              ) : (
                <Empty>No events in this period</Empty>
              )}
            </section>
            <section className="card">
              <div className="row">
                <h2>Failure reasons</h2>
                <Link
                  to={"/ops/shipments?" + params}
                  aria-label="See shipments"
                >
                  <ArrowUpRight />
                </Link>
              </div>
              {categories.length ? (
                <div className="breakdown">
                  <div className="donut">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={categories}
                          dataKey="n"
                          innerRadius="73%"
                          outerRadius="98%"
                          stroke="var(--card)"
                          strokeWidth={3}
                          startAngle={90}
                          endAngle={-270}
                          isAnimationActive={false}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                    <div>
                      <strong>{d.events}</strong>
                      <small>Events</small>
                    </div>
                  </div>
                  <div className="legend">
                    {categories.map((x) => (
                      <div key={x.name}>
                        <i style={{ background: x.fill }} />
                        {x.name}
                        <b>{x.n}</b>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <Empty>No reasons recorded</Empty>
              )}
            </section>
          </div>
          <section className="card attention">
            <h2>Needs attention</h2>
            <div>
              {(
                [
                  [
                    "Pending escalations",
                    d.escalations,
                    Headset,
                    "escalations",
                  ],
                  ["Uncertain writes", d.uncertain, ScanSearch, "uncertain"],
                  ["Overdue outreach", d.late, Clock3, "late"],
                ] as const
              ).map(([label, n, Icon, view]) => (
                <Link
                  key={label}
                  to={
                    "/ops/" +
                    (view === "uncertain" ? "reconciliation" : "shipments") +
                    "?view=" +
                    view +
                    "&" +
                    params
                  }
                >
                  <Icon />
                  {label}
                  <strong>{n}</strong>
                  <ChevronRight />
                </Link>
              ))}
            </div>
          </section>
          <section className="card">
            <div className="row">
              <h2>Recovery outcomes</h2>
              <button className="link" onClick={() => toggle(true)}>
                <Info /> Definitions
              </button>
            </div>
            <div className="outcomes">
              {[
                ["Median resolution", duration(d.median)],
                ["P90 resolution", duration(d.p90)],
                ...[
                  "Delivered shipments",
                  "Rescue percentage",
                  "RTO rate",
                  "Re-attempt success",
                  "Cost per rescue",
                ].map((x) => [x, "Not available"]),
              ].map(([k, v]) => (
                <div key={k}>
                  <small>{k}</small>
                  <b>{v}</b>
                </div>
              ))}
            </div>
            <p>
              Based on {d.measured} timed resolutions. Final delivery, completed
              return, attempt results and cost data are unavailable.
            </p>
          </section>
          {info && (
            <Modal label="Metric definitions" close={() => toggle(false)}>
              <p>
                Intake uses the failure time in IST. Each NDR is counted once.
                Openings are accepted into the in-app inbox. Customer receipt is
                unknown.
              </p>
              <p>
                Contact counts distinct customers. Response counts shipments
                with inbound messages divided by shipments with an opening.
              </p>
              <p>
                Resolved conversations reached verified resolution. Verified
                recovery actions include rescheduling, address and prepaid
                updates. Returns and opt-outs are excluded.
              </p>
              <p>
                Timings measure the first selected failure to first verified
                decision per shipment. Unanswered cases have no duration.
                Outreach is overdue after 30 minutes without an opening for
                eligible open cases.
              </p>
              <p>
                Only a delivery feed can establish rescue. Scheduling alone
                leaves delivery unconfirmed.
              </p>
            </Modal>
          )}
        </>
      )}
    </div>
  );
}
