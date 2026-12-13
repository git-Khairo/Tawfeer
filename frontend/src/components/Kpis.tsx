import type { Frame, Profile, Totals } from "../types";
import { kwh, money, pct } from "../format";

function Kpi({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: string }) {
  return (
    <div className={`kpi ${tone ?? ""}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  );
}

export default function Kpis({ totals, frame, profile }: { totals: Totals | null; frame: Frame | null; profile: Profile | null }) {
  const t = totals && totals.steps > 0 ? totals : null;
  const days = t ? t.hours / 24 : 0;
  return (
    <div className="kpis">
      <Kpi label="Meter bill so far" value={t ? money(t.bill_cycle) : "—"} sub={t ? `${t.currency} · ${kwh(t.cycle_kwh)} this cycle` : undefined} tone="money" />
      <Kpi label="From the grid" value={t ? kwh(t.grid_kwh) : "—"} sub={t && days > 0 ? `${kwh(t.grid_kwh / days)} a day` : undefined} />
      <Kpi label="Sun used" value={pct(t?.solar_used_pct)} sub={t ? `${kwh(t.solar_wasted_kwh)} of sun wasted` : undefined} tone="sun" />
      <Kpi label="Important devices powered" value={pct(t?.important_served_pct, 1)}
           sub={t ? (t.unserved_important_kwh > 0 ? `${kwh(t.unserved_important_kwh)} missed` : "never cut") : undefined} />
      <Kpi label="Battery" value={frame ? pct(frame.soc * 100) : "—"}
           sub={t?.lowest_soc != null ? `lowest ${pct(t.lowest_soc * 100)} · ${kwh((profile?.battery_capacity_wh ?? 0) / 1000)}` : undefined} tone="batt" />
      <Kpi label="Grid hours" value={t ? `${t.grid_on_hours.toFixed(0)} h` : "—"}
           sub={t && t.hours > 0 ? `of ${t.hours.toFixed(0)} h (${((100 * t.grid_on_hours) / t.hours).toFixed(0)}%)` : undefined} />
    </div>
  );
}
