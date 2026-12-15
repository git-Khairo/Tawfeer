# History (session by session)

- **2026-11-16** Understood the idea (Syrian homes: sun + battery + rationed grid; bill levels per 2-month cycle;
  30% of savings business model). Wrote the project plan (English + Arabic PDFs) and the logo/brand.
  Explained Phase 1, designed and built the simulator (Damascus home, real weather, normal home brain). Commit
  `709e741`.
- **2026-11-17** Stakeholder summary PDF (no timeline, no money; components and models added). Multi-agent
  re-check of all settings against real sources: official tariff, redenomination, light-use home, grid hours,
  corrected 12V parts; 12V charger path, unpausable jobs, real tariff, more tests. Commits `62438ff`, `6ed5a79`.
- **2026-11-25** Project analysed again; explained "every 15 minutes" (fresh predictions + new plan) vs "every week"
  (retraining). Pushed to GitHub `git-Khairo/Tawfeer`.
- **2026-12-07** Initial graduation report in Arabic with the competitor study, requirements and redrawn diagrams;
  fixed the use case "retrain" include. Commits `d039bc7`, `fa071df`.
- **2026-12-09** Onboarding problem (a month per house) → inverter dongle solution, added to the plans (section 8);
  report change reverted; report diagrams made portrait; report rebuilt (36 pages). Commit `51fdde6`.
- **2026-12-12** Wokwi/ThingsBoard rejected; built the live simulation: step-by-step engine, virtual ESP32
  (`simulator/live.py`), FastAPI backend, React animated house, tests proving live = batch.
- **2026-12-13** Live run shown. Then: full control (device switches, breakers, what-if, battery level, brain
  overrides, one-step), circuit view with components and sensors, simulated sensors, start settings, step details,
  one README per AI model in `ai/`, these notes. Tariff confirmed (300 kWh at 600, above at 1,400).
  Commit `c89ed75` (pushed 14 Dec).
- **15 Dec 2026**: Form 2 filled from Form 1 (names, title) and the project files; team roles recorded in 01-project.md.
- **15 Dec 2026**: Form 2 changed on request: page 1 only points to the attachments for users, requirements and tools; new users attachment; the Gantt chart now runs 1 Dec 2026 – 31 May 2027 (checkpoints 31 Jan, 31 Mar, 30 Apr).
