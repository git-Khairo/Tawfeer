// Small device pictures for the house tiles (26 x 26 units).

const INK_ON = "#7A4E00";
const INK_OFF = "#9AA5A3";

export function DeviceIcon({ name, on }: { name: string; on: boolean }) {
  const c = on ? INK_ON : INK_OFF;
  const glow = on ? "#F2A516" : "none";
  const n = name.toLowerCase();
  const common = { stroke: c, strokeWidth: 2, fill: "none", strokeLinecap: "round" as const, strokeLinejoin: "round" as const };

  if (n.includes("light") || n.includes("lamp"))
    return (
      <g {...common}>
        <path d="M13 3a7 7 0 0 0-4 12.7V19h8v-3.3A7 7 0 0 0 13 3z" fill={on ? "#FFD966" : "none"} />
        <path d="M10 22h6" />
        {on && <path d="M3 9h-2M25 9h-2M5 2l1.5 1.5M21 2l-1.5 1.5" stroke={glow} />}
      </g>
    );
  if (n.includes("fridge"))
    return (
      <g {...common}>
        <rect x="6" y="2" width="14" height="22" rx="2" />
        <path d="M6 10h14M9 5v3M9 13v4" />
      </g>
    );
  if (n.includes("tv") || n.includes("laptop"))
    return (
      <g {...common}>
        <rect x="2" y="4" width="22" height="14" rx="2" fill={on ? "#CFE6F5" : "none"} />
        <path d="M9 22h8M13 18v4" />
      </g>
    );
  if (n.includes("kitchen"))
    return (
      <g {...common}>
        <path d="M4 11h18v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z" />
        <path d="M2 11h22M10 7q1-2 0-4M15 7q1-2 0-4" stroke={on ? glow : c} />
      </g>
    );
  if (n.includes("heater"))
    return (
      <g {...common}>
        <rect x="7" y="2" width="12" height="22" rx="6" />
        <path d="M13 9q-3 4 0 7q3-3 0-7z" fill={on ? "#F28C28" : "none"} stroke={on ? "#D9480F" : c} />
      </g>
    );
  if (n.includes("wash"))
    return (
      <g {...common}>
        <rect x="4" y="2" width="18" height="22" rx="2" />
        <circle cx="13" cy="14" r="6" className={on ? "spin" : undefined} strokeDasharray={on ? "5 3" : undefined} />
        <path d="M7 5h4" />
      </g>
    );
  if (n.includes("pump"))
    return (
      <g {...common}>
        <path d="M13 3q-7 9-7 13a7 7 0 0 0 14 0q0-4-7-13z" fill={on ? "#9CCBEA" : "none"} />
      </g>
    );
  if (n.includes("fan"))
    return (
      <g {...common} className={on ? "spin" : undefined}>
        <circle cx="13" cy="13" r="2" />
        <path d="M13 11q-1-8 5-8q2 6-5 8zM15 14q7 3 4 8q-6-1-4-8zM11 14q-6 5-9 0q3-5 9 0z" fill={on ? "#CFE6F5" : "none"} />
      </g>
    );
  if (n.includes("router") || n.includes("charger"))
    return (
      <g {...common}>
        <rect x="3" y="15" width="20" height="8" rx="2" />
        <path d="M7 11a8 8 0 0 1 12 0M10 8a12 12 0 0 1 6 0" stroke={on ? glow : c} />
      </g>
    );
  if (n.includes("daytime"))
    return (
      <g {...common}>
        <circle cx="13" cy="13" r="5" fill={on ? "#FFD966" : "none"} />
        <path d="M13 2v3M13 21v3M2 13h3M21 13h3M5 5l2 2M19 19l2 2M5 21l2-2M19 7l2-2" />
      </g>
    );
  // inverter, ESP32, standby and anything else: a chip
  return (
    <g {...common}>
      <rect x="6" y="6" width="14" height="14" rx="2" />
      <path d="M10 2v4M16 2v4M10 20v4M16 20v4M2 10h4M2 16h4M20 10h4M20 16h4" />
    </g>
  );
}
