// The messages the backend sends over the WebSocket (see backend/hub.py).

export interface Decision {
  grid_charge_w: number;
  use_grid_for_loads: boolean;
  run_jobs: string[];
  reason: string;
}

export interface Frame {
  time: string;
  irradiance_wm2: number;
  temp_c: number;
  solar_w: number;
  important_w: number;
  grid_available: boolean;
  flexible_w: number;
  flexible_requested_w: number;
  solar_to_home_w: number;
  solar_to_battery_w: number;
  solar_wasted_w: number;
  battery_to_home_w: number;
  grid_to_home_w: number;
  grid_to_battery_w: number;
  grid_loss_w: number;
  grid_w: number;
  unserved_important_w: number;
  unserved_flexible_w: number;
  soc: number;
  reason: string;
  step: number;
  steps: number;
  devices: Record<string, number>;
  flexible: Record<string, number>;
  jobs?: JobInfo[];
  sensors?: Sensors;
  decision: Decision;
}

export interface JobInfo {
  device: string;
  remaining_wh: number;
  energy_wh: number;
  deadline: string;
  preferred_start: string;
  started: boolean;
}

/** What the ESP32's sensors would read in this step (simulator/sensors.py). */
export interface Sensors {
  pv_v: number;
  pv_a: number;
  battery_v: number;
  battery_a: number;
  battery_temp_c: number;
  grid_v: number;
  grid_a: number;
  load_v: number;
  load_a: number;
  lux: number;
  air_temp_c: number;
}

export type Mode = "auto" | "on" | "off";

/** The person's live controls (backend/hub.py default_controls). */
export interface Controls {
  devices: Record<string, { mode: Mode; power_w: number | null }>;
  grid: "auto" | "on" | "off";
  sun_pct: number;
  load_pct: number;
  pv_breaker: boolean;
  battery_breaker: boolean;
  grid_breaker: boolean;
  set_soc: number | null;
  set_soc_id: number;
  brain: { grid_charge: "auto" | "force" | "never"; grid_charge_w: number | null; home_supply: "auto" | "grid" | "battery" };
}

export interface ControlsPatch {
  devices?: Record<string, { mode?: Mode; power_w?: number; reset_power?: boolean }>;
  grid?: Controls["grid"];
  sun_pct?: number;
  load_pct?: number;
  pv_breaker?: boolean;
  battery_breaker?: boolean;
  grid_breaker?: boolean;
  battery_pct?: number;
  brain_grid_charge?: Controls["brain"]["grid_charge"];
  brain_grid_charge_w?: number;
  brain_home_supply?: Controls["brain"]["home_supply"];
  reset?: boolean;
}

export interface Circuit {
  kind: "hybrid_inverter" | "dc_12v";
  battery_chemistry: string;
  battery_nominal_v: number;
  pv_vmp_v: number;
  grid_v: number;
  ac_v: number | null;
  labels?: Record<string, string>;
  sensors?: Record<string, string>;
}

export interface Totals {
  steps: number;
  hours: number;
  grid_kwh: number;
  grid_to_battery_kwh: number;
  solar_kwh: number;
  solar_used_kwh: number;
  solar_wasted_kwh: number;
  solar_used_pct: number | null;
  battery_to_home_kwh: number;
  home_kwh: number;
  important_served_pct: number | null;
  unserved_important_kwh: number;
  unserved_flexible_kwh: number;
  grid_on_hours: number;
  lowest_soc: number | null;
  cycle: number;
  cycle_kwh: number;
  bill_cycle: number;
  bill_total: number;
  currency: string;
}

export type Summary = Record<string, number | string | boolean>;

export interface RunInfo {
  device_id: string;
  kind: string;
  status: "idle" | "starting" | "running" | "paused" | "finished" | "stopped";
  scenario: string | null;
  controller: string;
  start: string | null;
  days: number | null;
  step: number;
  steps: number | null;
  speed: number | null;
  paused: boolean;
  summary: Summary | null;
  settings?: Record<string, number>;
}

export interface DeviceInfo {
  name: string;
  power_w: number;
  windows?: number[][];
  hours_per_run?: number;
  preferred_hour?: number;
  earliest_hour?: number;
  deadline_hour?: number;
  every_days?: number;
  interruptible?: boolean;
}

export interface Profile {
  scenario: string;
  description: string;
  pv_rated_w: number;
  battery_capacity_wh: number;
  battery_min_soc: number;
  battery_max_soc?: number;
  battery_max_charge_w?: number;
  battery_max_discharge_w?: number;
  grid_charger_max_w: number;
  grid_max_w?: number | null;
  grid_loads_via_charger?: boolean;
  grid_pattern?: { on_hours: number; off_hours: number; skip_probability: number } | null;
  important_devices: DeviceInfo[];
  flexible_devices: DeviceInfo[];
  circuit?: Circuit;
  step_minutes?: number;
  battery_initial_soc?: number;
  tariff?: { tiers: { up_to_kwh: number | null; price_per_kwh: number }[]; currency: string; cycle_days: number };
}

export interface DecisionEntry {
  time: string | null;
  reason: string;
  decision?: Decision;
  manual?: boolean;
}

export interface Options {
  scenarios: { name: string; description: string; start: string; days: number; settings: Record<string, number | null> }[];
  controllers: string[];
  weather_from: string;
  weather_to: string;
}

export type Message =
  | { type: "snapshot"; run: RunInfo; profile: Profile | null; totals: Totals; history: Frame[]; decisions: DecisionEntry[]; controls: Controls }
  | { type: "controls"; controls: Controls; event: DecisionEntry | null }
  | { type: "frame"; frame: Frame; totals: Totals; run: RunInfo }
  | { type: "run"; run: RunInfo; totals?: Totals };
