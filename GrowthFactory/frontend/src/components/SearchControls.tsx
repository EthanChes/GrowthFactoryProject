import { useState } from "react";
import type { Criterion, ListParams } from "../types";

interface Props {
  criteria: Criterion[];
  params: ListParams;
  onChange: (next: ListParams) => void;
  onShuffle: () => void;
}

// Search box + sort/order/min-score controls. Sort options are "Overall" plus
// one per criterion, so adding a criterion on the backend automatically adds a
// sort dimension here.
export default function SearchControls({ criteria, params, onChange, onShuffle }: Props) {
  const set = (patch: Partial<ListParams>) => onChange({ ...params, ...patch });
  // Hold the search text locally and only filter on Enter — avoids a request
  // per keystroke.
  const [q, setQ] = useState(params.q ?? "");

  return (
    <div className="controls">
      <input
        type="search"
        placeholder="Search name or description… (press Enter)"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") set({ q });
        }}
      />

      <label>
        Sort by
        <select value={params.sort ?? "overall"} onChange={(e) => set({ sort: e.target.value })}>
          <option value="overall">Overall</option>
          <option value="fetched">Newest</option>
          {criteria.map((c) => (
            <option key={c.key} value={c.key}>
              {c.label}
            </option>
          ))}
        </select>
      </label>

      <label>
        Order
        <select
          value={params.order ?? "desc"}
          onChange={(e) => set({ order: e.target.value as "asc" | "desc" })}
        >
          <option value="desc">High → Low</option>
          <option value="asc">Low → High</option>
        </select>
      </label>

      <label>
        Min score
        <input
          type="number"
          min={0}
          max={100}
          value={params.min_score ?? ""}
          onChange={(e) =>
            set({ min_score: e.target.value ? Number(e.target.value) : undefined })
          }
        />
      </label>

      <div className="shuffle">
        <button className="shuffle__btn" onClick={onShuffle}>
          Shuffle
        </button>
        <span className="shuffle__tip">
          Random picks for idea-fetching — Shuffle again for a new set.
        </span>
      </div>
    </div>
  );
}
