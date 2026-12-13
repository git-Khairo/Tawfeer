# The 12V prototype

A small, safe 12 V model of a Syrian home: no 220 V anywhere. Parts are easy to buy in Damascus. The owner
builds it (no hardware expert on the team). Firmware: ESP32, C++ (Arduino with PlatformIO), `firmware/`.

## What plays what
| Real home | 12V model |
|---|---|
| Solar panels | one 20 W, 12 V panel |
| Battery bank | **12 V 7 Ah** sealed lead-acid (SLA/AGM) (4.5 Ah could not keep the lamp and ESP32 on through a night) |
| Government electricity | a ~19 V laptop adapter |
| Power cuts | a relay the ESP32 switches |
| Inverter charging from the grid | **XL4015** buck module (limited to ~0.5 A), switched by **relay channel 2 on its + side** |
| Important device | 12 V LED lamp, **1 W** (from ~1.5 W the battery hits its 50% floor on long winter cuts) |
| Flexible device | small 12 V fan (~3 W) |
| Electricity meter (the bill) | INA219 on the 19 V "grid" side |
| Smart controller | ESP32 DevKit + the laptop running the AI |

## Parts list (corrected 2026-11-17; the plan PDFs still show some old items)
20 W panel · 10 A 12 V **negative-ground** PWM charge controller (photo of its label before wiring) · 12 V 7 Ah
SLA · 2 × ESP32 DevKit V1 (one spare) · 5 × INA219 (solar, battery, devices, grid, spare) · BH1750 light sensor
(**MTreg = 31 + a diffuser**, or it saturates in full sun) · BME280 (temperature, humidity) · DS18B20 probe + 4.7 kΩ
(battery temperature) · DS3231 clock (optional) · LM2596 (12 V → 5 V for the ESP32) · ~19 V laptop adapter ·
XL4015 · **2-channel relay** module · MOSFET modules (AOD4184 or similar) for devices · 2 × 3 A Schottky diodes ·
LED lamp 1 W · 12 V fan · fuse holders + fuses · wires, terminal blocks, breadboard, multimeter.

## Wiring rules
- Relay channel 2 switches the XL4015 on its **+ side**. Switching it on the low side bypasses its current-sense
  resistor.
- The XL4015's **input negative must stay off the common ground**.
- Fuses: **3 A battery, 2 A panel, 1 A grid (19 V side)**.
- The PWM controller must be negative ground.
- Battery current never goes through the breadboard (signals only). Check every voltage with the multimeter
  before connecting the ESP32.
- Lead-acid: do not discharge below ~50% (`min_soc: 0.5` in `model_12v.yaml`).

## Safety logic
The ESP32 keeps its own simple safety rules, so it stays safe if the laptop or Wi-Fi stops. Commands from the
backend expire after 1 minute if not renewed; then it runs its copy of Model 4 or the fixed rules.

## The simulator twin
`simulator/scenarios/model_12v.yaml` models exactly this board (charger efficiency 0.87, the 7 W shared grid path,
standby use of the controller, LM2596 and LEDs as a GUESS to measure once built). The circuit view labels match
the parts above, so the dashboard can show the simulator and the real board side by side later.
