# EcoPulse kiosk v3.1: consolidated spec (provisional, 28 Dec 2026)

In this folder: CAD source is in `cad/` (includes the Engineering CAD additions).
The FreeCAD script (v3.1 copy in the delivered zip) does NOT have those additions.
Online: viewer https://claude.ai/artifact/Qv8HYNmFuH4USvo6Wu2fc3 , CAD https://claude.ai/artifact/RSuUKXDGdA25sKba49SxxL

## Purpose
Solar reverse vending machine for Beni-Suef University, IEEE-R8SUP-2026/012. One item in, vision identifies it, sorted to plastic (left) or metal (right), app gives points.

## Budget (user, 28 Dec 2026): about 60,000 EGP
30,000 structure + carpenter; 10,000 missing electronics and small parts; 10,000 remaining invoices + transport; 10,000 reserve. This replaces the earlier 10,000 cap.
Known materials so far 16,260: structure share 14,520 (wood 9,150, bins 3,600, hardware and paint 1,770), electronics share 1,740. Carpenter labour unquoted. Water-resistant plywood prices (2,200 / 1,000 per sheet) are placeholders.

## Site (user)
Most likely outdoors on campus, beside a building.

## Confirmed by receipt or photo
- Invoice 58,293 (6 Oct 2026): 4x 17HS4401S 38 mm, 2x 17HS6001 60 mm, 8x DRV8825, 6x expansion board, 12x roller limit switch, 8x NEMA17 bracket, 4x HC-SR04, 1x ESP-WROOM-32 38-pin CP2102, 3x MB102, headers, resistors, jumpers
- MTM invoice (30 Sep 2026, 15,971.40 EGP incl. 14% VAT): 2x 160 W panel, 100 Ah battery (9,000 + VAT), 20 A PWM solar controller
- Battery measured 190 x 150 x 100 mm, label LiFePO4 12.8 V 100 Ah. DOUBTFUL: case 2.85 L, four EVE LF105 cells need 3.84 L and 7.9 kg. User estimates it weighs about 2 kg or slightly more: even if all of that were LF105-grade cells it would hold about 26 Ah. Return, swap or claim a price difference
- PWM controller measured 170 x 100 x 35 mm, six terminals, LCD, 2 USB
- Solar panel measured 1220 x 680 mm, frame 30 mm thick, laminate about 10 mm, no mounting legs, 4 holes in the frame (positions estimated 305 mm from centre)

## Planned, not bought
2x Safeer 90 L bin, 54 x 45 x 67 cm, 1,800 EGP each (alrawdaegypt.com)

## User statement only
WD SN5000 1 TB. NOT confirmed: Raspberry Pi 5, C920, screen, QR reader, XL4015

## Design v3.1
- Body 1000 x 820 x 1900, 3 sheets 18 mm + 2 sheets 6 mm water-resistant plywood
- A2 cradle: V trough, axis X -140 Z 1300, +/-75 deg, TWO 17HS6001 at +/-35, -61.2 mm on one 280 mm GT2 belt, 20T:60T, two drivers sharing STEP/DIR
- A1 shutter: 17HS4401S direct, falls closed without power
- ONE panel lengthwise, bolted M6 through its frame holes to two rails, tilt 15 deg, low edge at the front (south). Second panel to be returned
- Two wall brackets at 1.8 m. Side against the wall, 90 cm free behind for service
- ESP32 pins (revised 28 Dec 2026 with the wiring, untested): 25/26 A1 step/dir, 27/14 A2+A2b step/dir, 13 EN all (10k to 3.3 V), 32/33 A1 closed/open, 4 A2 home, 16 A2 ends (NC in series), 17 four doors in series, 18 trig bins + user, 19 trig item, 34/35/36/39 echo plastic/metal/item/user via 1k/2k divider, 23 three metal sensors in parallel via PC817, 5/15 TX/RX to the Raspberry Pi 5 (or to the camera board without a Pi), 2 LED MOSFET, 21/22 I2C
- Fed from controller LOAD terminals; GND bar on LOAD -, never on battery -

