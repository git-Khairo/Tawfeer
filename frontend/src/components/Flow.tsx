// Animated wires shared by the house picture and the circuit diagram.

export const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));

/** A wire: a dim base line plus moving dashes whose speed and width follow the power. */
export function Flow({ d, w, scale, color, reverse = false, off = false, thin = false }: {
  d: string; w: number; scale: number; color: string; reverse?: boolean; off?: boolean; thin?: boolean;
}) {
  const f = clamp(Math.abs(w) / scale);
  const active = Math.abs(w) > 0.05 && !off;
  const base = thin ? 3 : 6;
  return (
    <g>
      <path d={d} className="wire" strokeWidth={base} stroke={off ? "#B4BDBB" : "#C9D3D1"} strokeDasharray={off ? "6 6" : undefined} />
      {active && (
        <path
          d={d}
          className="flow"
          stroke={color}
          strokeWidth={(thin ? 2 : 3) + (thin ? 4 : 7) * Math.sqrt(f)}
          style={{ animationDuration: `${1.9 - 1.4 * Math.sqrt(f)}s`, animationDirection: reverse ? "reverse" : "normal" }}
        />
      )}
    </g>
  );
}

export function Label({ x, y, text, color, anchor = "middle", size }: {
  x: number; y: number; text: string; color: string; anchor?: "start" | "middle" | "end"; size?: number;
}) {
  return (
    <text x={x} y={y} textAnchor={anchor} className="flow-label" fill={color} style={size ? { fontSize: size } : undefined}>
      {text}
    </text>
  );
}
