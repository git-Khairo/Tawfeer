export function watts(w: number): string {
  const a = Math.abs(w);
  if (a >= 1000) return `${(w / 1000).toFixed(a >= 10000 ? 0 : 1)} kW`;
  if (a >= 10) return `${Math.round(w)} W`;
  return `${w.toFixed(1)} W`;
}

export function kwh(v: number): string {
  if (v > 0 && v < 1) return `${Math.round(v * 1000)} Wh`; // the 12V model works in watt-hours
  return v >= 100 ? `${Math.round(v)} kWh` : `${v.toFixed(1)} kWh`;
}

export function money(v: number): string {
  return Math.round(v).toLocaleString("en-US");
}

export function pct(v: number | null | undefined, digits = 0): string {
  return v == null ? "—" : `${v.toFixed(digits)}%`;
}

const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// Times from the backend are local Damascus time without a zone: read the parts directly.
export function parts(iso: string) {
  const [d, t] = iso.split("T");
  const [y, m, day] = d.split("-").map(Number);
  const [hh, mm] = t.split(":").map(Number);
  const weekday = new Date(Date.UTC(y, m - 1, day)).getUTCDay();
  return { y, m, day, hh, mm, hour: hh + mm / 60, weekday };
}

export function clock(iso: string): string {
  const p = parts(iso);
  return `${String(p.hh).padStart(2, "0")}:${String(p.mm).padStart(2, "0")}`;
}

export function dateLabel(iso: string): string {
  const p = parts(iso);
  return `${days[p.weekday]} ${p.day} ${months[p.m - 1]} ${p.y}`;
}

export function pretty(name: string): string {
  const s = name.replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}
