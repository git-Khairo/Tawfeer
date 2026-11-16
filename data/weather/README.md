# Weather data

`damascus_2022_2024.csv`: hourly weather for Damascus (33.51 N, 36.29 E), local time (Asia/Damascus, UTC+3).

| Column | Meaning |
|---|---|
| `time` | Local time. Radiation values are the average over the hour **before** this time. |
| `ghi_wm2` | Sunlight on flat ground (W/m²) |
| `gti_wm2` | Sunlight on panels tilted 30° to the south (W/m²). The simulator uses this one. |
| `temp_c` | Air temperature (°C) |
| `cloud_pct` | Cloud cover (%) |

Source: [Open-Meteo](https://open-meteo.com/) historical weather archive, licence CC BY 4.0.
Re-download or download another period/city with `scripts/download_weather.py`.
