# EcoPulse

Solar reverse vending machine for Beni-Suef University (grant IEEE-R8SUP-2026/012).
One item in, computer vision identifies it, it is sorted to plastic (left) or metal (right), the app gives points.
Snapshot moved from the claude.ai Project "EcoPulse" on 28 Dec 2026.

## How to work with me
- Reply in Egyptian Arabic. Direct and professional, no sugarcoating; a bit of smart humor is fine when it fits.
- One consolidated deliverable, not scattered pieces.
- Update the existing design; never restart it from scratch.
- Never treat an unconfirmed component as purchased.
- Label every assumption, and use placeholders for unknown dimensions.

## Constraints
- Budget about 60,000 EGP: 30,000 structure + carpenter, 10,000 missing electronics and small parts,
  10,000 remaining invoices + transport, 10,000 reserve. Reuse hardware already bought.
- Full functional machine (mechanism, electrical, wooden structure), not only an enclosure or render.
- Built mainly from wood with locally available methods; avoid CNC unless clearly beneficial.
- Parametric, editable CAD (FreeCAD or equivalent).
- Site: most likely outdoors on campus, beside a building.

## Safety: open items, do not treat the design as ready
- Do not stand it outdoors powered: the simulated water test FAILS (water reaches electrical parts).
- Do not use the current battery pack until its capacity and BMS are proven (label says 100 Ah; weight suggests far less).
- Wind at 100 km/h is not a pass against the assumed wall-tie strength.
- Wiring is provisional, never powered, and not reviewed by an electrician.
- All stress, wind and water results are simplified simulations with assumed material strengths.

## Next
1. Freeze the 3D design.
2. Wiring/logic simulation: Wokwi for ESP32 logic (it has A4988, not DRV8825), KiCad for the schematic.
3. Waiting on: real purchased-part photos, exact models and measurements; battery weight and the shop's answer;
   bin size with lid off (before cutting); panel hole positions; controller terminals; Pi 5 yes/no and camera model;
   exact spot; carpenter quote; team OK on the tilting cradle.

## Files
- `docs/spec.md` (imported below): consolidated v3.1 spec. Main reference.
- `docs/components.md` (imported below): component list and unresolved conflicts.
- `docs/history.md`: earlier decisions, superseded designs, grant application. Read only when history matters.
- `cad/`: CAD source copy of 28 Dec 2026 (v3.1 plus the "Engineering CAD rebuild" additions). The online CAD is newer
  (29 Dec: Pi 5, fourth door, second fuse box); only its wires are here, in `electrical/kicad/cad_wires.json`. `main.asm.txt` is the top assembly,
  `*.part.txt` the parts, `*.tab.txt` build steps / wiring map / simulations, `FORMAT.md` the language reference.
- `firmware/`: Arduino `.ino` sketches (main, camera, part test), compiled with esp32 core 3.3.5, and `ecopulse_pi/` for the
  Raspberry Pi 5 (not confirmed). Never run on hardware.
  `sim/wokwi/sketch.ino` must stay a copy of `ecopulse_main.ino`. The camera board has a first
  recognition model (`ml/v1/README.md`, public photos only). The Pi program has none: its `classify()` answers NONE.
- `docs/energy-budget.md`: the one daily energy budget, written by `tools/energy_budget.py`. Calculated, not measured.
- `docs/points-code-spec.md`: the offline points code. `tools/points_code.py` is the reference; run
  `tools/check_points_code.py` after any change to the code in `ecopulse_main.ino`. Never put a real key in a file.
- `sim/host/run.py`: compiles the real sketches on a PC and runs them through 44 scenarios (doors, faults, power cuts,
  points sessions). Run it after any change to `firmware/ecopulse_main` or `ecopulse_test`.
- `sim/wokwi/`: ESP32 sketch and Wokwi circuit (logic only). Steps in its `README.md`.
- `electrical/`: wiring PDF and KiCad 7+ project, draft, never powered. `kicad/generate.py` writes the `.kicad_*` files,
  `kicad/check.py` compares the netlist with `cad_wires.json` and the sketch pins,
  `kicad/full_page.py` draws the one-page circuit from the netlist and traces it. Run all three after a change.
  `kicad/pack.py` writes the Arabic detail pages merged into `EcoPulse-electrical-pack.pdf`.
- `viewer/`: the older v3.1 3D viewer. `parts.json` is 1.8 MB of mesh data: query it with a script, never read it whole.
- `model/`: put the FreeCAD script (`source/model.py` from the v3.1 zip) here. It is not included in this snapshot.

## Tooling notes
- `cad/` uses the claude.ai CAD artifact's own "partdown" language. The kernel that builds it is not in this folder,
  so an edit here cannot be rebuilt or clash-checked locally. Say so when editing. `FORMAT.md` is reference only:
  its publishing steps apply to claude.ai.
- The FreeCAD script targets FreeCAD 1.0 `freecadcmd`. It does not include the Engineering CAD additions.
  Set env var `ECO` to an output folder containing `out/`, `brep/`, `mesh/` (its default is a Linux path).
- Online originals: viewer https://claude.ai/artifact/Qv8HYNmFuH4USvo6Wu2fc3 ,
  CAD (with STEP export) https://claude.ai/artifact/RSuUKXDGdA25sKba49SxxL

@docs/spec.md
@docs/components.md
