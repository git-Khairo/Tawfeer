import type { Controls, Frame, Mode, Profile } from "../types";
import { watts } from "../format";
import { Flow } from "./Flow";
import { shortName } from "./House";

const SUN = "#F2A516";
const GRID = "#4D7EA8";
const BATT = "#2E9E6B";
const TEAL = "#0E5A52";
const INK = "#3B4A49";

const fmt = (v: number | undefined, digits = 1) => (v == null ? "—" : v.toFixed(digits));

/** A breaker or relay drawn on a horizontal wire: closed = lever along the wire, open = lever up. */
function Breaker({ x, y, closed, label, onClick, vertical = false, small = false, title }: {
  x: number; y: number; closed: boolean; label?: string; onClick?: () => void; vertical?: boolean; small?: boolean; title?: string;
}) {
  const c = closed ? BATT : "#C8553D";
  const r = small ? 12 : 16;
  return (
    <g className={onClick ? "clickable" : undefined} onClick={onClick}>
      <title>{title ?? `${label}: ${closed ? "closed (ON)" : "open (OFF)"}${onClick ? ", click to switch" : ""}`}</title>
      <g transform={vertical ? `rotate(-90 ${x} ${y})` : undefined}>
        <rect x={x - r - 10} y={y - r - 6} width={2 * r + 20} height={2 * r + 12} fill="transparent" />
        <rect x={x - r + 3} y={y - 5} width={2 * r - 6} height={10} fill="#fff" />
        <circle cx={x - r} cy={y} r={small ? 3 : 4} fill="#fff" stroke={INK} strokeWidth={2} />
        <circle cx={x + r} cy={y} r={small ? 3 : 4} fill="#fff" stroke={INK} strokeWidth={2} />
        <line x1={x - r + 3} y1={y} x2={closed ? x + r - 3 : x + r - 7} y2={closed ? y : y - r + 2}
              stroke={c} strokeWidth={small ? 3 : 3.5} strokeLinecap="round" />
      </g>
      {label && (
        <text x={vertical ? x + 22 : x} y={vertical ? y + 4 : y + 24} textAnchor={vertical ? "start" : "middle"} className="cx-small">
          {label}
        </text>
      )}
    </g>
  );
}

function Block({ x, y, w, h, title, lines, color = "#fff", stroke = "#9AA9A6", dark = false }: {
  x: number; y: number; w: number; h: number; title: string; lines: string[]; color?: string; stroke?: string; dark?: boolean;
}) {
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={9} fill={color} stroke={stroke} strokeWidth={1.6} />
      <text x={x + 9} y={y + 17} className={dark ? "cx-title light" : "cx-title"}>{title}</text>
      {lines.map((l, i) => (
        <text key={i} x={x + 9} y={y + 33 + i * 14.5} className={dark ? "cx-line light" : "cx-line"}>{l}</text>
      ))}
    </g>
  );
}

function SensorTag({ x, y, n, label }: { x: number; y: number; n: number; label: string }) {
  return (
    <g>
      <title>{label}</title>
      <circle cx={x} cy={y} r={10} fill="#FFF8E6" stroke="#B07A12" strokeWidth={1.5} />
      <text x={x} y={y + 3.5} textAnchor="middle" className="cx-sensor">S{n}</text>
    </g>
  );
}

/**
 * The home's electrical circuit as a one-line diagram: every component with its live volts, amps and watts.
 * Breakers and device relays can be clicked. The same drawing serves the full-size home (hybrid inverter)
 * and the 12V prototype (PWM controller, XL4015 behind relay channel 2, everything on 12 V DC).
 */
