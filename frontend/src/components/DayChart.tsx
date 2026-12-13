import type { Frame } from "../types";
import { clock, watts } from "../format";

const W = 900, H = 230, L = 52, R = 44, T = 14, B = 26;

/** The last 24 hours: sun, home use, grid energy, grid-on periods and the battery level. */
export default function DayChart({ history }: { history: Frame[] }) {
  const data = history.slice(-96);
  if (data.length < 2) return <div className="chart-empty">The last 24 hours appear here once the run starts.</div>;
  const home = data.map((f) => f.important_w + f.flexible_w - f.unserved_important_w);
  const maxW = Math.max(100, ...data.map((f) => f.solar_w), ...home, ...data.map((f) => f.grid_w)) * 1.1;
  const x = (i: number) => L + (i / 95) * (W - L - R);
  const y = (w: number) => T + (1 - w / maxW) * (H - T - B);
  const ys = (s: number) => T + (1 - s) * (H - T - B);
  const line = (vals: number[], f: (v: number) => number) => vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${f(v).toFixed(1)}`).join(" ");
  const solar = data.map((f) => f.solar_w);
  const area = `${line(solar, y)} L${x(data.length - 1)} ${y(0)} L${x(0)} ${y(0)} Z`;
  const ticks = [0, 0.5, 1].map((k) => k * maxW);
  const stepW = (W - L - R) / 95;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart">
      {data.map((f, i) => (f.grid_available ? <rect key={i} x={x(i) - stepW / 2} y={T} width={stepW + 0.5} height={H - T - B} fill="#E1ECF4" /> : null))}
      {ticks.map((v) => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#E3E8E7" />
          <text x={L - 6} y={y(v) + 4} textAnchor="end" className="axis">{watts(v)}</text>
        </g>
      ))}
      {[0, 0.5, 1].map((s) => (
        <text key={s} x={W - R + 6} y={ys(s) + 4} className="axis" fill="#2E9E6B">{Math.round(s * 100)}%</text>
      ))}
      <path d={area} fill="#F2A516" opacity={0.28} />
      <path d={line(solar, y)} stroke="#F2A516" strokeWidth={2} fill="none" />
      <path d={line(home, y)} stroke="#0A423C" strokeWidth={2.2} fill="none" />
      <path d={line(data.map((f) => f.grid_w), y)} stroke="#4D7EA8" strokeWidth={1.8} strokeDasharray="5 4" fill="none" />
      <path d={line(data.map((f) => f.soc), ys)} stroke="#2E9E6B" strokeWidth={2} fill="none" />
      {data.map((f, i) => (i % 16 === 0 ? <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="axis">{clock(f.time)}</text> : null))}
    </svg>
  );
}

export function ChartLegend() {
  return (
    <div className="legend">
      <span><i style={{ background: "#F2A516" }} />Sun available</span>
      <span><i style={{ background: "#0A423C" }} />Home use</span>
      <span><i className="dash" style={{ borderColor: "#4D7EA8" }} />From the grid (billed)</span>
      <span><i style={{ background: "#2E9E6B" }} />Battery level (right)</span>
      <span><i style={{ background: "#E1ECF4" }} className="box" />Grid is on</span>
    </div>
  );
}
