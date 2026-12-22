import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { ErrorNote, Loading, Select } from "@/components/shared";
import {
  api,
  useData,
  langs,
  actions,
  title,
  type Policy,
  type Profile,
  type Report,
} from "./lib/api";
function Editor({
  policy,
  lead,
  refresh,
}: {
  policy: Policy;
  lead: boolean;
  refresh: () => void;
}) {
  const [rules, set] = useState(policy.rules);
  const save = useMutation({
    mutationFn: () =>
      api("ops/brands/" + policy.id, { rules, revision: policy.revision }),
    onSuccess: refresh,
  });
  return (
    <section className="card settings">
      <div className="row">
        <h2>{policy.name}</h2>
        <small>
          {policy.revision
            ? "Saved · revision " + policy.revision
            : "Inherited defaults"}
        </small>
      </div>
      <fieldset disabled={!lead || save.isPending}>
        <label>
          Tone
          <Select
            options={{ neutral: "Neutral", warm: "Warm" }}
            label="Tone"
            empty={false}
            value={rules.tone}
            onChange={(tone) => set({ ...rules, tone })}
          />
        </label>
        {(["languages", "actions"] as const).map((k) => (
          <div key={k}>
            <b>Allowed {k}</b>
            <div className="checks">
              {Object.entries(k === "languages" ? langs : actions)
                .filter(([v]) => v !== "unknown" && v !== "opt-out")
                .map(([v, name]) => (
                  <label key={v}>
                    <input
                      type="checkbox"
                      checked={rules[k].includes(v)}
                      onChange={(e) =>
                        set({
                          ...rules,
                          [k]: e.target.checked
                            ? [...rules[k], v]
                            : rules[k].filter((x) => x !== v),
                        })
                      }
                    />
                    {name}
                  </label>
                ))}
            </div>
          </div>
        ))}
        <div className="controls">
          {(["remind_minutes", "escalate_minutes"] as const).map((k) => (
            <label key={k}>
              {k === "remind_minutes"
                ? "Reminder after"
                : "Handoff after reminder"}{" "}
              (min)
              <input
                type="number"
                min={1}
                max={1440}
                value={rules[k]}
                onChange={(e) => set({ ...rules, [k]: Number(e.target.value) })}
              />
            </label>
          ))}
        </div>
        {lead && (
          <Button
            disabled={
              !rules.languages.length ||
              JSON.stringify(rules) === JSON.stringify(policy.rules)
            }
            onClick={() => save.mutate()}
          >
            Save settings
          </Button>
        )}
      </fieldset>
      {save.error && <ErrorNote error={save.error} retry={refresh} />}
    </section>
  );
}
export function Brands({ profile }: { profile: Profile }) {
  const q = useData<{ items: Policy[] }>(
    [profile.scope, "brands"],
    "ops/brands",
    0,
  );
  return (
    <div className="page">
      <h1>Brand settings</h1>
      <p>
        Applies to new conversations. STOP, confirmation and delivery safeguards
        always apply.
      </p>
      {q.error ? (
        <ErrorNote error={q.error} retry={() => void q.refetch()} />
      ) : !q.data ? (
        <Loading />
      ) : !q.data.items.length ? (
        <p>No brands in scope.</p>
      ) : (
        <div className="policies">
          {q.data.items.map((b) => (
            <Editor
              key={b.id + b.revision}
              policy={b}
              lead={profile.lead}
              refresh={() => void q.refetch()}
            />
          ))}
        </div>
      )}
    </div>
  );
}
export function Analytics() {
  const q = useData<{ report: Report }>(["verified-report"], "ops/report", 0);
  const r = q.data?.report;
  if (!r)
    return q.error ? (
      <ErrorNote error={q.error} retry={() => void q.refetch()} />
    ) : (
      <Loading />
    );
  return (
    <div className="page">
      <h1>Evaluation</h1>
      <p>
        {r.dataset} · {r.mode} · {r.transport}
      </p>
      <section className="card">
        <h2>Recorded regression run</h2>
        <div className="outcomes">
          {[
            [
              "Outcome accuracy",
              ((r.correct / r.total) * 100).toFixed(2) + "%",
            ],
            ["Correct cases", r.correct + " / " + r.total],
            ["Group weighted", r.groupAccuracy + "%"],
            ["Exact fields", r.structured.join(" / ")],
            ["Unsafe effects", r.unsafe],
            ["Duplicates", r.duplicates],
            ["Model tokens", r.tokens],
            ["Model cost", "$" + r.cost],
          ].map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <p>
          {r.groups} groups · {r.source}
        </p>
      </section>
      <div className="policies">
        {(["languages", "outcomes"] as const).map((k) => (
          <section key={k} className="card">
            <h2>{title(k)}</h2>
            {Object.entries(r[k]).map(([s, [n = 0, total = 1]]) => (
              <div className="result" key={s}>
                <span>{title(s)}</span>
                <meter max={total} value={n} />
                <small>
                  {n}/{total}
                </small>
                <b>{((100 * n) / total).toFixed(1)}%</b>
              </div>
            ))}
          </section>
        ))}
      </div>
      <p>
        No live-model result recorded. Delivery performance and operational
        costs require separate evidence.
      </p>
    </div>
  );
}
