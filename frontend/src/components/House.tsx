import type { Controls, Frame, Mode, Profile } from "../types";
import { parts, pretty, watts } from "../format";
import { DeviceIcon } from "./icons";
import { Flow, Label, clamp } from "./Flow";

const TEAL = "#0E5A52";
const SUN = "#F2A516";
const GRID = "#4D7EA8";
const BATT = "#2E9E6B";

/** Blend two hex colours ("rrggbb" or "#rrggbb"); returns "#rrggbb". */
function mix(a: string, b: string, t: number): string {
  const pa = a.match(/[0-9a-f]{2}/gi)!.map((h) => parseInt(h, 16));
  const pb = b.match(/[0-9a-f]{2}/gi)!.map((h) => parseInt(h, 16));
  return "#" + pa.map((v, i) => Math.round(v + (pb[i] - v) * t).toString(16).padStart(2, "0")).join("");
}
export const shortName = (n: string) => pretty(n.replace(/_and_/g, "_&_")).slice(0, 18);

function Pylon({ x, y, on }: { x: number; y: number; on: boolean }) {
  const c = on ? "#3B4A49" : "#7D8786";
  return (
    <g stroke={c} strokeWidth={3} fill="none" strokeLinecap="round">
      <path d={`M${x - 30} ${y + 240} L${x - 8} ${y} L${x + 8} ${y} L${x + 30} ${y + 240}`} />
      <path d={`M${x - 26} ${y + 210} L${x + 22} ${y + 150} M${x + 26} ${y + 210} L${x - 22} ${y + 150}`} strokeWidth={2} />
      <path d={`M${x - 20} ${y + 150} L${x + 15} ${y + 80} M${x + 20} ${y + 150} L${x - 15} ${y + 80}`} strokeWidth={2} />
      <path d={`M${x - 40} ${y + 12} L${x + 40} ${y + 12} M${x - 30} ${y + 45} L${x + 30} ${y + 45}`} />
    </g>
  );
}

function Battery({ x, y, soc, minSoc, flowW }: { x: number; y: number; soc: number; minSoc: number; flowW: number }) {
  const w = 110, h = 52;
  const color = soc > 0.5 ? BATT : soc > minSoc + 0.1 ? "#E0A526" : "#C8553D";
  const status = flowW > 0.5 ? `charging ${watts(flowW)}` : flowW < -0.5 ? `giving ${watts(-flowW)}` : "resting";
  return (
    <g>
      <rect x={x + w} y={y + 16} width={7} height={20} rx={2} fill="#5B6766" />
      <rect x={x} y={y} width={w} height={h} rx={9} fill="#fff" stroke="#5B6766" strokeWidth={3} />
      <rect x={x + 5} y={y + 5} width={Math.max(0, (w - 10) * soc)} height={h - 10} rx={5} fill={color} className="batt-fill" />
      <line x1={x + 5 + (w - 10) * minSoc} x2={x + 5 + (w - 10) * minSoc} y1={y + 2} y2={y + h - 2}
            stroke="#3B4A49" strokeDasharray="3 3" strokeWidth={1.5} />
      <text x={x + w / 2} y={y + h / 2 + 7} textAnchor="middle" className="batt-pct">{Math.round(soc * 100)}%</text>
      <text x={x + w / 2} y={y + h + 20} textAnchor="middle" className="small-label">Battery · {status}</text>
    </g>
  );
}

function SolarPanels({ glow }: { glow: number }) {
  // panels on the roof face: a row of four, and two above it near the ridge
  const rows = [
    { y: 204, h: 34, xs: [476, 567, 658, 749], w: 85 },
    { y: 164, h: 32, xs: [560, 656], w: 90 },
  ];
  const fill = mix("1f3b57", "2f6fa8", glow);
  const shadow = glow > 0.05 ? `drop-shadow(0 0 ${2 + glow * 8}px rgba(242,165,22,${0.25 + glow * 0.5}))` : undefined;
  return (
    <g>
      {rows.flatMap((r, ri) =>
        r.xs.map((x, i) => (
          <g key={`${ri}-${i}`} style={{ filter: shadow }}>
            <rect x={x} y={r.y} width={r.w} height={r.h} rx={2} fill={fill} stroke="#D9E3EA" strokeWidth={1.5} />
            <path d={`M${x + r.w / 3} ${r.y} v${r.h} M${x + (2 * r.w) / 3} ${r.y} v${r.h} M${x} ${r.y + r.h / 2} h${r.w}`}
                  stroke="#9FB7CC" strokeWidth={0.8} opacity={0.7} />
          </g>
        )),
      )}
    </g>
  );
}

