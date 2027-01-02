# Daily energy budget, without a Raspberry Pi (2 Jan 2027)

The one budget for the spec and the team's report. **Calculated, not measured.** No part has been powered.
The tables are written by `tools/energy_budget.py`: change a number there and run it. CI checks that this page and `docs/spec.md` agree with it.

Use the **expected** column. The high column shows how far off it could be if every assumption is wrong in the bad direction at once.

<!-- tables: written by tools/energy_budget.py -->
| Load | Used in the sum | Wh a day | High Wh | Where the number comes from |
|---|---|---|---|---|
| ESP32-S3-CAM: camera and its own Wi-Fi always on | 5 V, 300 mA (high 400) | 42.4 | 60.0 | ASSUMED, the largest load: measure it first |
| Main ESP32 board, Wi-Fi off | 5 V, 80 mA (high 120) | 11.3 | 18.0 | ASSUMED |
| LCD 1602 with backlight | 5 V, 30 mA (high 50) | 4.2 | 7.5 | Waveshare lists 26 mA for its module; ours may differ |
| 3 x HC-SR04 | 5 V, 45 mA (high 60) | 6.4 | 9.0 | ASSUMED 15 mA each, as if always measuring |
| JSN-SR04T | 5 V, 30 mA (high 40) | 4.2 | 6.0 | ASSUMED |
| Pull-ups, PC817, small parts | 5 V, 10 mA (high 20) | 1.4 | 3.0 | ASSUMED |
| 3 x metal sensor LJ12A3 | 12.8 V, 30 mA (high 60) | 9.2 | 18.4 | ASSUMED 10 mA each |
| 3 x DRV8825, motors off | 12.8 V, 15 mA (high 24) | 4.6 | 7.4 | TI data sheet: 5 mA typical, 8 mA maximum each (at 24 V) |
| Solar controller itself | 12.8 V, 20 mA (high 30) | 6.1 | 9.2 | ASSUMED |
| Motors | 15 W for 15 s an item (high 30 W, 25 s) | 12.5 | 83.3 | power ASSUMED, time from the simulation plus waiting |
| LED strip | 9 W for 1 s an item (high 15 W, 2.5 s) | 0.5 | 4.2 | power ASSUMED, time from the simulation |
| **Total** | 200 items a day (high 400) | **103** | **226** | |

| One 160 W panel | Wh a day | Load, times over | High load, times over |
|---|---|---|---|
| Clear day | 560 | 5.4 | 2.5 |
| Shaded half the day | 280 | 2.7 | 1.2 |
| Average December day | 200 | 1.9 | 0.9 |
| December, shaded half the day | 100 | 1.0 | 0.4 |
<!-- end of tables -->

## What this means
- **Measure the camera board first**: it is about 40% of the expected load, because its camera and Wi-Fi are on day and night.
- One panel covers the expected load with room to spare on a clear day, and only just breaks even on a December day with half the day in shade. The site needs a spot without shade.
- The motors draw current the whole time the port is open, not only while they move: one enable wire feeds all three drivers.
- Nights and cloudy days need a battery. **Do not count on the current one** until its capacity and BMS are proven, so no number of days is given here.

## Why the old numbers disagreed
| Source | Without a computer | With a Pi 5 |
|---|---|---|
| `docs/spec.md`, 28 Dec | 67 | 231 |
| Team report, Figure 4.3 | 67 | 249 |

Both started from 67 Wh. The figure's label says "Raspberry Pi 5 and fan" and the spec says only "a Pi 5", so the 18 Wh between them is most likely the fan. The working behind 67 was not found.
The new total is higher than 67 although the Pi is gone. What 67 included is not known, so the two cannot be compared line by line. The camera board alone, now running the recognition and on all day, is 42 Wh.
If an 80 mm fan is fitted anyway, add about 18 Wh.

## Assumptions
- Powered 24 hours a day. Every part marked ASSUMED is a typical figure from general knowledge, not from a data sheet or a meter.
- No computer: the camera board names the item. The Pi 5 is still drawn in the wiring as not confirmed.
- Motors: 1 A per coil (starting value in the wiring pack). Coil resistance of 17HS6001 and 17HS4401S was not found.
- 560 and 280 Wh per day come from the earlier spec, and match 160 W for 3.5 hours. Their working was not found either.
- December: 160 W x 1.97 hours x 0.65. The 1.97 kWh/m2 a day on flat ground is a published estimate for Beni-Suef, read in a search summary and not checked in the paper. 0.65 is ASSUMED for the PWM controller, heat and dust. The 15 degree tilt should add a little and is not counted.

## Measure first
With a USB or DC meter: the camera board, the 12 V current with the motors holding, and the solar controller alone. Then put the real numbers in `tools/energy_budget.py`.
