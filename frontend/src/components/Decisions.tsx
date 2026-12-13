import type { DecisionEntry } from "../types";
import { clock, parts } from "../format";

export default function Decisions({ items }: { items: DecisionEntry[] }) {
  const list = [...items].reverse();
  return (
    <section className="card decisions">
      <h2>What the brain decided, and why</h2>
      <div className="hint top">Your own changes are marked in orange.</div>
      {list.length === 0 && <div className="hint">Decisions appear here as the run goes.</div>}
      <ol>
        {list.map((d, i) => (
          <li key={`${d.time}-${i}`} className={[i === 0 ? "latest" : "", d.manual ? "manual" : ""].join(" ")}>
            <span className="when">{d.time ? `${parts(d.time).day}/${parts(d.time).m} ${clock(d.time)}` : "before start"}</span>
            <span className="why">{d.reason}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