export default function House({ frame, profile, controls, onSwitch }: {
  frame: Frame | null; profile: Profile | null; controls?: Controls | null; onSwitch?: (name: string, mode: Mode) => void;
}) {
  const f = frame;
  const hour = f ? parts(f.time).hour : 12;
  const elev = Math.sin((Math.PI * (hour - 6)) / 12); // >0 between 6:00 and 18:00
  const irr = f?.irradiance_wm2 ?? 0;
  const day = clamp(elev * 1.8);
  const dusk = clamp(1 - Math.abs(elev) * 4) * (hour > 4 && hour < 20 ? 1 : 0);
  const skyTop = mix("0B1E2D", "7FC1DE", day);
  const skyBottom = mix(mix("1D3B4F", "E3F2F6", day), "F2B27E", dusk * 0.8);
  const cloud = elev > 0.15 ? clamp(1 - irr / (950 * Math.pow(elev, 1.15))) : 0;

  const sunX = 80 + ((hour - 6) / 12) * 840, sunY = 400 - elev * 330;
  const nt = (((hour - 18) % 24) + 24) % 24 / 12;
  const moonX = 80 + nt * 840, moonY = 400 - Math.sin(Math.PI * nt) * 300;

  const scale = Math.max(profile?.pv_rated_w ?? 1000, 1);
  const solarIn = f ? f.solar_to_home_w + f.solar_to_battery_w : 0;
  const gridIn = f?.grid_w ?? 0;
  const battFlow = f ? f.solar_to_battery_w + f.grid_to_battery_w - f.battery_to_home_w : 0;
  const homeW = f ? f.solar_to_home_w + f.battery_to_home_w + f.grid_to_home_w : 0;
  const gridOn = f?.grid_available ?? false;
  const glow = clamp((f?.solar_w ?? 0) / scale);

  const devices = [
    ...(profile?.important_devices ?? []).map((d) => ({ ...d, flexible: false, now: f?.devices?.[d.name] ?? 0 })),
    ...(profile?.flexible_devices ?? []).map((d) => ({ ...d, flexible: true, now: f?.flexible?.[d.name] ?? 0 })),
  ];
  const cols = Math.min(6, Math.max(1, Math.ceil(devices.length / 2)));
  const tileW = (500 - (cols - 1) * 8) / cols;

  return (
    <svg viewBox="0 0 1000 560" className="house" role="img" aria-label="The simulated home">
      <defs>
        <linearGradient id="sky" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={skyTop} />
          <stop offset="1" stopColor={skyBottom} />
        </linearGradient>
        <radialGradient id="sunGlow">
          <stop offset="0" stopColor="#FFE7A3" stopOpacity="0.9" />
          <stop offset="1" stopColor="#FFE7A3" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* sky, stars, sun, moon, clouds */}
      <rect width="1000" height="445" fill="url(#sky)" className="sky" />
      <g opacity={1 - day} className="stars">
        {[[120, 60], [260, 110], [420, 50], [560, 90], [700, 40], [840, 120], [930, 70], [330, 170], [760, 180]].map(([x, y], i) => (
          <circle key={i} cx={x} cy={y} r={i % 3 ? 1.4 : 2} fill="#fff" />
        ))}
      </g>
      {elev > -0.08 && (
        <g>
          <circle cx={sunX} cy={sunY} r={34 + irr / 14} fill="url(#sunGlow)" opacity={clamp(irr / 600, 0.25, 1)} />
          <circle cx={sunX} cy={sunY} r={26} fill={SUN} />
        </g>
      )}
      {elev < 0.05 && (
        <g>
          <circle cx={moonX} cy={moonY} r={20} fill="#EDEFF2" />
          <circle cx={moonX + 8} cy={moonY - 5} r={17} fill={skyTop} />
        </g>
      )}
      {[[sunX - 40, sunY + 8, 1.15], [sunX + 70, sunY - 30, 0.9], [sunX - 150, sunY - 50, 0.8]].map(([x, y, s], i) => (
        <g key={i} opacity={clamp(cloud * 1.2 - i * 0.25)} transform={`translate(${x} ${y}) scale(${s})`} className="cloud">
          <ellipse cx="0" cy="0" rx="58" ry="22" fill="#F4F6F8" />
          <ellipse cx="-24" cy="-14" rx="28" ry="22" fill="#F4F6F8" />
          <ellipse cx="18" cy="-20" rx="32" ry="26" fill="#F4F6F8" />
        </g>
      ))}

      {/* ground */}
      <rect y="440" width="1000" height="120" fill="#E8DEC6" />
      <rect y="436" width="1000" height="8" fill="#B9C98F" />

      {/* grid pylon */}
      <Pylon x={100} y={200} on={gridOn} />
      <g transform="translate(100 170)">
        <rect x={-48} y={-17} width={96} height={28} rx={14} fill={gridOn ? TEAL : "#8A3B2E"} />
        <text x={0} y={2} textAnchor="middle" className="badge-text">{gridOn ? "GRID ON" : "GRID OFF"}</text>
      </g>

      {/* house */}
      <polygon points="356,252 655,118 954,252" fill="#B65C3A" />
      <rect x={380} y={250} width={550} height={190} fill="#FBF6EC" stroke="#D8CBB0" strokeWidth={2} />
      <SolarPanels glow={glow} />
      {devices.map((d, i) => {
        const r = Math.floor(i / cols), c = i % cols;
        const x = 405 + c * (tileW + 8), y = 266 + r * 84;
        const on = d.now > 0.05;
        const mode: Mode = controls?.devices[d.name]?.mode ?? "auto";
        const next: Mode = mode === "off" ? "auto" : "off";
        return (
          <g key={d.name} transform={`translate(${x} ${y})`} className={onSwitch ? "tile clickable" : "tile"}
             onClick={onSwitch ? () => onSwitch(d.name, next) : undefined}>
            <title>{onSwitch ? `Click to switch ${next === "off" ? "OFF" : "back to automatic"}` : d.name}</title>
            <rect width={tileW} height={76} rx={10} fill={mode === "off" ? "#F6E3DE" : on ? "#FFF3D1" : "#EEF1F0"}
                  stroke={mode === "off" ? "#C8553D" : on ? SUN : "#D5DCDA"} strokeWidth={on || mode !== "auto" ? 2 : 1}
                  strokeDasharray={mode === "off" ? "4 3" : undefined} />
            {mode !== "auto" && (
              <g transform="translate(5 5)">
                <rect width={28} height={14} rx={7} fill={mode === "off" ? "#C8553D" : TEAL} />
                <text x={14} y={10.5} textAnchor="middle" className="chip-text">{mode.toUpperCase()}</text>
              </g>
            )}
            <g transform={`translate(${tileW / 2 - 13} 7)`}>
              <DeviceIcon name={d.name} on={on} />
            </g>
            <text x={tileW / 2} y={50} textAnchor="middle" className="tile-name">{shortName(d.name)}</text>
            <text x={tileW / 2} y={66} textAnchor="middle" className="tile-w" fill={on ? "#7A4E00" : "#8A9694"}>
              {mode === "off" ? "switched off" : on ? watts(d.now) : d.flexible ? "waiting" : "off"}
            </text>
            {d.flexible && <rect x={tileW - 15} y={6} width={9} height={9} rx={4.5} fill={TEAL} opacity={0.75}><title>flexible: the brain may move it</title></rect>}
          </g>
        );
      })}
      {f && f.unserved_important_w > 0.5 && (
        <g transform="translate(655 236)">
          <rect x={-130} y={-15} width={260} height={26} rx={13} fill="#C8553D" />
          <text x={0} y={3} textAnchor="middle" className="badge-text">Important devices without power!</text>
        </g>
      )}

      {/* inverter */}
      <rect x={228} y={300} width={96} height={60} rx={10} fill={TEAL} />
      <path d="M248 338 q8 -16 16 0 t16 0 t16 0" stroke="#F2A516" strokeWidth={3} fill="none" />
      <text x={276} y={322} textAnchor="middle" className="inv-text">Inverter</text>

      {/* wires */}
      <Flow d="M476 238 L276 238 L276 300" w={solarIn} scale={scale} color={SUN} />
      <Flow d="M134 214 Q190 300 228 322" w={gridIn} scale={scale} color={GRID} off={!gridOn} />
      <Flow d="M276 360 L276 392" w={battFlow} scale={scale} color={BATT} reverse={battFlow < 0} />
      <Flow d="M324 330 L380 330" w={homeW} scale={scale} color={TEAL} />

      {solarIn > 0.5 && <Label x={284} y={228} anchor="start" text={`☀ ${watts(solarIn)}`} color="#8A5A00" />}
      {f && f.solar_wasted_w > 0.5 && (
        <Label x={655} y={104} text={`unused sun ${watts(f.solar_wasted_w)}`} color="#9A6400" />
      )}
      {gridOn && gridIn > 0.5 && <Label x={150} y={300} anchor="end" text={watts(gridIn)} color={GRID} />}
      {homeW > 0.5 && <Label x={352} y={320} text={watts(homeW)} color={TEAL} />}

      <Battery x={221} y={392} soc={f?.soc ?? 0} minSoc={profile?.battery_min_soc ?? 0} flowW={battFlow} />
    </svg>
  );
}
