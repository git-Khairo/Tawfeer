# Frontend

React + TypeScript dashboard (Vite). Shows the live home: sun, panels, battery, grid, each device and the power
flowing between them, the circuit with every component and its volts and amps, the brain's decisions and
reasons, the bill, and the last 24 hours. Everything can be controlled live: a switch on every device, the
breakers, the sun, power cuts, the battery level, the brain's choices, and one 15-minute step at a time.
`http://localhost:5173/#circuit` opens the circuit view directly.

```bash
npm install
npm run dev        # http://localhost:5173 (the backend must run on port 8000)
npm run build      # type-check and build
```

| File | What it does |
|---|---|
| `src/useLive.ts` | WebSocket connection to the backend (batched per animation frame, so fast runs stay smooth), `setControls()` |
| `src/components/House.tsx` | The animated house (click a device to switch it off) |
| `src/components/Circuit.tsx` | One-line circuit diagram: every component, live V/A/W, clickable breakers and relays, sensors S1–S6 |
| `src/components/Controls.tsx` | Start / pause / one step / stop, home, brain, day, speed, home settings for the run |
| `src/components/DeviceSwitches.tsx` | Auto / On / Off and power for every device, schedule and job progress |
| `src/components/ControlPanel.tsx` | What-if (sun, grid, family use), breakers, battery level, brain overrides |
| `src/components/StepDetails.tsx` | The current step: energy flows, sensor readings, the brain's command, totals, price level |
| `src/components/Kpis.tsx`, `DayChart.tsx`, `Decisions.tsx`, `SummaryCard.tsx` | Numbers, chart, reasons, end-of-run summary |
