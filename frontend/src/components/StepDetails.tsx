import type { Frame, Profile, Totals } from "../types";
import { kwh, watts } from "../format";

function Row({ label, value, tone, strong }: { label: string; value: string; tone?: string; strong?: boolean }) {
  return (
    <tr className={strong ? "strong" : undefined}>
      <td>{tone && <i style={{ background: tone }} />}{label}</td>
      <td>{value}</td>
    </tr>
  );
}

/** Which price level the next kWh falls in, e.g. "600 / kWh (120 kWh left at this level)". */
function priceLevel(profile: Profile | null, cycleKwh: number): string {
  const tiers = profile?.tariff?.tiers ?? [];
  for (const tier of tiers) {
    if (tier.up_to_kwh == null || cycleKwh < tier.up_to_kwh)
      return `${tier.price_per_kwh.toLocaleString("en-US")} / kWh` + (tier.up_to_kwh == null ? "" : ` (${kwh(tier.up_to_kwh - cycleKwh)} left)`);
  }
  return "—";
}

const f1 = (v: number | undefined, d = 1) => (v == null ? "—" : v.toFixed(d));

/** Everything about the current 15 minutes: the energy flows, the sensor readings, the brain's command, the totals. */
export default function StepDetails({ frame, profile, totals }: { frame: Frame | null; profile: Profile | null; totals: Totals | null }) {
  if (!frame) return null;
  const f = frame, s = f.sensors, d = f.decision, t = totals;
  const sen = (k: string, fb: string) => profile?.circuit?.sensors?.[k] ?? fb;
  const home = f.solar_to_home_w + f.battery_to_home_w + f.grid_to_home_w;
  const minutes = profile?.step_minutes ?? 15;
  return (
    <section className="card details">
      <h2>This step in detail <span className="muted">({minutes} minutes, step {f.step} of {f.steps})</span></h2>
      <div className="details-grid">
        <table>
          <thead><tr><th colSpan={2}>Energy flows (average power)</th></tr></thead>
          <tbody>
            <Row label="Sun available" value={watts(f.solar_w)} tone="#F2A516" strong />
            <Row label="  → home" value={watts(f.solar_to_home_w)} />
            <Row label="  → battery" value={watts(f.solar_to_battery_w)} />
            <Row label="  unused (battery full)" value={watts(f.solar_wasted_w)} />
            <Row label="Battery → home" value={watts(f.battery_to_home_w)} tone="#2E9E6B" />
            <Row label="Grid → home" value={watts(f.grid_to_home_w)} tone="#4D7EA8" />
            <Row label="Grid → battery" value={watts(f.grid_to_battery_w)} />
            <Row label="Charger loss" value={watts(f.grid_loss_w)} />
            <Row label="Grid on the meter" value={watts(f.grid_w)} strong />
            <Row label="Home used" value={watts(home)} tone="#0A423C" strong />
            <Row label="  important devices" value={watts(f.important_w)} />
            <Row label="  flexible devices" value={`${watts(f.flexible_w)} of ${watts(f.flexible_requested_w)}`} />
            <Row label="Missing (important / flexible)" value={`${watts(f.unserved_important_w)} / ${watts(f.unserved_flexible_w)}`} />
          </tbody>
        </table>
        <table>
          <thead><tr><th colSpan={2}>Sensors (what the ESP32 reads)</th></tr></thead>
          <tbody>
            <Row label={sen("pv", "PV")} value={s ? `${f1(s.pv_v)} V · ${f1(s.pv_a, 2)} A` : "—"} />
            <Row label={sen("battery", "Battery")} value={s ? `${f1(s.battery_v, 2)} V · ${f1(s.battery_a, 2)} A` : "—"} />
            <Row label={sen("temp", "Battery temperature")} value={s ? `${f1(s.battery_temp_c)} °C` : "—"} />
            <Row label={sen("grid", "Grid")} value={s ? `${f1(s.grid_v, 0)} V · ${f1(s.grid_a, 2)} A` : "—"} />
            <Row label={sen("load", "Load")} value={s ? `${f1(s.load_v)} V · ${f1(s.load_a, 2)} A` : "—"} />
            <Row label={sen("light", "Light")} value={s ? `${Math.round(s.lux).toLocaleString("en-US")} lux` : "—"} />
            <Row label="Air temperature (weather)" value={s ? `${f1(s.air_temp_c)} °C` : `${f1(f.temp_c)} °C`} />
            <Row label="Battery level" value={`${(f.soc * 100).toFixed(1)}%`} strong />
          </tbody>
          <thead><tr><th colSpan={2}>The brain's command</th></tr></thead>
          <tbody>
            <Row label="Charge from the grid" value={watts(d?.grid_charge_w ?? 0)} />
            <Row label="Home when the grid is on" value={d?.use_grid_for_loads ? "from the grid" : "from sun + battery"} />
            <Row label="Flexible jobs to run" value={d?.run_jobs?.length ? d.run_jobs.map((j) => j.split("@")[0].replace(/_/g, " ")).join(", ") : "none"} />
          </tbody>
        </table>
        {t && (
          <table>
            <thead><tr><th colSpan={2}>So far in this run ({(t.hours / 24).toFixed(1)} days)</th></tr></thead>
            <tbody>
              <Row label="Sun produced" value={kwh(t.solar_kwh)} tone="#F2A516" />
              <Row label="  used" value={kwh(t.solar_used_kwh)} />
              <Row label="  wasted" value={kwh(t.solar_wasted_kwh)} />
              <Row label="Battery → home" value={kwh(t.battery_to_home_kwh)} tone="#2E9E6B" />
              <Row label="Grid (meter)" value={kwh(t.grid_kwh)} tone="#4D7EA8" strong />
              <Row label="  of it to charge the battery" value={kwh(t.grid_to_battery_kwh)} />
              <Row label="Home used" value={kwh(t.home_kwh)} tone="#0A423C" />
              <Row label="Important energy missed" value={kwh(t.unserved_important_kwh)} />
              <Row label="Flexible energy not given" value={kwh(t.unserved_flexible_kwh)} />
              <Row label="Lowest battery" value={t.lowest_soc == null ? "—" : `${(t.lowest_soc * 100).toFixed(0)}%`} />
              <Row label={`Bill this cycle (${t.currency})`} value={Math.round(t.bill_cycle).toLocaleString("en-US")} strong />
              <Row label="Price level now" value={priceLevel(profile, t.cycle_kwh)} />
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
