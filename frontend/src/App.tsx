import { useState } from "react";
import { setControls, useLive } from "./useLive";
import House from "./components/House";
import Circuit from "./components/Circuit";
import Controls from "./components/Controls";
import ControlPanel from "./components/ControlPanel";
import DeviceSwitches from "./components/DeviceSwitches";
import Kpis from "./components/Kpis";
import DayChart, { ChartLegend } from "./components/DayChart";
import Decisions from "./components/Decisions";
import StepDetails from "./components/StepDetails";
import SummaryCard from "./components/SummaryCard";
import { clock, dateLabel, pretty } from "./format";
import type { Controls as ControlsT, Mode } from "./types";

const STATUS: Record<string, string> = {
  idle: "No run yet",
  starting: "Starting…",
  running: "Running",
  paused: "Paused",
  finished: "Finished",
  stopped: "Stopped",
};

/** Short chips for every control that differs from normal, shown above the picture. */
function overrideChips(c: ControlsT | null): string[] {
  if (!c) return [];
  const out: string[] = [];
  if (c.sun_pct !== 100) out.push(`Sun ${c.sun_pct}%`);
  if (c.grid === "on") out.push("Grid forced ON");
  if (c.grid === "off") out.push("Power cut forced");
  if (c.load_pct !== 100) out.push(`Family use ${c.load_pct}%`);
  if (!c.pv_breaker) out.push("Panels disconnected");
  if (!c.battery_breaker) out.push("Battery disconnected");
  if (!c.grid_breaker) out.push("Grid breaker open");
  if (c.brain.grid_charge === "force") out.push("Grid charging forced");
  if (c.brain.grid_charge === "never") out.push("No grid charging");
  if (c.brain.home_supply !== "auto") out.push(c.brain.home_supply === "grid" ? "Home on grid" : "Home on sun + battery");
  for (const [name, sw] of Object.entries(c.devices))
    out.push(`${pretty(name)}${sw.mode !== "auto" ? " " + sw.mode.toUpperCase() : ""}${sw.power_w != null ? ` ${sw.power_w} W` : ""}`);
  return out;
}

export default function App() {
  const live = useLive();
  const { run, profile, totals, history: frames, decisions, controls } = live;
  const [view, setViewState] = useState<"house" | "circuit">(location.hash === "#circuit" ? "circuit" : "house");
  const setView = (v: "house" | "circuit") => {
    setViewState(v);
    history.replaceState(null, "", v === "circuit" ? "#circuit" : "#");
  };
  const frame = frames.length ? frames[frames.length - 1] : null;
  const progress = run?.steps ? Math.min(1, run.step / run.steps) : 0;
  const chips = overrideChips(controls);
  const onSwitch = (name: string, mode: Mode) => setControls({ devices: { [name]: { mode } } }).catch(() => undefined);
  const onBreakers = (patch: { pv_breaker?: boolean; battery_breaker?: boolean; grid_breaker?: boolean }) =>
    setControls(patch).catch(() => undefined);

  return (
    <div className="app">
      <header>
        <img src="/tawfeer-symbol.svg" alt="" className="logo" />
        <div>
          <h1>Tawfeer <span className="ar">توفير</span></h1>
          <div className="sub">Live home simulation · the brain runs on the backend, exactly as it will with the real ESP32</div>
        </div>
        <div className="status">
          <span className={live.connected ? "dot ok" : "dot"} />
          {live.connected ? "Backend connected" : "Backend not reachable"}
          {run && <span className={`pill ${run.status}`}>{STATUS[run.status] ?? run.status}</span>}
        </div>
      </header>

      <main>
        <aside>
          <Controls run={run} />
          <Decisions items={decisions} />
        </aside>

        <div className="content">
          <section className="card scene">
            <div className="scene-head">
              <div>
                <div className="clock">{frame ? clock(frame.time) : "--:--"}</div>
                <div className="date">{frame ? dateLabel(frame.time) : "Press Start to run a day"}</div>
              </div>
              <div className="weather">
                {frame && (
                  <>
                    <span>☀ {Math.round(frame.irradiance_wm2)} W/m²</span>
                    <span>🌡 {frame.temp_c.toFixed(0)} °C</span>
                  </>
                )}
              </div>
              <div className="tabs">
                <button className={view === "house" ? "active" : ""} onClick={() => setView("house")}>House</button>
                <button className={view === "circuit" ? "active" : ""} onClick={() => setView("circuit")}>Circuit</button>
              </div>
              <div className="run-meta">
                {run?.scenario && <span>{pretty(run.scenario)}</span>}
                {run?.controller && <span>Brain: {pretty(run.controller)}</span>}
              </div>
            </div>
            <div className="progress"><div style={{ width: `${progress * 100}%` }} /></div>
            {chips.length > 0 && (
              <div className="chips">
                <span className="chips-label">Your changes:</span>
                {chips.map((c) => <span key={c} className="chip">{c}</span>)}
              </div>
            )}
            {view === "house" ? (
              <House frame={frame} profile={profile} controls={controls} onSwitch={profile ? onSwitch : undefined} />
            ) : (
              <Circuit frame={frame} profile={profile} controls={controls} onControls={onBreakers} onSwitch={profile ? onSwitch : undefined} />
            )}
            <div className="brain-says">
              <span className="brain-tag">Brain</span>
              {frame ? frame.reason : "Waiting for the first step."}
            </div>
            <div className="hint">
              {view === "house"
                ? "Click a device to switch it off (click again for automatic). The Circuit tab shows every part with its volts and amps."
                : "Click a breaker or a device relay to open or close it. S1–S6 are the sensors the ESP32 reads."}
            </div>
          </section>

          <Kpis totals={totals} frame={frame} profile={profile} />

          <StepDetails frame={frame} profile={profile} totals={totals} />

          <section className="card">
            <h2>Last 24 hours</h2>
            <DayChart history={frames} />
            <ChartLegend />
          </section>

          {run?.summary && <SummaryCard summary={run.summary} />}
        </div>

        <div className="right">
          <DeviceSwitches profile={profile} controls={controls} frame={frame} />
          <ControlPanel controls={controls} profile={profile} frame={frame} />
        </div>
      </main>
    </div>
  );
}
