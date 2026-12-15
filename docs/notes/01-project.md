# The project

**Tawfeer (توفير, "saving")**: an AI system that lowers the electricity bill of Syrian homes that have **both
government electricity and solar panels** (with a battery and an inverter). University graduation (senior)
project, team of 4, **November 2026 – May 2027** (6 months). Repository: https://github.com/git-Khairo/Tawfeer
(branch `main`), local folder `~/Desktop/University/Tawfeer`.

## The Syrian situation it is built for
- Every home has government electricity, but it is **rationed** (التقنين): it comes and goes at changing times,
  with no fixed schedule.
- Homes also have solar panels, a battery and an inverter. It is **not just a solar project**: the point is the
  mix of sun, battery and rationed grid.
- The bill comes **every 2 months** (a "cycle") and has **price levels** (see 02-facts-and-numbers.md).
- Today the inverter usually charges the battery fully from the grid whenever electricity comes, without
  thinking about tomorrow's sun. That wastes money.

## How it saves money (4 ways)
1. Charge from the grid only what is needed (tomorrow is sunny: charge to 40% tonight, not 100%).
2. Move flexible devices (water heater, washing machine, pump) to sunny hours.
3. Stay in the cheaper price level (the bill is close to 300 kWh this cycle: use less grid).
4. Never waste sun (do not have the battery full at noon).

**Rule that never changes:** important devices (lights, fridge, router, medical devices) always stay on.
Savings come only from flexible devices and smart charging.

## Target customers
Homes first; then small shops, clinics, workshops and small factories (bigger bills).

## Business model (for the judges, not for the stakeholder)
The customer pays once for the device, then **30% of the money saved** on each bill. If the bill drops 20%,
our share is 30% × 20% ≈ 6% of the bill. If we save nothing, the customer pays nothing more. The saving is
proven by computing every cycle what the bill would have been with normal settings (Level 1 of the experiment).
The project is presented as a business with a marketing strategy.

## From one house to many (onboarding, added Dec 2026)
Problem raised by the owner: studying each house's wiring, installing and testing could take ~1 month per
house, and no two houses are wired alike. Solution (plan section 8): the real product is a small **ESP32
dongle on the inverter's RS485/RS232 (Modbus) port**: the inverter already measures everything and accepts
the settings the planner changes. About **30 minutes per house**: plug in, self-test, smart plugs on the
flexible devices + a questionnaire, 1–2 weeks watch-only mode, then control. CT clamps for unsupported
inverters. Grow through solar installers as partners. Nothing changes in the graduation project: the 12V model
stays the demo; an inverter adapter is one more version of the device interface.

## Team (Form 1, 12 Nov 2026; roles set by the owner 15 Dec 2026)
Official title (Form 1): **منظومة تحسين استهلاك الطاقة الكهربائية باستخدام الذكاء الاصطناعي** /
"AI-driven electrical energy optimization system". Year 5, AI specialisation, academic year 2026–2027.
Supervisor: الأستاذ الدكتور عمار لامع جوخدار.

| Person | Work |
|---|---|
| Yara Hasan (يارا حسان درويش) | Model 1 (solar forecast) |
| Yara Ali (يارا خضر علي) | Model 2 (consumption) and Model 5 (grid times) |
| Natalie (نتالي غيث حسين) | Model 3 (battery state) and the frontend (dashboard) |
| Mohammad Khair (محمد خير ماهر خليفة), owner | Backend, database, planner (PuLP); also hardware (ESP32) and Model 4 (confirmed 15 Dec 2026) |

Nobody on the team is strong in hardware; the owner does it. Small changes need no approval; big changes need
the supervisor's approval. Parts are easy to buy in the owner's city (Damascus).

## Timeline (months start on the 16th: M1 = 16 Nov)
- Hardware + website: buy parts, test sensors → ESP32 sends data, backend → grid relay, device switch →
  full loop on the 12V model → dashboard "money saved" → demo build.
- AI 1: weather data, first tests → fine-tune Moirai and MOMENT vs baselines → weekly retraining → results.
- AI 2: grid log, battery data → Model 5, Model 3 → battery calibration → results.
- AI 3: simulator, normal rules → planner with price levels → train Model 4 → the 5-level experiments.
- Everyone writes their thesis part as they go; business plan, thesis, demo at the end.

## The experiment (plan section 6)
Main question: how much does the AI lower the bill compared with a normal Syrian home today? Every method faces
exactly the same sun, consumption and power cuts, so the comparison runs in the simulator; the real 12V model
checks that the simulator is realistic and is the live demo.
Levels: 1 normal home · 2 planner with simple guesses · 3 planner with the AI models · 3b Model 4 · 4 planner that
knows the future. Measures: bill per cycle and saving %, grid kWh, important uptime, flexible delay, wasted sun,
lowest battery, prediction errors. Many test periods: sunny/cloudy, few/many grid hours, summer/winter.

## Brand
Logo: the letter ت (first letter of توفير), a teal bowl with its two dots as a rising sun. Colours: teal
`#0E5A52`, sun `#F2A516`, sand `#FBF6EC`. Files in `docs/brand/`.
