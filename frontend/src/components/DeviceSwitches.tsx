import { useEffect, useState } from "react";
import type { Controls, DeviceInfo, Frame, Mode, Profile } from "../types";
import { clock, watts } from "../format";
import { DeviceIcon } from "./icons";
import { shortName } from "./House";
import { setControls } from "../useLive";

const MODES: { v: Mode; label: string; hint: string }[] = [
  { v: "auto", label: "Auto", hint: "important: its usual hours · flexible: the brain decides" },
  { v: "on", label: "On", hint: "on now, whatever the schedule or the brain" },
  { v: "off", label: "Off", hint: "the relay is open: no power reaches it" },
];

const hours = (h: number) => {
  const hh = Math.floor(h) % 24, mm = Math.round((h % 1) * 60);
  return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
};

function schedule(d: DeviceInfo, flexible: boolean): string {
  if (flexible)
    return `${d.hours_per_run} h run · usually ${hours(d.preferred_hour ?? 0)} · by ${hours(d.deadline_hour ?? 24)}` +
      (d.every_days && d.every_days > 1 ? ` · every ${d.every_days} days` : "") + (d.interruptible === false ? " · no pause" : "");
  const w = d.windows ?? [[0, 24]];
  if (w.length === 1 && w[0][0] === 0 && w[0][1] === 24) return "all day";
  return w.map(([a, b]) => `${hours(a)}–${hours(b)}`).join(", ");
}

function PowerInput({ name, rated, value, onError }: { name: string; rated: number; value: number | null; onError: (e: string) => void }) {
  const [text, setText] = useState(value == null ? "" : String(value));
  useEffect(() => setText(value == null ? "" : String(value)), [value]);
  const commit = () => {
    const v = text.trim();
    if (v === "" && value != null) setControls({ devices: { [name]: { reset_power: true } } }).catch((e) => onError(e.message));
    else if (v !== "" && Number(v) !== value && Number(v) >= 0)
      setControls({ devices: { [name]: { power_w: Number(v) } } }).catch((e) => onError(e.message));
  };
  return (
    <label className="power" title="Power in watts. Empty = the normal power from the home's settings.">
      <input type="number" min={0} step={rated >= 100 ? 10 : 0.1} placeholder={String(rated)} value={text}
             onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
      W
    </label>
  );
}

/** One switch per device, like the relays the ESP32 drives: Auto / On / Off, and its power. */
export default function DeviceSwitches({ profile, controls, frame }: { profile: Profile | null; controls: Controls | null; frame: Frame | null }) {
  const [error, setError] = useState<string | null>(null);
  if (!profile) return <section className="card switches"><h2>Device switches</h2><div className="hint">Start a run to see the home's devices.</div></section>;
  const rows = [
    ...profile.important_devices.map((d) => ({ d, flexible: false, now: frame?.devices?.[d.name] ?? 0 })),
    ...profile.flexible_devices.map((d) => ({ d, flexible: true, now: frame?.flexible?.[d.name] ?? 0 })),
  ];
  const set = (name: string, mode: Mode) => {
    setError(null);
    setControls({ devices: { [name]: { mode } } }).catch((e) => setError(e.message));
  };
  return (
    <section className="card switches">
      <h2>Device switches</h2>
      <div className="hint top">Each device sits behind its own relay. ◆ = flexible: the brain may move it in time.</div>
      {rows.map(({ d, flexible, now }) => {
        const sw = controls?.devices[d.name];
        const mode = sw?.mode ?? "auto";
        const job = frame?.jobs?.find((j) => j.device === d.name);
        return (
          <div key={d.name} className={`sw-row ${mode !== "auto" ? "changed" : ""}`}>
            <svg viewBox="0 0 26 26" className="sw-icon"><DeviceIcon name={d.name} on={now > 0.05} /></svg>
            <div className="sw-main">
              <div className="sw-name">{shortName(d.name)}{flexible && <span className="flex-tag">◆</span>}
                <span className={now > 0.05 ? "sw-now on" : "sw-now"}>{mode === "off" ? "off" : now > 0.05 ? watts(now) : "idle"}</span>
              </div>
              <div className="sw-sched">{schedule(d, flexible)}</div>
              {flexible && (
                <div className="sw-job">
                  {job ? (
                    <>
                      <div className="bar"><div style={{ width: `${100 * (1 - job.remaining_wh / job.energy_wh)}%` }} /></div>
                      <span>{Math.round(100 * (1 - job.remaining_wh / job.energy_wh))}% done · deadline {clock(job.deadline)}</span>
                    </>
                  ) : (
                    <span>no job waiting now{mode === "on" ? ": runs as extra load" : ""}</span>
                  )}
                </div>
              )}
            </div>
            <div className="sw-controls">
              <div className="seg3">
                {MODES.map((m) => (
                  <button key={m.v} title={m.hint} className={mode === m.v ? `on ${m.v}` : ""} onClick={() => set(d.name, m.v)}>{m.label}</button>
                ))}
              </div>
              <PowerInput name={d.name} rated={d.power_w} value={sw?.power_w ?? null} onError={setError} />
            </div>
          </div>
        );
      })}
      {error && <div className="error">{error}</div>}
    </section>
  );
}
