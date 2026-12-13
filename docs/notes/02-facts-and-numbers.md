# Facts and numbers

## Electricity tariff: CONFIRMED
- Household tariff in force since **1 Nov 2025** (Ministry of Energy decision, 30 Oct 2025; SANA, 15 Aug 2026).
- Per 2-month cycle: **the first 300 kWh cost 600 SYP each; every kWh above 300 costs 1,400 SYP.**
  Confirmed by the owner on 13 Dec 2026: only the kWh above 300 cost 1,400 (not the whole bill).
- In new pounds: 6 and 14 new SYP. Homes without a meter are billed 400 kWh.
- In code: `core/tariff.py` (tiers per cycle), in every scenario's `tariff:` section; `placeholder: false`.
- The live dashboard shows the price level now and how many kWh are left at 600.

## Currency
- The Syrian pound was **redenominated on 1 Jan 2026: 100 old SYP = 1 new SYP**.
- The project keeps amounts in **old SYP** (`currency: old SYP`). Always say which pound an amount is in.

## Bills (from the owner)
- A typical home: **2–3 million (old) SYP per cycle**. A small factory or workshop: **30–50 million**.
- The owner can provide a real bill later (needed to calibrate the example home).

## The example home (`simulator/scenarios/damascus_home.yaml`)
- 4.4 kW panels (8 × 550 W), 10 kWh LiFePO4 battery (51.2 V), 2.4 kW grid charger, 5 kVA hybrid inverter.
- **Light use**: about 15–16 kWh a day, no air conditioner or electric heater, so its bill is about
  0.55–0.75 million old SYP per cycle: **3–4 times below** the typical 2–3 million. Do not call it "typical"
  until it is calibrated to a real bill (kWh per cycle). Adding seasonal AC/heating cuts July wasted sun from
  about 70% to about 48%.
- Numbers marked GUESS in the YAML are placeholders until a real home's system and bill are known.

## Grid hours (rationing)
- Simulator default: **2 h on / 4 h off** with ±0.5 h jitter and 10% of "on" periods that never come
  (about 7 h a day): matches Damascus in late 2025.
- 2026 reports: more hours (12–20 h a day at times), then more rationing after the **gas-pipeline blast on
  30 Sep 2026**. The real grid log (`grid.log`) must replace the pattern once it covers a few weeks.

## Weather data
- Real hourly Damascus weather **2022-01-01 to 2024-12-31** from Open-Meteo: `data/weather/damascus_2022_2024.csv`
  (`scripts/download_weather.py`). Live runs must pick days inside this range.
- Location used: 33.51 N, 36.29 E, UTC+3 all year.

## Results seen so far (normal home brain, light-use home)
- July 2024, 2 days: by ~09:15 the battery is full and ~1.5 kW of sun is unused at midday; about 29 kWh of sun
  wasted in 1.8 days, while the grid still charges the battery at night. This is the story the AI must fix.
- These are simulator numbers for the uncalibrated home; real results come from the experiments.
