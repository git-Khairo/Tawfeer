import type { Summary } from "../types";
import { money, pretty } from "../format";

const ROWS: [string, string, (v: number) => string][] = [
  ["grid_kwh", "Energy from the grid", (v) => `${v.toFixed(1)} kWh`],
  ["bill_for_period_syp", "Fair bill share for these days", (v) => money(v)],
  ["bill_per_cycle_syp", "Same pace for a 2-month bill", (v) => money(v)],
  ["solar_utilization_pct", "Sun used", (v) => `${v.toFixed(1)}%`],
  ["solar_wasted_kwh", "Sun wasted", (v) => `${v.toFixed(1)} kWh`],
  ["important_uptime_pct", "Important devices powered", (v) => `${v.toFixed(1)}%`],
  ["flexible_jobs_completed", "Flexible jobs finished", (v) => `${v}`],
  ["flexible_avg_moved_h", "Flexible jobs moved (avg)", (v) => `${v.toFixed(1)} h`],
  ["battery_min_soc_pct", "Lowest battery", (v) => `${v.toFixed(0)}%`],
  ["battery_cycles", "Battery cycles", (v) => v.toFixed(2)],
];

export default function SummaryCard({ summary }: { summary: Summary }) {
  return (
    <section className="card summary">
      <h2>Run finished · {pretty(String(summary.scenario))} · {pretty(String(summary.controller))}</h2>
      <p className="hint">
        {String(summary.start)}, {String(summary.days)} days, seed {String(summary.seed)}. These numbers come from the same
        engine as the batch runs (<code>python -m simulator.run</code>), so the live run and the report agree exactly.
        The fair bill share spreads the cheap first 300 kWh over the whole 2-month cycle; the live meter bill above
        counts from the first kWh of a new cycle, so it is lower for short runs.
      </p>
      <div className="summary-grid">
        {ROWS.filter(([k]) => typeof summary[k] === "number").map(([k, label, fmt]) => (
          <div key={k}>
            <div className="kpi-label">{label}</div>
            <div className="summary-value">
              {fmt(summary[k] as number)}
              {k.includes("syp") ? <span className="unit"> {String(summary.currency)}</span> : null}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
