import { useEffect, useMemo, useState } from "react";
import { api } from "../useLive";
import type { Options, RunInfo } from "../types";
import { pretty } from "../format";

export const SPEEDS = [
  { v: 1, label: "1×", hint: "real time: 15 minutes per step" },
  { v: 60, label: "60×", hint: "1 step every 15 s" },
  { v: 300, label: "300×", hint: "1 step every 3 s" },
  { v: 900, label: "900×", hint: "1 day ≈ 96 s" },
  { v: 3600, label: "3,600×", hint: "1 day ≈ 24 s" },
  { v: 14400, label: "14k×", hint: "1 day ≈ 6 s" },
  { v: 0, label: "Max", hint: "as fast as possible" },
];

// the start settings the backend accepts (simulator/config.py SETTINGS), with labels and units
const SETTINGS: { key: string; label: string; unit: string; step: number }[] = [
  { key: "battery_start_pct", label: "Battery at the start", unit: "%", step: 1 },
  { key: "battery_min_pct", label: "Battery lowest allowed", unit: "%", step: 1 },
  { key: "battery_wh", label: "Battery size", unit: "Wh", step: 1 },
  { key: "pv_w", label: "Solar panels", unit: "W", step: 1 },
  { key: "charger_w", label: "Grid charger", unit: "W", step: 1 },
  { key: "grid_on_hours", label: "Grid on, each time", unit: "h", step: 0.25 },
  { key: "grid_off_hours", label: "Grid off, each time", unit: "h", step: 0.25 },
  { key: "grid_skip_pct", label: "Grid periods that never come", unit: "%", step: 1 },
];

export default function Controls({ run }: { run: RunInfo | null }) {
  const [opts, setOpts] = useState<Options | null>(null);
  const [scenario, setScenario] = useState("damascus_home");
  const [controller, setController] = useState("normal_home");
  const [start, setStart] = useState("2024-07-10");
  const [days, setDays] = useState(2);
  const [seed, setSeed] = useState("");
  const [speed, setSpeed] = useState(900);
  const [keep, setKeep] = useState(true);
  const [settings, setSettings] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Options>("/api/options").then(setOpts).catch((e) => setError(String(e.message ?? e)));
  }, []);
  useEffect(() => setSettings({}), [scenario]);
  useEffect(() => { if (run?.speed !== undefined) setSpeed(run.speed ?? 0); }, [run?.speed]);
  useEffect(() => { // show the settings of the run that is going (e.g. after a page reload)
    if (run?.scenario && ["running", "paused"].includes(run.status)) {
      setScenario(run.scenario);
      setController(run.controller);
      if (run.start) setStart(run.start.slice(0, 10));
      if (run.days) setDays(run.days);
    }
  }, [run?.scenario, run?.status, run?.controller, run?.start, run?.days]);

  const defaults = useMemo(() => opts?.scenarios.find((s) => s.name === scenario)?.settings ?? {}, [opts, scenario]);
  const live = run && ["starting", "running", "paused"].includes(run.status);
  const changed = Object.entries(settings).filter(([k, v]) => v !== "" && Number(v) !== defaults[k]);

  const act = async (fn: () => Promise<unknown>) => {
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const changeSpeed = (v: number) => {
    setSpeed(v);
    if (live) act(() => api("/api/sim/control", { speed: v }));
  };

  const startRun = () =>
    act(() => api("/api/sim/start", {
      scenario, controller, start, days, speed, keep_controls: keep,
      seed: seed === "" ? null : Number(seed),
      settings: Object.fromEntries(changed.map(([k, v]) => [k, Number(v)])),
    }));

  return (
    <section className="card controls">
      <h2>Run a simulation</h2>
      <label>
        Home
        <select value={scenario} onChange={(e) => setScenario(e.target.value)} disabled={!!live}>
          {(opts?.scenarios ?? [{ name: "damascus_home", description: "" }]).map((s) => (
            <option key={s.name} value={s.name} title={s.description}>{pretty(s.name)}</option>
          ))}
        </select>
      </label>
      <label>
        Brain
        <select value={controller} onChange={(e) => setController(e.target.value)} disabled={!!live}>
          {(opts?.controllers ?? ["normal_home"]).map((c) => (
            <option key={c} value={c}>{pretty(c)}</option>
          ))}
        </select>
      </label>
      <div className="row">
        <label>
          First day
          <input type="date" value={start} min={opts?.weather_from} max={opts?.weather_to}
                 onChange={(e) => setStart(e.target.value)} disabled={!!live} />
        </label>
        <label className="days">
          Days
          <input type="number" min={1} max={365} value={days}
                 onChange={(e) => setDays(Math.max(1, Number(e.target.value) || 1))} disabled={!!live} />
        </label>
      </div>

      <details className="advanced">
        <summary>Home settings for this run {changed.length > 0 && <span className="pill paused">{changed.length} changed</span>}</summary>
        <div className="settings-grid">
          {SETTINGS.filter((s) => defaults[s.key] !== undefined && defaults[s.key] !== null).map((s) => (
            <label key={s.key}>
              {s.label}
              <span className="unit-input">
                <input type="number" step={s.step} placeholder={String(defaults[s.key])} value={settings[s.key] ?? ""}
                       onChange={(e) => setSettings({ ...settings, [s.key]: e.target.value })} disabled={!!live} />
                <i>{s.unit}</i>
              </span>
            </label>
          ))}
          <label>
            Random seed
            <span className="unit-input">
              <input type="number" placeholder="from file" value={seed} onChange={(e) => setSeed(e.target.value)} disabled={!!live} />
              <i>#</i>
            </span>
          </label>
        </div>
        <div className="hint">Empty = the value in the home's settings file. The same seed gives exactly the same days.</div>
        <label className="check">
          <input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} />
          Start with my current switches and overrides
        </label>
      </details>

      <div className="speed-label">Speed</div>
      <div className="speeds">
        {SPEEDS.map((s) => (
          <button key={s.v} className={speed === s.v ? "seg active" : "seg"} title={s.hint} onClick={() => changeSpeed(s.v)}>
            {s.label}
          </button>
        ))}
      </div>
      <div className="hint">{SPEEDS.find((s) => s.v === speed)?.hint}</div>

      <div className="buttons">
        {!live && <button className="primary" onClick={startRun}>▶ Start</button>}
        {live && !run!.paused && (
          <button onClick={() => act(() => api("/api/sim/control", { paused: true }))}>❚❚ Pause</button>
        )}
        {live && run!.paused && (
          <>
            <button className="primary" onClick={() => act(() => api("/api/sim/control", { paused: false }))}>▶ Resume</button>
            <button onClick={() => act(() => api("/api/sim/step", {}))} title="Move exactly one step (15 simulated minutes)">+1 step</button>
          </>
        )}
        {live && <button className="danger" onClick={() => act(() => api("/api/sim/stop", {}))}>■ Stop</button>}
      </div>
      {opts && <div className="hint">Real Damascus weather: {opts.weather_from} to {opts.weather_to}</div>}
      {error && <div className="error">{error}</div>}
    </section>
  );
}
