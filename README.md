# EcoPulse

A solar-powered reverse vending machine for Beni-Suef University. Put in one plastic bottle or metal can: a camera identifies it, the machine drops it into the right bin, and you earn points.

Supported by the IEEE Region 8 Sustainable Universities Program (IEEE-R8SUP-2026/012).

![EcoPulse kiosk, closed and with the front removed](docs/images/kiosk.png)

*3D model v3.1. Left: closed. Right: front removed, with the tilting cradle above the plastic (left) and metal (right) bins.*

> [!WARNING]
> **Design stage. Nothing has been built or powered yet.** The wiring has not been reviewed by an electrician, and the simulated rain test fails: water reaches electrical parts. Do not build or power anything from these files as they are.

## How it works

1. A distance sensor sees someone in front, and the shutter opens.
2. One item goes into a V-shaped cradle, and the shutter closes.
3. The camera and three metal sensors check the item.
4. The cradle tips left for plastic or right for metal. Anything unclear is given back.
5. The display shows a signed 10-digit code for the whole visit. You will type it in the web app, which is planned, to get the points. The machine needs no internet ([how it works](docs/points-code-spec.md)).

## Status

| Part | State |
|---|---|
| 3D design | v3.1 drawn, not frozen |
| Controller logic (ESP32) | Runs in the Wokwi simulator, not on hardware |
| Wiring schematic | Draft 0.3, waiting for an electrician |
| Weather protection | Fails the simulated rain test; fixes proposed |
| Firmware | Four ESP32 sketches compile, Raspberry Pi program tested with a pretend camera; not run on hardware |
| Recognition model and app | Not started in this repository |

## Try it

- **Simulation:** follow [`sim/wokwi/README.md`](sim/wokwi/README.md) (Arabic) to run the controller in your browser, or watch [one full plastic cycle](sim/wokwi-plastic-cycle.mp4).
- **Firmware:** four Arduino sketches (`.ino`) and a Raspberry Pi program with steps in [`firmware/README.md`](firmware/README.md) (Arabic).
- **Wiring:** read the [electrical pack](electrical/EcoPulse-electrical-pack.pdf) (drawings plus Arabic connection tables), the [full circuit on one page](electrical/EcoPulse-full-circuit.pdf), the [detailed sheets](electrical/EcoPulse-wiring.pdf), or `electrical/kicad/EcoPulse.kicad_pro` in KiCad 7 or later.
- **3D viewer:** run the command below, then open <http://localhost:8000>. It needs an internet connection.

```bash
python3 -m http.server 8000 --directory viewer
```

## What is in the repository

| Folder | Contents |
|---|---|
| [`docs/`](docs) | [Specification](docs/spec.md), [component list](docs/components.md), [energy budget](docs/energy-budget.md) and design history |
| [`cad/`](cad) | CAD source of 28 Dec 2026, build steps, and wind and water simulations |
| [`electrical/`](electrical) | Wiring PDF and KiCad project |
| [`firmware/`](firmware) | Arduino sketches (main controller, camera board, wiring test, key setup) and the Raspberry Pi program |
| [`tools/`](tools) | Points code reference in Python, test vectors and the check against the firmware |
| [`sim/`](sim) | ESP32 sketch, Wokwi circuit, recordings and a PC test of whole visits |
| [`viewer/`](viewer) | 3D viewer of the older v3.1 model |
| [`model/`](model) | Reserved for the FreeCAD script, not added yet |

## Main hardware

ESP32 controller, ESP32-S3-CAM camera board, Raspberry Pi 5 (not confirmed), three stepper motors with DRV8825 drivers, four ultrasonic distance sensors, three metal sensors, a 160 W solar panel and a 12.8 V battery, in a plywood body of 1000 x 820 x 1900 mm. Some parts are not confirmed yet; see the [component list](docs/components.md).

## بالعربي

EcoPulse ماكينة بتشتغل بالطاقة الشمسية لجامعة بني سويف. بتحط فيها إزازة بلاستيك أو علبة معدن، الكاميرا تتعرف عليها، والماكينة تنزلها في السلة الصح وتحسبلك نقط.

المشروع لسه في مرحلة التصميم: الكود شغال على المحاكي بس، ومفيش حاجة اتبنت أو اتوصلت بالكهربا. متنفذش أي توصيل من الملفات دي قبل ما كهربائي يراجعه.

## License

Copyright (c) 2026 Mo-Medhat-1 (EcoPulse project). All rights reserved. You may view the files, but you may not copy, modify, publish or build from them without written permission. See [`LICENSE`](LICENSE).
