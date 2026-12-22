import { langs, reason, type Filters, type Profile } from "@/lib/api";
import { Select } from "./shared";
export function Cohort({
  profile,
  filters,
  set,
}: {
  profile: Profile;
  filters: Filters;
  set: (f: Filters) => void;
}) {
  return (
    <div className="filters">
      {Object.entries({
        brand: [
          "All brands",
          Object.fromEntries(profile.brands.map((x) => [x, x])),
        ],
        reason: ["All reasons", reason],
        language: ["All languages", langs],
      } as const).map(([k, [label, options]]) => (
        <Select
          key={k}
          label={label}
          options={options}
          value={String(filters[k] ?? "")}
          onChange={(n) => set({ ...filters, [k]: n })}
        />
      ))}
      <label>
        From
        <input
          type="date"
          value={filters.start ?? ""}
          onChange={(e) =>
            set({ ...filters, start: e.target.value || null } as Filters)
          }
        />
      </label>
      <label>
        To
        <input
          type="date"
          value={filters.end ?? ""}
          onChange={(e) =>
            set({ ...filters, end: e.target.value || null } as Filters)
          }
        />
      </label>
      <button className="link" onClick={() => set({})}>
        Reset filters
      </button>
    </div>
  );
}
