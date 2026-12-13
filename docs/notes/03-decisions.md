# Decisions (with dates and reasons)

Newest at the bottom. When a decision is reversed, add a new line; do not delete the old one.

| Date | Decision | Why |
|---|---|---|
| 2026-11-16 | The project is about **sun + battery + rationed government grid**, not solar alone. Goal: lower the bill by optimizing when each source is used. | It reflects the Syrian situation: every home has both. |
| 2026-11-16 | Business model: device payment + **30% of the money saved**. | Customer pays only if we save. |
| 2026-11-16 | Build a **safe 12V model** of a home (no 220 V anywhere) instead of touching a real home's wiring. | Safety; nobody on the team is a hardware expert. |
| 2026-11-16 | **Simulator first** (Phase 1), with the same brain interface the real system uses (`decide(Observation) -> Decision`). | Fair, repeatable experiments; what is tested is what runs on the hardware. |
| 2026-11-16 | Laptop + HTTP first; Raspberry Pi and MQTT later (the AI study said ESP32 + Raspberry Pi + MQTT). | Three foundation models need a lot of memory; simpler to start. |
| 2026-11-17 | The stakeholder summary leaves out the timeline and the business model; it focuses on the approach, the technology, the models and the flow (with the components). | Business and "turn it into a business" parts are for the judges, not the stakeholder. |
| 2026-11-17 | 12V parts corrected: **12 V 7 Ah** battery (4.5 Ah could not last the night), **1 W** LED lamp, 2-channel relay (channel 2 switches the XL4015 on its + side), fuses 3 A battery / 2 A panel / 1 A grid side, BH1750 with MTreg 31 + diffuser, negative-ground PWM controller. | Found by checking the settings against real parts (see 06-hardware-12v.md). |
| 2026-11-17 | The tariff in the scenarios is the official one, not a placeholder; amounts in **old SYP**. | Verified against the ministry decision and SANA. |
| 2026-11-25 | Repository on GitHub: `git-Khairo/Tawfeer`. Work goes step by step. | — |
| 2026-12-07 | Initial graduation report in **Arabic** (Word), from the university template, with the competitor study, functional and non-functional requirements and the team's diagrams (redrawn by us). | University requirement. |
| 2026-12-09 | Onboarding solution (inverter dongle, ~30 min per house) added to the **project plans** (section 8), **not** to the report (the report change was reverted on request). | The owner changed their mind for the report only. |
| 2026-12-09 | All report diagrams **portrait** (vertical). | The report will be printed. |
| 2026-12-12 | **No Wokwi, no ThingsBoard.** Wokwi simulates firmware, not power physics; ThingsBoard duplicates our FastAPI + React. The simulation stays in **Python** with a React visual. | Reliability for the professors: real weather, tested physics, fair baselines, reproducible runs, later checked against the 12V prototype. |
| 2026-12-12 | **Live mode**: the simulator acts as a virtual ESP32 talking HTTP/JSON to FastAPI; the brain runs on the backend; the dashboard watches over a WebSocket. A live run gives exactly the batch numbers (tested). | The real ESP32 will use the same API, so backend and dashboard need no change. |
| 2026-12-13 | The live simulation is **fully controllable**: a switch (Auto/On/Off + power) on every device, breakers (panels, battery, grid), what-if controls (sun %, force grid on / cut it, family use %), set the battery level, override the brain (grid charging, home supply), pause and **step one 15-minute step**, start settings (battery size and start level, panels, charger, grid hours, seed). | The owner wants to control everything and show the process in detail. |
| 2026-12-13 | A **circuit view** shows every component (panels, breakers, MPPT/PWM, DC bus, battery + BMS, charger/XL4015, inverter, transfer switch, meter, main breaker, a relay per device, ESP32) with live volts, amps and watts and six simulated sensors S1–S6. | Same reason; it also prepares the real wiring. |
| 2026-12-13 | One folder per AI model in `ai/`, each with a README saying what to build. | Clear work split for the three AI teammates. |
| 2026-12-13 | **Tariff confirmed by the owner**: first 300 kWh at 600 SYP each, only the kWh above 300 at 1,400. | Was the last open question about the bill. |
| 2026-12-13 | Project knowledge lives in `docs/notes/` and is updated with every change. | So the project never depends on a chat history. |