## Model changes in v3.1 (relative to the v3.0 FreeCAD script)
bl/bw/bh 190/150/100; pl/pw/ph 1220/680/30; controller body 170 x 100 x 35; new hx 305, hy 322; zcan 2080; motor shelf px-70..px+70 at zp-61.2; belt 280 round three pulleys; canopy = 2 cross-beams + 2 rails + 1 panel + 4 bolts; third driver on the electronics plate

## Checked
- 0 clashes, 13 poses, 114 parts. 2D drop simulation 640/640
- Torque margin (0.8 Nm holding, 50% dynamic, 2 motors): 1.5 L full 1.8x, 2 L full 1.25x
- FreeCAD v3.1 without the additions below: mass about 128 kg, tips at about 56 km/h if free-standing. For 100 km/h at 1.5 margin: about 1,050 N on the wall brackets, or about 470 kg ballast
- Load 103 Wh/day expected, 226 high, without a Pi (table in `docs/energy-budget.md`, calculated, not measured)
- One panel 560 Wh/day, 280 if shaded half the day, about 200 in December

## Engineering CAD rebuild (28 Dec 2026)
227 bodies, about 154 kg (bin and battery weights are guesses). No overlap as drawn. Doors, cradle and shutter each moved alone without a clash in a quick check.

Corrected from v3.1: end switches were about 12 mm out of the cam's reach; electronics plate, switch plate and trunking had no fixing; the panel overhangs 110 mm a side, so the wall side needs 130 mm spacers.

Added, NOT priced: middle cradle rib, sliding motor shelf with draw bolt for belt tension, rests under the chute plates, bin stops, 3 roof joists 30 x 50, cleats behind the front covers, rear-door stiffeners, hinges, locks, handles, steel angles under the canopy, battery strap, 2 wall ties, 2 floor anchors. Wall side assumed left.

Stress tests, estimated passes with assumed wood strengths (safety factor / target): full 2 L bottle on cradle 2.09 / 2; 500 N knee on roof sheet 1.6 / 1.5; 1,000 N on roof joist 2.68 / 1.5; 100 km/h uplift on canopy angle 2.39 / 2. Screws, glue, anchors, tipping and repeated load not covered.

