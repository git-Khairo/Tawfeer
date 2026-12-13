import { useEffect, useState } from "react";
import type { Controls, ControlsPatch, Frame, Profile } from "../types";
import { setControls } from "../useLive";

function Slider({ label, value, min, max, step = 1, unit = "%", onCommit, hint }: {
  label: string; value: number; min: number; max: number; step?: number; unit?: string; onCommit: (v: number) => void; hint?: string;
}) {
  const [v, setV] = useState(value);
  const [dragging, setDragging] = useState(false);
  useEffect(() => { if (!dragging) setV(value); }, [value, dragging]);
  const commit = () => { setDragging(false); if (v !== value) onCommit(v); };
  return (
    <div className="slider">
      <div className="slider-head"><span>{label}</span><b>{v}{unit}</b></div>
      <input type="range" min={min} max={max} step={step} value={v}
             onChange={(e) => { setDragging(true); setV(Number(e.target.value)); }}
             onPointerUp={commit} onKeyUp={commit} onBlur={() => dragging && commit()} />
      {hint && <div className="hint">{hint}</div>}
    </div>
  );
}

function Seg<T extends string>({ value, options, onChange }: { value: T; options: { v: T; label: string; hint?: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="seg3 wide">
      {options.map((o) => (
        <button key={o.v} title={o.hint} className={value === o.v ? `on ${o.v}` : ""} onClick={() => onChange(o.v)}>{o.label}</button>
      ))}
    </div>
  );
}

function Toggle({ label, on, onChange, hint }: { label: string; on: boolean; onChange: (v: boolean) => void; hint?: string }) {
  return (
    <button className={on ? "toggle on" : "toggle off"} onClick={() => onChange(!on)} title={hint}>
      <span className="knob" />{label}<b>{on ? "ON" : "OFF"}</b>
    </button>
  );
}

/** Everything the person can change during a run: the world (what-if), the breakers, the battery and the brain. */
export default function ControlPanel({ controls, profile, frame }: { controls: Controls | null; profile: Profile | null; frame: Frame | null }) {
  const [error, setError] = useState<string | null>(null);
  const [soc, setSoc] = useState(50);
  const [chargeW, setChargeW] = useState("");
  useEffect(() => { if (frame) setSoc(Math.round(frame.soc * 100)); }, [frame == null]); // eslint-disable-line react-hooks/exhaustive-deps
  const c = controls;
  const send = (patch: ControlsPatch) => { setError(null); setControls(patch).catch((e) => setError(e.message)); };
  if (!c) return null;
  const changes = Object.keys(c.devices).length + (c.grid !== "auto" ? 1 : 0) + (c.sun_pct !== 100 ? 1 : 0) + (c.load_pct !== 100 ? 1 : 0) +
    (c.pv_breaker ? 0 : 1) + (c.battery_breaker ? 0 : 1) + (c.grid_breaker ? 0 : 1) +
    (c.brain.grid_charge !== "auto" ? 1 : 0) + (c.brain.home_supply !== "auto" ? 1 : 0);
  const minPct = Math.round((profile?.battery_min_soc ?? 0) * 100);
  const maxCharge = profile?.grid_charger_max_w ?? 0;

  return (
    <section className="card panel">
      <div className="panel-head">
        <h2>Control panel</h2>
        {changes > 0 && <span className="pill paused">{changes} change{changes > 1 ? "s" : ""}</span>}
        <button className="link" onClick={() => send({ reset: true })} disabled={changes === 0}>Reset all</button>
      </div>

      <h3>What if… (the world)</h3>
      <Slider label="Sun strength" value={c.sun_pct} min={0} max={200} step={5} onCommit={(v) => send({ sun_pct: v })}
              hint="100% = the real weather of that day. Lower = clouds or dust, 0% = night." />
      <div className="field-label">Government electricity</div>
      <Seg value={c.grid} onChange={(v) => send({ grid: v })} options={[
        { v: "auto", label: "Rationing", hint: "the normal on/off pattern" },
        { v: "on", label: "Force ON", hint: "electricity comes now and stays" },
        { v: "off", label: "Cut now", hint: "a power cut starts now and lasts until you change it" },
      ]} />
      <Slider label="Family's use of important devices" value={c.load_pct} min={0} max={300} step={10}
              onCommit={(v) => send({ load_pct: v })} hint="Scales every important device on its usual hours." />

      <h3>Breakers</h3>
      <div className="toggles">
        <Toggle label="Solar panels" on={c.pv_breaker} onChange={(v) => send({ pv_breaker: v })} hint="Disconnect the panels" />
        <Toggle label="Battery" on={c.battery_breaker} onChange={(v) => send({ battery_breaker: v })} hint="Disconnect the battery" />
        <Toggle label="Grid" on={c.grid_breaker} onChange={(v) => send({ grid_breaker: v })} hint="The home's own grid breaker" />
      </div>

      <h3>Battery</h3>
      <div className="row-inline">
        <input type="range" min={minPct} max={100} value={Math.max(minPct, soc)} onChange={(e) => setSoc(Number(e.target.value))} />
        <b className="num">{Math.max(minPct, soc)}%</b>
        <button className="small" onClick={() => send({ battery_pct: Math.max(minPct, soc) })}>Set now</button>
      </div>
      <div className="hint">Puts the battery at this level once (lowest allowed: {minPct}%).</div>

      <h3>Override the brain</h3>
      <div className="field-label">Charging the battery from the grid</div>
      <Seg value={c.brain.grid_charge} onChange={(v) => send({ brain_grid_charge: v })} options={[
        { v: "auto", label: "Brain decides" },
        { v: "force", label: "Always", hint: "charge whenever the grid is on" },
        { v: "never", label: "Never" },
      ]} />
      {c.brain.grid_charge === "force" && (
        <div className="row-inline">
          <input type="number" min={0} max={maxCharge} placeholder={`${maxCharge}`} value={chargeW}
                 onChange={(e) => setChargeW(e.target.value)} className="num-input" />
          <span className="hint">W (max {maxCharge})</span>
          <button className="small" onClick={() => send({ brain_grid_charge_w: Number(chargeW || maxCharge) })}>Apply</button>
        </div>
      )}
      <div className="field-label">When the grid is on, run the home from</div>
      <Seg value={c.brain.home_supply} onChange={(v) => send({ brain_home_supply: v })} options={[
        { v: "auto", label: "Brain decides" },
        { v: "grid", label: "The grid" },
        { v: "battery", label: "Sun + battery" },
      ]} />
      {error && <div className="error">{error}</div>}
    </section>
  );
}