export default function Circuit({ frame, profile, controls, onControls, onSwitch }: {
  frame: Frame | null;
  profile: Profile | null;
  controls: Controls | null;
  onControls?: (patch: { pv_breaker?: boolean; battery_breaker?: boolean; grid_breaker?: boolean }) => void;
  onSwitch?: (name: string, mode: Mode) => void;
}) {
  const f = frame;
  const c = profile?.circuit;
  const dc = c?.kind === "dc_12v";
  const lab = (k: string, fallback: string) => c?.labels?.[k] ?? fallback;
  const sen = (k: string, fallback: string) => c?.sensors?.[k] ?? fallback;
  const s = f?.sensors;
  const ctl = controls;
  const pvOn = ctl?.pv_breaker ?? true, battOn = ctl?.battery_breaker ?? true, gridBrk = ctl?.grid_breaker ?? true;

  const scale = Math.max(profile?.pv_rated_w ?? 1000, 1);
  const pvUsed = f ? f.solar_to_home_w + f.solar_to_battery_w : 0;
  const battFlow = f ? f.solar_to_battery_w + f.grid_to_battery_w - f.battery_to_home_w : 0; // >0 charging
  const homeW = f ? f.solar_to_home_w + f.battery_to_home_w + f.grid_to_home_w : 0;
  const gridOn = f?.grid_available ?? false;
  const gridW = f?.grid_w ?? 0;
  const bypassW = dc ? 0 : f?.grid_to_home_w ?? 0; // grid straight to the home through the transfer switch
  const invW = dc ? homeW : f ? f.solar_to_home_w + f.battery_to_home_w : 0;
  const chargerIn = dc ? gridW : f ? f.grid_to_battery_w + f.grid_loss_w : 0;
  const chargerOut = dc ? (f ? f.grid_to_battery_w + f.grid_to_home_w : 0) : f?.grid_to_battery_w ?? 0;
  const dec = f?.decision;
  const relay2 = gridOn && !!dec && (dec.use_grid_for_loads || dec.grid_charge_w > 0);
  const status = battFlow > 0.05 ? "charging" : battFlow < -0.05 ? "giving power" : "resting";
  const soc = f?.soc ?? profile?.battery_initial_soc ?? 0;

  const devices = [
    ...(profile?.important_devices ?? []).map((d) => ({ ...d, flexible: false, now: f?.devices?.[d.name] ?? 0 })),
    ...(profile?.flexible_devices ?? []).map((d) => ({ ...d, flexible: true, now: f?.flexible?.[d.name] ?? 0 })),
  ];
  const devScale = Math.max(1, ...devices.map((d) => d.power_w));
  const rowH = 580 / Math.max(1, devices.length);
  const busV = s ? `${fmt(s.battery_v)} V` : `${c?.battery_nominal_v ?? ""} V`;

  const sensors = [
    { n: 1, label: sen("pv", "PV sensor"), value: s ? `${fmt(s.pv_v)} V · ${fmt(s.pv_a, 2)} A` : "—" },
    { n: 2, label: sen("battery", "Battery sensor"), value: s ? `${fmt(s.battery_v, 2)} V · ${fmt(s.battery_a, 2)} A` : "—" },
    { n: 3, label: sen("grid", "Grid sensor"), value: s ? `${fmt(s.grid_v, 0)} V · ${fmt(s.grid_a, 2)} A` : "—" },
    { n: 4, label: sen("load", "Load sensor"), value: s ? `${fmt(s.load_v, 1)} V · ${fmt(s.load_a, 2)} A` : "—" },
    { n: 5, label: sen("light", "Light sensor"), value: s ? `${Math.round(s.lux).toLocaleString("en-US")} lux` : "—" },
    { n: 6, label: sen("temp", "Battery temperature"), value: s ? `${fmt(s.battery_temp_c)} °C` : "—" },
  ];

  return (
    <svg viewBox="0 0 1180 660" className="circuit" role="img" aria-label="The home's circuit">
      {/* the inverter box (or the 12 V board) around the parts inside it */}
      <rect x={410} y={15} width={375} height={545} rx={14} fill={dc ? "#F7F9F8" : "#F3F8F7"} stroke="#B9CBC7" strokeDasharray="7 5" />
      <text x={775} y={34} textAnchor="end" className="cx-box">{lab("box", dc ? "12 V board" : "Hybrid inverter")}</text>

      {/* DC bus */}
      <line x1={600} y1={52} x2={600} y2={402} stroke={INK} strokeWidth={7} strokeLinecap="round" />
      <text x={608} y={118} className="cx-small">DC bus</text>
      <text x={608} y={132} className="cx-small strong">{busV}</text>

      {/* wires with live flows */}
      <Flow d="M210 59 L430 59" w={pvUsed} scale={scale} color={SUN} off={!pvOn} />
      <Flow d="M550 59 L600 59" w={pvUsed} scale={scale} color={SUN} />
      <Flow d="M210 258 L600 258" w={battFlow} scale={scale} color={BATT} reverse={battFlow > 0} off={!battOn} />
      <Flow d="M600 180 L640 180" w={invW} scale={scale} color={TEAL} />
      <Flow d="M770 180 L820 180 L820 330" w={invW} scale={scale} color={TEAL} />
      <Flow d="M210 519 L235 519" w={gridW} scale={scale} color={GRID} off={!gridOn} />
      <Flow d="M344 519 L460 519" w={gridW} scale={scale} color={GRID} off={!gridOn} />
      <Flow d="M460 519 L460 420" w={chargerIn} scale={scale} color={GRID} off={!gridOn} />
      <Flow d="M520 395 L600 395" w={chargerOut} scale={scale} color={GRID} />
      {!dc && <Flow d="M460 519 L640 519" w={bypassW} scale={scale} color={GRID} off={!gridOn} />}
      {!dc && <Flow d="M770 519 L820 519 L820 330" w={bypassW} scale={scale} color={GRID} />}
      <Flow d="M820 330 L915 330" w={homeW} scale={scale} color={TEAL} />
      <line x1={915} y1={34} x2={915} y2={626} stroke={INK} strokeWidth={5} strokeLinecap="round" />
      <text x={909} y={28} textAnchor="end" className="cx-small">{c?.ac_v ? `${c.ac_v} V AC` : "12 V DC"} to the devices</text>

      {/* sources */}
      <Block x={20} y={20} w={190} h={78} title={lab("pv", "Solar panels")} color="#FFF8E6" stroke="#E2B04A"
             lines={[`${watts(f?.solar_w ?? 0)} available`, s ? `${fmt(s.pv_v)} V · ${fmt(s.pv_a, 2)} A` : "—",
                     f ? `${Math.round(f.irradiance_wm2)} W/m² sun` : ""]} />
      <Block x={20} y={214} w={190} h={92} title={lab("battery", "Battery")} color="#EFF8F3" stroke="#7FC3A1"
             lines={[`${Math.round(soc * 100)}% · ${s ? fmt(s.battery_v, 2) + " V" : ""}`,
                     s ? `${fmt(s.battery_a, 2)} A · ${fmt(s.battery_temp_c)} °C` : "—", `${status} ${Math.abs(battFlow) > 0.05 ? watts(Math.abs(battFlow)) : ""}`]} />
      <rect x={30} y={292} width={170} height={6} rx={3} fill="#D7E9DF" />
      <rect x={30} y={292} width={170 * soc} height={6} rx={3} fill={BATT} />
      <Block x={20} y={480} w={190} h={78} title={lab("grid", "Grid")} color={gridOn ? "#EAF2F9" : "#F6ECEA"} stroke={gridOn ? "#86A9C9" : "#D29A8E"}
             lines={[gridOn ? "electricity ON" : "power cut (OFF)", s ? `${fmt(s.grid_v, 0)} V · ${fmt(s.grid_a, 2)} A` : "—",
                     gridOn ? `${watts(gridW)} drawn` : ""]} />
      <Block x={232} y={497} w={112} h={44} title={lab("meter", "Meter")} lines={[watts(gridW)]} />

      {/* parts inside the box */}
      <Block x={430} y={30} w={120} h={58} title={lab("controller", "MPPT")} lines={[`${watts(pvUsed)} in`, f && f.solar_wasted_w > 0.5 ? `${watts(f.solar_wasted_w)} unused` : ""]} />
      <Block x={640} y={150} w={130} h={60} title={lab("inverter", "Inverter")} color={TEAL} stroke={TEAL} dark
             lines={[`${watts(invW)} out`, dc ? "loads on the battery bus" : "DC → AC"]} />
      <Block x={400} y={370} w={120} h={50} title={lab("charger", "Charger")} lines={[dc ? `${watts(chargerOut)} out` : `${watts(chargerOut)} to battery`]} />
      {!dc && (
        <Block x={640} y={494} w={130} h={50} title={lab("transfer", "Transfer switch")}
               lines={[bypassW > 0.5 ? `grid → home ${watts(bypassW)}` : dec?.use_grid_for_loads && gridOn ? "grid → home" : "home on inverter"]} />
      )}

      {/* breakers (click to open / close) */}
      <Breaker x={300} y={59} closed={pvOn} label={lab("pv_breaker", "PV breaker")} onClick={onControls && (() => onControls({ pv_breaker: !pvOn }))} />
      <Breaker x={300} y={258} closed={battOn} label={lab("battery_breaker", "Battery breaker")} onClick={onControls && (() => onControls({ battery_breaker: !battOn }))} />
      <Breaker x={385} y={519} closed={gridBrk} label={lab("grid_breaker", "Grid breaker")} onClick={onControls && (() => onControls({ grid_breaker: !gridBrk }))} />
      <Breaker x={865} y={330} closed label={lab("main_breaker", "Main breaker")} />
      {dc && <text x={438} y={472} textAnchor="end" className="cx-small">{lab("transfer", "Relay ch2")}</text>}
      {dc && <Breaker x={460} y={468} closed={relay2} vertical
                      title={`${lab("transfer", "Relay ch2")}: ${relay2 ? "closed, the adapter feeds the XL4015" : "open"} (set by the brain)`} />}

      {/* sensors */}
      <SensorTag x={372} y={59} n={1} label={sensors[0].label} />
      <SensorTag x={372} y={258} n={2} label={sensors[1].label} />
      <SensorTag x={432} y={519} n={3} label={sensors[2].label} />
      <SensorTag x={898} y={330} n={4} label={sensors[3].label} />
      <SensorTag x={200} y={22} n={5} label={sensors[4].label} />
      <SensorTag x={200} y={216} n={6} label={sensors[5].label} />

      {/* ESP32 and its control lines */}
      <Block x={600} y={590} w={180} h={56} title={lab("controller_board", "ESP32")} color={TEAL} stroke={TEAL} dark
             lines={["reads S1–S6, sends to backend", dec ? `charge ${watts(dec.grid_charge_w)} · ${dec.use_grid_for_loads ? "home on grid" : "home on battery"}` : "waiting for commands"]} />
      {dc ? (
        <path d="M610 590 L610 568 L520 568 L520 468 L478 468" className="ctl-line" />
      ) : (
        <>
          <path d="M690 590 L690 560" className="ctl-line" />
          <text x={697} y={580} className="cx-small">RS485: grid charging, source</text>
        </>
      )}
      <path d="M780 618 L940 618" className="ctl-line" markerEnd="url(#arrow)" />
      <text x={790} y={612} className="cx-small">device relays</text>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0 L10 5 L0 10 z" fill={TEAL} />
        </marker>
      </defs>

      {/* device branches, each behind its own relay */}
      {devices.map((d, i) => {
        const y = 34 + (i + 0.5) * rowH;
        const mode: Mode = ctl?.devices[d.name]?.mode ?? "auto";
        const closed = mode === "on" || (mode === "auto" && (!d.flexible || d.now > 0.05));
        const next: Mode = mode === "off" ? "auto" : "off";
        return (
          <g key={d.name}>
            <Flow d={`M915 ${y} L990 ${y}`} w={d.now} scale={devScale} color={d.flexible ? TEAL : SUN} thin />
            <Breaker x={950} y={y} closed={closed} small
                     title={`${d.name}: relay ${closed ? "closed" : "open"} (${mode}). Click to switch ${next === "off" ? "OFF" : "back to automatic"}.`}
                     onClick={onSwitch && (() => onSwitch(d.name, next))} />
            <circle cx={994} cy={y} r={4} fill={d.now > 0.05 ? SUN : "#C9D3D1"} />
            <text x={1004} y={y - 2} className="cx-dev">{shortName(d.name)}{d.flexible ? " ◆" : ""}</text>
            <text x={1004} y={y + 12} className={mode === "off" ? "cx-small warn" : "cx-small"}>
              {mode === "off" ? "switched OFF" : `${watts(d.now)}${mode === "on" ? " · forced ON" : ""}`}
            </text>
          </g>
        );
      })}

      {/* sensor legend */}
      <text x={20} y={590} className="cx-title">Sensors (what the ESP32 reads)</text>
      {sensors.map((x, i) => (
        <text key={x.n} x={20 + (i % 2) * 290} y={608 + Math.floor(i / 2) * 15} className="cx-line">
          <tspan className="cx-sensor-n">S{x.n}</tspan> {x.label}: <tspan className="strong">{x.value}</tspan>
        </text>
      ))}
    </svg>
  );
}
