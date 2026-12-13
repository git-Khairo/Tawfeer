import { useEffect, useRef, useState } from "react";
import type { Controls, ControlsPatch, DecisionEntry, Frame, Message, Profile, RunInfo, Totals } from "./types";

const HISTORY = 96 * 3;
const DECISIONS = 60;

export interface LiveState {
  connected: boolean;
  run: RunInfo | null;
  profile: Profile | null;
  totals: Totals | null;
  history: Frame[];
  decisions: DecisionEntry[];
  controls: Controls | null;
}

const empty: LiveState = { connected: false, run: null, profile: null, totals: null, history: [], decisions: [], controls: null };

function apply(s: LiveState, m: Message): LiveState {
  switch (m.type) {
    case "snapshot":
      return { ...s, run: m.run, profile: m.profile, totals: m.totals, history: m.history, decisions: m.decisions, controls: m.controls };
    case "frame": {
      const history = [...s.history, m.frame].slice(-HISTORY);
      const last = s.decisions[s.decisions.length - 1];
      const decisions =
        !last || last.reason !== m.frame.reason
          ? [...s.decisions, { time: m.frame.time, reason: m.frame.reason, decision: m.frame.decision }].slice(-DECISIONS)
          : s.decisions;
      return { ...s, history, decisions, totals: m.totals, run: m.run };
    }
    case "run":
      return { ...s, run: m.run, totals: m.totals ?? s.totals };
    case "controls":
      return { ...s, controls: m.controls, decisions: m.event ? [...s.decisions, m.event].slice(-DECISIONS) : s.decisions };
  }
}

/** Live data from the backend. Messages are batched once per animation frame, so very fast runs stay smooth. */
export function useLive(): LiveState {
  const [state, setState] = useState<LiveState>(empty);
  const queue = useRef<Message[]>([]);
  const raf = useRef<number | null>(null);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let retry: number | undefined;
    let closed = false;

    let timer: number | undefined;
    const flush = () => {
      if (raf.current != null) cancelAnimationFrame(raf.current);
      window.clearTimeout(timer);
      raf.current = null;
      timer = undefined;
      const batch = queue.current;
      queue.current = [];
      if (batch.length) setState((s) => batch.reduce(apply, s));
    };

    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws`);
      ws.onopen = () => setState((s) => ({ ...s, connected: true }));
      ws.onmessage = (e) => {
        queue.current.push(JSON.parse(e.data) as Message);
        if (raf.current == null) {
          raf.current = requestAnimationFrame(flush);
          timer = window.setTimeout(flush, 250); // a hidden tab gets no animation frames
        }
      };
      ws.onclose = () => {
        setState((s) => ({ ...s, connected: false }));
        if (!closed) retry = window.setTimeout(connect, 1500);
      };
    };
    connect();
    return () => {
      closed = true;
      window.clearTimeout(retry);
      window.clearTimeout(timer);
      ws?.close();
      if (raf.current != null) cancelAnimationFrame(raf.current);
    };
  }, []);

  return state;
}

export async function api<T = unknown>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!r.ok) {
    const detail = await r.json().catch(() => ({}));
    throw new Error(detail.detail ?? `${r.status} ${r.statusText}`);
  }
  return r.json() as Promise<T>;
}

/** Change the live controls; only the fields given change. */
export function setControls(patch: ControlsPatch): Promise<Controls> {
  return api<Controls>("/api/sim/controls", patch);
}