Safety review, OPEN (parts not changed, waiting for the user's decision):
1. Battery: do not use this pack until its capacity and BMS are proven. Proposed: cement board on the battery floor and partition
2. Main fuse is drawn about 215-335 mm from the battery posts; proposed within 100 mm. Wiring is now drawn (see "Wiring" below), not reviewed by an electrician. Starting sizes for an electrician to confirm: battery 30 A / 6 mm2, panel 15 A / 4 mm2, branches 5 A / 1 mm2
3. Wall ties: M10 x 260 gives 80 mm in the wall. Proposed for solid brick: M10 x 380, 200 mm deep, holes opened to 13 mm
4. Isolator sits behind the screwed rear cover; proposed behind the service door
5. Panel bolts have plain nuts, plywood sides stand on the ground; proposed locking nuts and feet

Changed in the assembly steps only: wall and floor fixing now comes before the canopy frame, free-standing stepladders, 12 mm masonry bit, cable check before drilling, battery and fuse warnings.

## Wiring (28 Dec 2026, provisional, nothing powered)
Drawn terminal to terminal in the CAD's Build it tab, steps 46-62, 100 wires; GPIO map in the tab "خريطة التوصيل".
- Battery + > 30 A fuse > isolator > controller BAT+. Panel > 15 A inline fuse > PV+, connected last, disconnected first
- LOAD+ > 3-way fuse box, 5 A each: F2 > emergency stop NC > motor drivers; F3 > XL4015 at 5.1 V > ESP32, camera, HC-SR04; F4 > LEDs and metal sensor. All grounds meet at terminals 7-12 from LOAD-
- Changed on 29 Dec 2026, see "Wiring update" below: camera and Pi 5, fourth door, user sensor, metal sensors, second fuse box
- Open: no hole or gland drawn for the panel cable; panel fuse needs an inline holder; at 1 A per coil the cradle may lack torque with a full 2 L bottle; driver-board terminals, camera pins 21/47 and motor ratings unconfirmed; controller terminal order confirmed by photo (panel, battery, load, each + then -)
- Door cut-off (user request, schematic draft 0.2): each door gets a second micro switch. SW9, SW10, SW13 (battery door, decided 29 Dec) and SW11 sit in series after the emergency stop and cut the motor 12 V without the program; SW6-SW8 and SW12 tell the ESP32. Needs 13 switches; 12 are bought, SW13 is not bought yet. Not in the CAD: no mounting drawn. Switch rating at 12 V DC unconfirmed
- Camera: OV3660 on the ESP32-S3-CAM. An ESP32-C3 was considered; it has no camera port. Ribbon pin order unconfirmed
- Metal sensor: one sensor missed a 115 mm can in about half of the possible resting positions, so the CAD now has three

### Wiring update (CAD of 29 Dec 2026, schematic draft 0.3, nothing powered or tested)
The wires are in `electrical/kicad/cad_wires.json`; the rest of `cad/` is still the 28 Dec copy.
- Camera: the ESP32-S3-CAM only takes pictures and sends them to the Pi 5 over one USB cable (data and power). The Pi names the item and answers the main ESP32: Pi GPIO14 TX to pin 15, pin 5 to Pi GPIO15 RX, 1k in each wire, common GND. No answer in 2 s: the item is given back. Without a Pi the camera board answers on 5/15 as before. ASSUMED: native USB port, 115200 baud, `/dev/ttyAMA0`
- Pi 5 and CM5 are NOT confirmed. The CM5 connects to the Pi by a network cable
- Second fuse box from LOAD+: F5 5 A Pi converter, F6 5 A CM5 converter, F7 1 A 80 mm fan. One 5.1 V converter, 5 A or more, per computer. The panel fuse, F5 in draft 0.2, is now F8
- Doors: left, right, battery, back in series on pin 17 (SW6, SW7, SW12, SW8). All four also cut the motor 12 V, see "Door cut-off" above
- User sensor: JSN-SR04T on the same wires, blind closer than about 20-25 cm (general figure, not measured)
- Three metal sensors in parallel on pin 23. How many cans they still miss is not tested, so the program does not treat "no metal" as proof

## Wind and water tests (28 Dec 2026, simplified simulations, not checked against real tests)
Wind, 100 km/h, tab "Simulate wind": worst case from the back, 1,524 N pull per wall tie against an ASSUMED 1,400 N for M10 set 80 mm in solid brick, so not a pass. 976 N from the front. Untied, it tips at about 49 km/h (back) or 61 km/h (front). Panel lift 424 N.

Water, tab "اختبار المية": FAIL, water reaches electrical parts. Rain 50 mm/h for 10 min with 10 m/s wind: battery 306 ml from the back, 20 ml from the front, 16 ml from the right. Port with 0.5 L: about 2 ml or less at the battery. 1.5 L bottle burst in the cradle: about 92% ends in the bins, 16 ml touches the metal sensor. Seepage in joints under 1 mm, soaking and condensation not simulated.

Proposed, NOT accepted or modelled yet: flashing collars round the canopy posts and a roof sloped 2 deg to the back; hoods and insect mesh on the rear vents; drip strips over the rear door joint and front doors; sealed acrylic over the display and a waterproof ultrasonic sensor for the user eye; battery raised 20 mm and an upstand on the partition; sealed metal sensor with a drip loop; rubber ring on the shutter; stainless or sealed bearings; sealed plywood edges and feet. Do not stand it outdoors powered before these are done.
