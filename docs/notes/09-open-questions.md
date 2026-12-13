# Open questions and waiting items

| Item | Waiting for | Why it matters |
|---|---|---|
| A real bill (kWh per cycle) and the home's devices | Owner | Calibrate `damascus_home.yaml`; until then it is a light-use example, not "typical". |
| Real grid log (start/end of every "on" period, whole days) | Owner / team | Replace the 2 h on / 4 h off guess; Model 5 must be judged on real data. |
| The real home's system (panels, battery, inverter model, charger current) | Owner | Replace the GUESS values. |
| 12V board measurements (standby use, charger efficiency) | Owner, once built | Check the simulator against reality. |
| Planner and AI brains | AI team | Levels 2–4 of the experiment. |
| PostgreSQL for readings, decisions, bills | Owner (backend) | History beyond 3 days; weekly retraining data. |
| ESP32 firmware with the same device API | Owner | Replace the virtual ESP32. |
| Plan PDFs: update the 12V parts | Whoever regenerates them | They still show 4.5 Ah, 2–3 W lamp, 1-channel relay. |
| Exact MOMENT model name in the thesis | AI person 1 | Examiners may ask. |
