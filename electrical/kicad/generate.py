#!/usr/bin/env python3
"""Generates the EcoPulse KiCad schematic (KiCad 7+ format) from the tables below.

Usage: python3 generate.py            (needs KiCad's stock symbols installed)
Running it overwrites every .kicad_* file here, including edits made in KiCad.
Source of the connections: cad_wires.json (the CAD of 29 Dec 2026) and docs/spec.md.
"""
import json, math, os, uuid
SYM = os.environ.get('KICAD_SYMBOL_DIR', '/usr/share/kicad/symbols')
HERE = os.path.dirname(os.path.abspath(__file__))
NS = uuid.UUID('5c0f6b1e-3b52-4b7e-9d55-0ec09b1e2026')
_n = [0]
def uid(s=None):
    if s is None: _n[0] += 1; s = f'auto{_n[0]}'
    return str(uuid.uuid5(NS, s))
def q(s): return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
def f(v): return f'{round(v, 4):g}'

# ---------- symbols ----------
FONT = '(effects (font (size 1.27 1.27)))'
def prop(k, v, x=0, y=0, hide=False, just='', rot=0, size=1.27):
    j = f' (justify {just})' if just else ''
    return f'(property {q(k)} {q(v)} (at {f(x)} {f(y)} {rot}) (effects (font (size {size} {size})){j}{" hide" if hide else ""}))'
LIB, PINS = {}, {}     # lib_id -> text, lib_id -> {number: (x, y, angle, name)}

def stock(lib, name):
    s = open(f'{SYM}/{lib}.kicad_sym').read()
    i = s.index(f'(symbol "{name}"'); d = 0; k = i; inq = False
    while True:
        c = s[k]
        if c == '"' and s[k-1] != '\\': inq = not inq
        if not inq: d += (c == '(') - (c == ')')
        k += 1
        if d == 0: break
    t = s[i:k]; lid = f'{lib}:{name}'
    LIB[lid] = t.replace(f'(symbol "{name}"', f'(symbol "{lid}"', 1)
    import re
    PINS[lid] = {m[4]: (float(m[0]), float(m[1]), int(m[2]), m[3]) for m in re.findall(
        r'\(pin \w+ \w+ \(at (\S+) (\S+) (\d+)\).*?\(name "([^"]*)".*?\(number "([^"]*)"', t, re.S)}
    return lid

def box(name, left, right, w=25.4, ref='U', desc='', etype='passive'):
    """left/right: list of (number, name) or None for a gap, top to bottom."""
    rows = max(len(left), len(right)); h = (rows + 1) * 2.54; top = round(rows / 2) * 2.54
    lid = f'EcoPulse:{name}'; P = {}; body = []
    for side, x, a in ((left, -w/2 - 5.08, 0), (right, w/2 + 5.08, 180)):
        for i, p in enumerate(side):
            if not p: continue
            y = top - i * 2.54
            body.append(f'(pin {etype} line (at {f(x)} {f(y)} {a}) (length 5.08) (name {q(p[1])} {FONT}) (number {q(p[0])} {FONT}))')
            P[p[0]] = (x, y, a, p[1])
    t, b = top + 2.54, top - rows * 2.54
    LIB[lid] = (f'(symbol "{lid}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes) {prop("Reference", ref, 0, t+3.81)} '
        f'{prop("Value", name, 0, t+1.27)} {prop("Footprint", "", hide=True)} {prop("Datasheet", "", hide=True)} {prop("ki_description", desc, hide=True)} '
        f'(symbol "{name}_0_1" (rectangle (start {f(-w/2)} {f(t)}) (end {f(w/2)} {f(b)}) (stroke (width 0.254) (type default)) (fill (type background)))) '
        f'(symbol "{name}_1_1" {" ".join(body)}))')
    PINS[lid] = P; TOP[lid] = t
    return lid
TOP = {}

def microswitch():
    name, lid = 'MicroSwitch_COM_NO_NC', 'EcoPulse:MicroSwitch_COM_NO_NC'
    P = {'COM': (-7.62, 0, 0, 'COM'), 'NO': (7.62, 2.54, 180, 'NO'), 'NC': (7.62, -2.54, 180, 'NC')}
    pins = ' '.join(f'(pin passive line (at {x} {y} {a}) (length 5.08) (name {q(n)} {FONT}) (number {q(k)} {FONT}))' for k, (x, y, a, n) in P.items())
    st = '(stroke (width 0.254) (type default)) (fill (type none))'
    LIB[lid] = (f'(symbol "{lid}" (pin_names (offset 0) hide) (in_bom yes) (on_board yes) {prop("Reference", "SW", 0, 6.35)} {prop("Value", name, 0, -5.08)} '
        f'{prop("Footprint", "", hide=True)} {prop("Datasheet", "", hide=True)} {prop("ki_description", "Roller micro switch, drawn at rest: COM touches NC", hide=True)} '
        f'(symbol "{name}_0_1" (circle (center -2.032 0) (radius 0.508) {st}) (circle (center 2.032 2.54) (radius 0.508) {st}) (circle (center 2.032 -2.54) (radius 0.508) {st}) '
        f'(polyline (pts (xy -1.524 -0.2) (xy 1.6 -2.2)) {st})) (symbol "{name}_1_1" {pins}))')
    PINS[lid] = P
    return lid

R, FUSE, BAT, OPTO = stock('Device', 'R'), stock('Device', 'Fuse'), stock('Device', 'Battery'), stock('Isolator', 'PC817')
SPST, GNDS = stock('Switch', 'SW_SPST'), stock('power', 'GND')
ESTOP = stock('Switch', 'SW_Push_Open')
MSW = microswitch()
def nums(names): return [(str(i + 1), n) for i, n in enumerate(names)]
PANEL = box('SolarPanel', [], [('1', 'PV+'), ('2', 'PV-')], 20.32, 'PV', '160 W panel')
CHG = box('ChargeController_PWM_20A', [('1', 'PV+'), ('2', 'PV-'), None, ('3', 'BAT+'), ('4', 'BAT-')], [('5', 'LOAD+'), ('6', 'LOAD-')], 30.48, 'U', 'Terminal order read from a photo of the real unit')
BUCK = box('XL4015', [('1', 'IN+'), ('2', 'IN-')], [('3', 'OUT+'), ('4', 'OUT-')], 20.32, 'U', 'Set to 5.1 V before connecting any board')
TB = box('Terminals_12', nums(['1', '2', '3', '4', '5', '6']), [(str(i), str(i)) for i in range(7, 13)], 20.32, 'TB', '12-way terminal strip')
EL = ['3V3', 'EN', 'GPIO36/VP', 'GPIO39/VN', 'GPIO34', 'GPIO35', 'GPIO32', 'GPIO33', 'GPIO25', 'GPIO26', 'GPIO27', 'GPIO14', 'GPIO12', 'GND', 'GPIO13', 'GPIO9/SD2', 'GPIO10/SD3', 'GPIO11/CMD', '5V']
ER = ['GND', 'GPIO23', 'GPIO22', 'TX0', 'RX0', 'GPIO21', 'GND', 'GPIO19', 'GPIO18', 'GPIO5', 'GPIO17', 'GPIO16', 'GPIO4', 'GPIO0', 'GPIO2', 'GPIO15', 'GPIO8/SD1', 'GPIO7/SD0', 'GPIO6/CLK']
ESP = box('ESP32_DevKit_38pin', nums(EL), [(str(i + 20), n) for i, n in enumerate(ER)], 40.64, 'U', 'Pin order as laid out in the CAD (38-pin DevKitC style). Check against the board')
DRV = box('DRV8825_on_expansion_board', [('EN', 'EN'), ('M0', 'M0'), ('M1', 'M1'), ('M2', 'M2'), ('RST', 'RESET'), ('SLP', 'SLEEP'), ('STEP', 'STEP'), ('DIR', 'DIR')],
          [('VMOT', 'VMOT'), ('GND1', 'GND'), ('B2', 'B2 (2B)'), ('B1', 'B1 (2A)'), ('A1', 'A1 (1A)'), ('A2', 'A2 (1B)'), ('VDD', 'VDD (3.3V)'), ('GND2', 'GND')], 38.1, 'A', 'Expansion board terminals NOT confirmed')
MOT = box('Stepper_4wire', [('B-', 'coil 2 -'), ('B+', 'coil 2 +'), ('A+', 'coil 1 +'), ('A-', 'coil 1 -')], [], 20.32, 'M', 'Find each coil with a multimeter')
US = box('HC-SR04', [], [('1', 'VCC'), ('2', 'TRIG'), ('3', 'ECHO'), ('4', 'GND')], 15.24, 'US')
USJ = box('JSN-SR04T', [], [('1', 'VCC'), ('2', 'TRIG'), ('3', 'ECHO'), ('4', 'GND')], 15.24, 'US', 'Waterproof: probe outside, board inside. Pin order to be checked on the board')
PROX = box('MetalSensor_NPN_NO_12V', [], [('BN', 'brown 12V'), ('BK', 'black out'), ('BU', 'blue 0V')], 25.4, 'B', 'NPN normally open')
CAM = box('ESP32-S3-CAM', [('47', 'GPIO47 RX'), ('21', 'GPIO21 TX'), ('5V', '5V'), ('GND', 'GND')], [('FPC', 'camera ribbon'), None, ('USB', 'native USB')], 40.64, 'U', 'Pins 21/47 NOT confirmed, used only without a Pi')
PI = box('RaspberryPi5', [('USB', 'USB-A'), None, ('10', 'GPIO15 RXD, pin 10'), ('8', 'GPIO14 TXD, pin 8')], [('C5', 'USB-C 5.1V'), ('CG', 'USB-C GND'), None, ('ETH', 'Ethernet')], 60.96, 'U', 'NOT CONFIRMED, not bought')
CM5 = box('ComputeModule5_IO', [], [('ETH', 'Ethernet'), None, ('C5', 'USB-C 5.1V'), ('CG', 'USB-C GND')], 40.64, 'U', 'NOT CONFIRMED, optional')
CONV = box('DCDC_12V_to_5V1_10A', [('OUT+', 'OUT+'), ('OUT-', 'OUT-')], [('IN+', 'IN+'), ('IN-', 'IN-')], 27.94, 'U', 'Not bought. Set or measure 5.1 V before connecting a board')
FAN = box('Fan_80mm_12V', [], [('+', '+12V'), ('-', '-')], 20.32, 'FAN')
OV = box('OV3660_camera', [('FPC', '24-pin ribbon')], [], 25.4, 'J', 'WS-OV3660-8225N-40027. Ribbon pin order NOT confirmed')
FET = box('MOSFET_module', [('V+', 'VIN+'), ('V-', 'VIN-'), None, ('SIG', 'SIG')], [('O+', 'OUT+'), ('O-', 'OUT-')], 20.32, 'U', 'Must switch fully at 3.3 V')
LED = box('LED_strip_12V', [('+', '+12V'), ('-', '-')], [], 17.78, 'LED')
LVL = box('I2C_level_shifter', [('LV', 'LV'), ('LV1', 'LV1'), ('LV2', 'LV2'), ('GL', 'GND')], [('HV', 'HV'), ('HV1', 'HV1'), ('HV2', 'HV2'), ('GH', 'GND')], 20.32, 'U')
LCD = box('LCD_16x2_I2C', [('VCC', 'VCC'), ('SDA', 'SDA'), ('SCL', 'SCL'), ('GND', 'GND')], [], 20.32, 'DS')

# ---------- sheets ----------
ROOT = uid('root'); SHEETS = []
class Sheet:
    def __init__(s, file, title, page):
        s.file, s.title, s.page, s.items, s.used, s.pos = file, title, page, [], {}, {}
        s.sid = uid('sheet' + file); s.gnd = 0; s.segs, s.dots = [], []; SHEETS.append(s)
    def put(s, lid, ref, val, x, y, rot=0, dnp=False, tx=None, desc=None):
        x, y = round(x / 1.27) * 1.27, round(y / 1.27) * 1.27
        s.used[lid] = 1; s.pos[ref] = (lid, x, y, rot)
        top = TOP.get(lid)
        power = lid.startswith('power:')
        if top: rx, ry, vx, vy, j = x, y - top - 3.81, x, y - top - 1.27, ''
        elif lid == MSW: rx, ry, vx, vy, j = x, y - 7.62, x, y - 5.08, ''
        elif lid == OPTO: rx, ry, vx, vy, j = x, y - 8.89, x, y - 6.35, ''
        elif rot in (90, 270) or lid in (SPST, ESTOP): rx, ry, vx, vy, j = x, y - (7.62 if lid == ESTOP else 5.08), x, y - (5.08 if lid == ESTOP else 2.54), ''
        else: rx, ry, vx, vy, j = x + 2.54, y - 1.27, x + 2.54, y + 1.27, 'left'
        trot = 90 if rot in (90, 270) else 0       # keep text horizontal on turned parts
        pins = ' '.join(f'(pin {q(n)} (uuid {uid()}))' for n in PINS[lid])
        s.items.append(f'(symbol (lib_id "{lid}") (at {f(x)} {f(y)} {rot}) (unit 1) (in_bom {"no" if power else "yes"}) (on_board yes) (dnp {"yes" if dnp else "no"}) (uuid {uid("sym"+s.file+ref)}) '
            f'{prop("Reference", ref, rx, ry, hide=power, just=j, rot=trot)} {prop("Value", val, vx, vy if not power else y + 3.81, hide=power, just=j, rot=trot)} '
            f'{prop("Footprint", "", x, y, hide=True)} {prop("Datasheet", "", x, y, hide=True)} {pins} '
            f'(instances (project "EcoPulse" (path "/{ROOT}/{s.sid}" (reference {q(ref)}) (unit 1)))))')
    def pin(s, ref, num):
        lid, x, y, rot = s.pos[ref]; px, py, a, _ = PINS[lid][num]
        r = math.radians(rot); c, d = round(math.cos(r)), round(math.sin(r))
        out = (a + 180 + rot) % 360                  # direction away from the body, y up
        return x + px*c - py*d, y - (px*d + py*c), out
    def wire(s, *pts):
        for a, b in zip(pts, pts[1:]):
            if (round(a[0], 3), round(a[1], 3)) != (round(b[0], 3), round(b[1], 3)):
                s.segs.append(tuple(sorted([(round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))])))
    def finish_wires(s):
        """Split wires at junction dots, then refuse overlaps and unmarked T joints."""
        def inside(p, g):
            (x1, y1), (x2, y2) = g
            return (x1 == x2 == p[0] and y1 < p[1] < y2) or (y1 == y2 == p[1] and x1 < p[0] < x2)
        for d in s.dots:
            for g in [g for g in s.segs if inside(d, g)]: s.segs.remove(g); s.segs += [(g[0], d), (d, g[1])]
        for i, g in enumerate(s.segs):
            for h in s.segs[i+1:]:
                assert g != h and not any(inside(p, h) for p in g) and not any(inside(p, g) for p in h), f'{s.file}: wires {g} and {h} touch without a junction'
        for ref, (lid, *_) in s.pos.items():
            for n in PINS[lid]:
                p = tuple(round(v, 3) for v in s.pin(ref, n)[:2])
                assert not any(inside(p, g) for g in s.segs), f'{s.file}: a wire runs across pin {ref}.{n}'
        for a, b in s.segs:
            s.items.append(f'(wire (pts (xy {f(a[0])} {f(a[1])}) (xy {f(b[0])} {f(b[1])})) (stroke (width 0) (type default)) (uuid {uid()}))')
    def dot(s, x, y): s.dots.append((round(x, 3), round(y, 3))); s.items.append(f'(junction (at {f(x)} {f(y)}) (diameter 0) (color 0 0 0 0) (uuid {uid()}))')
    def ground(s, x, y):
        s.gnd += 1; s.put(GNDS, f'#PWR{s.page}{s.gnd:02d}', 'GND', x, y)
    def label(s, net, x, y, out):
        j = {0: 'left', 90: 'left', 180: 'right', 270: 'right'}[out]
        s.items.append(f'(global_label {q(net)} (shape passive) (at {f(x)} {f(y)} {out}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {j})) (uuid {uid()}) '
            f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {f(x)} {f(y)} 0) (effects (font (size 1.27 1.27)) hide)))')
    def net(s, ref, num, name, n=5.08):
        x, y, o = s.pin(ref, num); r = math.radians(o)
        x2, y2 = x + n*round(math.cos(r)), y - n*round(math.sin(r))
        s.wire((x, y), (x2, y2))
        if name == 'GND': s.ground(x2, y2)
        else: s.label(name, x2, y2, o)
    def join(s, a, b, via=None):
        """Wire between two pins; via = x of the vertical leg."""
        (x1, y1, _), (x2, y2, _) = s.pin(*a), s.pin(*b)
        if abs(y1 - y2) < .01 or abs(x1 - x2) < .01: s.wire((x1, y1), (x2, y2))
        else:
            v = via if via is not None else round((x1 + x2) / 2 / 1.27) * 1.27
            s.wire((x1, y1), (v, y1), (v, y2), (x2, y2))
    def nc(s, ref, num):
        x, y, _ = s.pin(ref, num); s.items.append(f'(no_connect (at {f(x)} {f(y)}) (uuid {uid()}))')
    def text(s, t, x, y, size=1.8, bold=False):
        s.items.append(f'(text {q(t)} (at {f(x)} {f(y)} 0) (effects (font (size {size} {size}){" bold" if bold else ""}) (justify left top)) (uuid {uid()}))')
    def write(s):
        s.finish_wires()
        syms = ' '.join('\n' + LIB[l] for l in s.used)
        open(f'{HERE}/{s.file}', 'w').write(f'(kicad_sch (version 20230121) (generator ecopulse_generate)\n(uuid {uid("file"+s.file)})\n(paper "A3")\n'
            + titleblock(s.title) + f'\n(lib_symbols {syms})\n' + '\n'.join(s.items) + '\n)\n')
def titleblock(t):
    return (f'(title_block (title {q("EcoPulse - " + t)}) (date "2026-12-29") (rev "0.3 draft") (company "Beni-Suef University, IEEE-R8SUP-2026/012") '
            '(comment 1 "PROVISIONAL. Never powered. Not reviewed by an electrician."))')

# --- 1 power
s = Sheet('power.kicad_sch', '12 V power and fuses', 2)
s.put(PANEL, 'PV1', '160W panel (one used)', 45, 62.23); s.put(FUSE, 'F8', '15A inline', 80, 60, 90)
s.put(CHG, 'U1', 'PWM 20A controller', 140, 76.2)
s.put(BAT, 'BT1', 'LiFePO4 12.8V - DO NOT USE YET', 45, 140); s.put(FUSE, 'F1', '30A MIDI', 65, 120, 90); s.put(SPST, 'S1', 'Isolator', 90, 120)
s.join(('PV1', '1'), ('F8', '1')); s.join(('F8', '2'), ('U1', '1')); s.join(('PV1', '2'), ('U1', '2'), 72.39)
bx, by, _ = s.pin('BT1', '1'); gx, gy, _ = s.pin('F1', '1'); s.wire((bx, by), (bx, gy), (gx, gy))
s.join(('F1', '2'), ('S1', '1')); s.join(('S1', '2'), ('U1', '3'), 104.14)
bx, by, _ = s.pin('BT1', '2'); cx, cy, _ = s.pin('U1', '4'); s.wire((bx, by), (bx, by + 7.62), (111.76, by + 7.62), (111.76, cy), (cx, cy))
s.net('U1', '6', 'GND', 10.16)
lx, ly, _ = s.pin('U1', '5'); bus = 182.88
for ref, val, yy in (('F2', '5A motors', 60), ('F3', '5A 5V', 95), ('F4', '5A lights+sensor', 130)):
    s.put(FUSE, ref, val, 200, yy, 90)
    px, py, _ = s.pin(ref, '1'); s.wire((bus, py), (px, py))
y2, y3, y4 = (s.pin(r, '1')[1] for r in ('F2', 'F3', 'F4'))
s.wire((lx, ly), (bus, ly)); ys = sorted([y2, y3, y4, ly])
for a, b in zip(ys, ys[1:]): s.wire((bus, a), (bus, b))
for yy in ys[1:]: s.dot(bus, yy)
s.wire((bus, ys[-1]), (bus, ys[-1] + 10.16)); s.label('LOAD+', bus, ys[-1] + 10.16, 270)   # second fuse box, sheet 6
s.put(ESTOP, 'S2', 'E-STOP, NC contact', 230, s.pin('F2', '2')[1]); s.join(('F2', '2'), ('S2', '1'))
prev = ('S2', '2')                               # door interlock: a second switch on each door cuts the motor 12 V itself
for i, (ref, val) in enumerate([('SW9', 'door left 12V'), ('SW10', 'door right 12V'), ('SW13', 'door battery 12V'), ('SW11', 'door rear 12V')]):
    s.put(MSW, ref, val, 262 + i * 33, s.pin('S2', '2')[1]); s.join(prev, (ref, 'COM')); s.nc(ref, 'NC'); prev = (ref, 'NO')
s.net('SW11', 'NO', '+12V_MOT')
px, py, _ = s.pin('F3', '2'); s.put(BUCK, 'U2', 'XL4015 set to 5.1V', 245, py + 1.27*2)
s.join(('F3', '2'), ('U2', '1')); s.net('U2', '2', 'GND', 7.62); s.net('U2', '3', '+5V'); s.net('U2', '4', 'GND', 7.62)
s.net('F4', '2', '+12V_AUX')
s.put(TB, 'TB1', '12-way strip', 340, 105)
for i, n in enumerate(['+12V_MOT']*2 + ['+12V_AUX']*2 + ['+5V']*2): s.net('TB1', str(i + 1), n)
for i in range(7, 13): s.net('TB1', str(i), 'GND', 5.08 + 5.08 * (i - 6))
s.text('ORDER: battery first, panel last. To disconnect: panel first, then battery isolator.\n'
       'S2 is NORMALLY CLOSED and opens when pressed.\n'
       'SW9, SW10, SW13, SW11: a closed door presses its switch (COM to NO). Opening ANY of the four doors cuts the motor 12 V, even if the program hangs.\n'
       'SW13 (battery door) is NOT BOUGHT YET: 13 switches needed, 12 bought. Without it the motors get no 12 V. Do not bridge its place with a wire.\n'
       'Both cut motor power only. The battery, the lights and the 5 V boards stay live.', 25, 170)
s.text('OPEN ITEMS\n- BT1: do not use this pack until its capacity and BMS are proven.\n- F1 must sit within 100 mm of the battery +. It is drawn farther away in the CAD.\n'
       '- U1: terminal order matches the marks on the real unit (photo, 28 Dec 2026). Still measure LOAD polarity before fitting F2-F4.\n- XL4015 not bought yet. Set 5.1 V on the bench BEFORE any board is connected.\n'
       '- Wire sizes to be confirmed by an electrician: battery 6 mm2, panel 4 mm2, LOAD 2.5 mm2, branches 1 mm2.\n'
       '- SW9, SW10, SW11 and SW13 are V-156-1C25 switches. Their DC rating at 12 V and their mounting are NOT confirmed; not drawn in the CAD yet.\n'
       '- F8 was called F5 in draft 0.2; the CAD now uses F5-F7 for the second fuse box. LOAD+ feeds both boxes.\n- The 0 V bar joins LOAD- only. Never join it to BAT- outside the controller.', 25, 200)

# --- 2 controller
s = Sheet('controller.kicad_sch', 'ESP32 controller', 3)
s.put(ESP, 'U3', 'ESP32-WROOM-32 DevKit, 38 pins', 190, 115)
use = {'3V3': '+3V3', 'GPIO36/VP': 'ECHO_ITEM', 'GPIO39/VN': 'ECHO_USER', 'GPIO34': 'ECHO_PLASTIC', 'GPIO35': 'ECHO_METAL', 'GPIO32': 'SW_CLOSED', 'GPIO33': 'SW_OPEN',
       'GPIO25': 'SHUT_STEP', 'GPIO26': 'SHUT_DIR', 'GPIO27': 'TILT_STEP', 'GPIO14': 'TILT_DIR', 'GPIO13': 'MOT_EN_N', '5V': '+5V', 'GPIO23': 'METAL_N', 'GPIO22': 'SCL', 'GPIO21': 'SDA',
       'GPIO19': 'TRIG_ITEM', 'GPIO18': 'TRIG_BINS_USER', 'GPIO5': 'CAM_TX', 'GPIO17': 'DOORS', 'GPIO16': 'SW_ENDS', 'GPIO4': 'SW_HOME', 'GPIO2': 'LED_EN', 'GPIO15': 'CAM_RX'}
for num, (_, _, _, n) in PINS[ESP].items():
    if n == 'GND':
        if num == '14': s.net('U3', num, 'GND', 25.4)
        else: s.nc('U3', num)                 # joined inside the board; the CAD wires pin 14 only
    elif n in use: s.net('U3', num, use[n])
    else: s.nc('U3', num)
for i, (r, n) in enumerate([('R1', 'MOT_EN_N'), ('R2', 'SW_CLOSED'), ('R3', 'SW_OPEN'), ('R4', 'SW_HOME'), ('R5', 'SW_ENDS'), ('R6', 'DOORS'), ('R7', 'METAL_N')]):
    s.put(R, r, '10k', 275 + (i % 4) * 25, 80 + (i // 4) * 50); s.net(r, '1', '+3V3', 2.54); s.net(r, '2', n, 2.54)
s.text('Pull-ups to 3.3 V', 270, 50, bold=True)
s.text('R1 keeps all motor drivers off while the ESP32 starts.\nSW_ENDS and DOORS are closed loops to 0 V: a pressed end switch, an open door\nor a cut wire all read HIGH.', 270, 165)
s.text('NOTES\n- Do not connect USB and the 5 V wire together: remove the 5 V wire while uploading.\n- GPIO 6-11 belong to the flash chip. GPIO 0 and 12 are left free on purpose (boot pins).\n'
       '- GPIO 2, 5 and 15 are also boot pins: nothing outside may hold GPIO 2 HIGH during upload.\n- The parts list says "ESP32U", the invoice ESP-WROOM-32 38-pin: confirm the board and its pin order.', 25, 200)

# --- 3 motors
s = Sheet('motors.kicad_sch', 'Stepper drivers and motors', 4)
for i, (m, name, val, st, di) in enumerate([('1', 'Shutter A1', '17HS4401S shutter', 'SHUT_STEP', 'SHUT_DIR'), ('2', 'Cradle A2', '17HS6001 cradle A', 'TILT_STEP', 'TILT_DIR'), ('3', 'Cradle A2b', '17HS6001 cradle B', 'TILT_STEP', 'TILT_DIR')]):
    y = 50 + i * 55; a, mm = 'A' + m, 'M' + m
    s.put(DRV, a, f'DRV8825 #{m} ({name})', 130, y)
    for p, n in (('EN', 'MOT_EN_N'), ('M0', '+3V3'), ('M1', '+3V3'), ('RST', '+3V3'), ('SLP', '+3V3'), ('STEP', st), ('DIR', di), ('VMOT', '+12V_MOT'), ('VDD', '+3V3')): s.net(a, p, n)
    s.net(a, 'M2', 'GND', 25.4); s.net(a, 'GND1', 'GND', 27.94); s.net(a, 'GND2', 'GND', 20.32)
    by = s.pin(a, 'B2')[1]; s.put(MOT, mm, val, 250, by + 5.08)
    for p, k in (('B2', 'B-'), ('B1', 'B+'), ('A1', 'A+'), ('A2', 'A-')): s.join((a, p), (mm, k))
s.text('A2 and A3 share STEP and DIR: both cradle motors get the same command.\nWire both the same way. If they fight, swap ONE coil on ONE motor.', 285, 105)
s.text('NOTES\n- Microstep 1/8 (M0=1, M1=1, M2=0) is ASSUMED; it matches the Wokwi sketch. On the real expansion board it is set by jumpers.\n'
       '- RESET and SLEEP must be HIGH or the driver stays off. Check that the expansion board does this.\n- Check that each expansion board has a 100 uF capacitor on VMOT. If not, add one: it protects the driver.\n'
       '- Expansion board logic supply goes to 3.3 V, not 5 V.\n- Start at Vref 0.5 V (1 A). At 1 A the cradle may lack torque with a full 2 L bottle.\n- Never plug or unplug a motor with power on.', 25, 222)

# --- 4 sensors
s = Sheet('sensors.kicad_sch', 'Switches and sensors', 5)
s.text('Distance sensors: 5 V echo cut to 3.3 V by 1k / 2k', 25, 22, bold=True)
for i, (ref, what, net, tr) in enumerate([('US1', 'plastic bin', 'ECHO_PLASTIC', 'TRIG_BINS_USER'), ('US2', 'metal bin', 'ECHO_METAL', 'TRIG_BINS_USER'), ('US3', 'item', 'ECHO_ITEM', 'TRIG_ITEM'), ('US4', 'user', 'ECHO_USER', 'TRIG_BINS_USER')]):
    y = 45 + i * 48; s.put(USJ if ref == 'US4' else US, ref, f'{"JSN-SR04T" if ref == "US4" else "HC-SR04"} {what}', 40, y)
    s.net(ref, '1', '+5V'); s.net(ref, '2', tr); s.net(ref, '4', 'GND', 5.08)
    ex, ey, _ = s.pin(ref, '3'); r1, r2 = f'R{10+2*i}', f'R{11+2*i}'
    s.put(R, r1, '1k', 100, ey + 0, 90); s.join((ref, '3'), (r1, '1'))
    ax, ay, _ = s.pin(r1, '2'); nx = ax + 6.35; s.wire((ax, ay), (nx, ay)); s.put(R, r2, '2k', nx, ay + 6.35)
    tx, ty, _ = s.pin(r2, '1'); s.wire((nx, ay), (tx, ty)); s.wire((nx, ay), (nx + 7.62, ay)); s.label(net, nx + 7.62, ay, 0); s.dot(nx, ay)
    s.net(r2, '2', 'GND', 2.54)
s.text('Limit switches (drawn at rest)', 170, 22, bold=True)
def sw(ref, val, x, y): s.put(MSW, ref, val, x, y)
for i, (ref, val, net) in enumerate([('SW1', 'shutter closed', 'SW_CLOSED'), ('SW2', 'shutter open', 'SW_OPEN'), ('SW3', 'cradle centre', 'SW_HOME')]):
    sw(ref, val, 195 + i * 70, 45); s.net(ref, 'COM', 'GND', 2.54); s.net(ref, 'NO', net); s.nc(ref, 'NC')
sw('SW4', 'cradle end left', 195, 80); sw('SW5', 'cradle end right', 240, 80)
s.net('SW4', 'COM', 'GND', 2.54); s.join(('SW4', 'NC'), ('SW5', 'COM')); s.net('SW5', 'NC', 'SW_ENDS'); s.nc('SW4', 'NO'); s.nc('SW5', 'NO')
for i, (ref, val) in enumerate([('SW6', 'door left'), ('SW7', 'door right'), ('SW12', 'door battery'), ('SW8', 'door rear')]): sw(ref, val, 195 + i * 45, 115); s.nc(ref, 'NC')
s.net('SW6', 'COM', 'GND', 2.54); s.join(('SW6', 'NO'), ('SW7', 'COM')); s.join(('SW7', 'NO'), ('SW12', 'COM')); s.join(('SW12', 'NO'), ('SW8', 'COM')); s.net('SW8', 'NO', 'DOORS')
s.text('A closed door presses its switch (COM to NO). Any open door breaks the loop\nand the program switches the drivers off. The second switch on each door\n(SW9, SW10, SW13, SW11, power sheet) also cuts the motor 12 V.', 180, 130)
s.text('Three metal sensors in parallel, isolated from the ESP32', 170, 155, bold=True)
for i, (ref, val) in enumerate([('B1', 'middle'), ('B2', 'front'), ('B3', 'back')]): s.put(PROX, ref, f'NPN NO, {val}', 195, 180 + i * 32); s.net(ref, 'BN', '+12V_AUX'); s.net(ref, 'BU', 'GND', 5.08)
s.put(OPTO, 'U4', 'PC817', 300, 183); s.put(R, 'R8', '1k', 270, s.pin('U4', '1')[1], 90)
s.net('R8', '1', '+12V_AUX', 2.54); s.join(('R8', '2'), ('U4', '1')); s.join(('B1', 'BK'), ('U4', '2'), 247.65)
vy = s.pin('U4', '2')[1]                         # black wires of all three on one line
for ref in ('B2', 'B3'): bx, by, _ = s.pin(ref, 'BK'); s.wire((bx, by), (247.65, by)); s.wire((247.65, vy), (247.65, by)); s.dot(247.65, vy); vy = by
s.net('U4', '4', 'METAL_N'); s.net('U4', '3', 'GND', 5.08)
s.text('LOW = metal at any of the three. How many cans they still miss is NOT tested.\nNot bought yet. Buy NPN, normally open, 12 V. ', 262, 205)

# --- 5 camera, Raspberry Pi, tray
s = Sheet('vision.kicad_sch', 'Camera, Raspberry Pi and tray', 6)
s.text('Camera: takes pictures only. ONE USB cable carries data and power', 25, 22, bold=True)
s.put(CAM, 'U5', 'ESP32-S3-CAM', 85, 50)
for p in ('47', '21', '5V', 'GND'): s.nc('U5', p)
s.put(OV, 'J1', 'OV3660 camera module', 200, s.pin('U5', 'FPC')[1]); s.join(('U5', 'FPC'), ('J1', 'FPC'))
s.put(PI, 'U10', 'Raspberry Pi 5 - NOT CONFIRMED', 200, 100); s.join(('U5', 'USB'), ('U10', 'USB'), 124.46)
for r, p, n, x in (('R20', '10', 'CAM_TX', 95), ('R21', '8', 'CAM_RX', 70)):
    s.put(R, r, '1k', x, s.pin('U10', p)[1], 90); s.net(r, '1', n); s.join((r, '2'), ('U10', p))
s.put(CM5, 'U11', 'Compute Module 5 - NOT CONFIRMED', 200, 150); s.join(('U10', 'ETH'), ('U11', 'ETH'), 246.38)
for u, f_, load, val, name in (('U8', 'F5', 'U10', 'for the Pi', '5A Pi'), ('U9', 'F6', 'U11', 'for the CM5', '5A CM5')):
    s.put(CONV, u, f'12 V to 5.1 V, {val}', 295, s.pin(load, 'C5')[1] + 2.54); s.join((load, 'C5'), (u, 'OUT+')); s.join((load, 'CG'), (u, 'OUT-'))
    s.put(FUSE, f_, name, 345, s.pin(u, 'IN+')[1], 270); s.join((u, 'IN+'), (f_, '2')); s.net(f_, '1', 'LOAD+'); s.net(u, 'IN-', 'GND', 7.62)
s.put(FAN, 'FAN1', '80 mm fan, 12 V', 295, 195); s.put(FUSE, 'F7', '1A fan', 345, s.pin('FAN1', '+')[1], 270); s.join(('FAN1', '+'), ('F7', '2')); s.net('F7', '1', 'LOAD+'); s.net('FAN1', '-', 'GND', 7.62)
s.text('CAM_TX: ESP32 GPIO5 to Pi RXD. CAM_RX: Pi TXD to ESP32 GPIO15. 115200 baud is ASSUMED.\nNo answer in 2 s: the main ESP32 gives the item back.\n'
       'The CAD says "USB" only. ASSUMED: the native USB socket of the camera board.\nNever connect USB between the Pi and the main ESP32, or a second 5 V to the camera or the Pi.', 25, 125)
s.text('WITHOUT A PI\nUnplug the camera USB. R20 goes to camera pin 47 and R21 to pin 21 (not confirmed),\ncamera 5V to TB1-5 and camera GND to TB1-11. Same program, same messages.\nJ1 is ONE 24-way ribbon. Lift the socket latch, power off.', 25, 165)
s.text('NOTES\n- Pi 5, CM5, both converters and the fan are not bought, and the two computers are NOT confirmed.\n- One converter per board, 5.1 V, 5 A or more. The XL4015 is too small for them. Measure 5.1 V before connecting a board.\n'
       '- IN- and OUT- of each converter must be joined inside (not an isolated type): the Pi and the ESP32 share GND through it.\n- F5 and F6 5 A, F7 1 A: starting sizes, 1 mm2 wire, for an electrician to confirm.', 25, 215)

# --- 6 lights, display
s = Sheet('lights_display.kicad_sch', 'Lights and display', 7)
s.text('Chamber lights', 25, 95, bold=True)
s.put(FET, 'U6', 'MOSFET module', 80, 125); s.net('U6', 'V+', '+12V_AUX'); s.net('U6', 'V-', 'GND', 7.62); s.net('U6', 'SIG', 'LED_EN')
s.put(LED, 'LED1', '12V strip 1', 160, 122); s.put(LED, 'LED2', '12V strip 2', 160, 145)
for p, o, v in (('+', 'O+', 125.73), ('-', 'O-', 120.65)):
    s.join(('U6', o), ('LED1', p), v); a, b = s.pin('LED1', p), s.pin('LED2', p); s.wire((v, a[1]), (v, b[1]), (b[0], b[1])); s.dot(v, a[1])
s.text('The module must switch fully from a 3.3 V signal.', 25, 160)
s.text('Display (optional, not bought yet)', 230, 22, bold=True)
s.put(LVL, 'U7', 'I2C level shifter', 290, 50, dnp=True); s.put(LCD, 'DS1', 'LCD 16x2 I2C', 370, 50, dnp=True)
for p, n in (('LV', '+3V3'), ('LV1', 'SDA'), ('LV2', 'SCL')): s.net('U7', p, n)
s.net('U7', 'GL', 'GND', 5.08); s.net('U7', 'GH', 'GND', 5.08); s.net('U7', 'HV', '+5V', 5.08)
s.join(('U7', 'HV1'), ('DS1', 'SDA')); s.join(('U7', 'HV2'), ('DS1', 'SCL')); s.net('DS1', 'VCC', '+5V', 5.08); s.net('DS1', 'GND', 'GND', 5.08)
s.text('Without the display leave GPIO21 and GPIO22 empty.\nTwo-row LCD only fits short English messages.', 230, 72)

if __name__ == '__main__':
    for s in SHEETS: s.write()
    boxes = []
    info = ['Panel, battery, controller, fuses, E-stop, door cut-off, 5 V', 'ESP32 pins and pull-ups', '3 drivers, 3 motors', '4 distance sensors, 9 switches, 3 metal sensors', 'Camera, Raspberry Pi 5, CM5, tray fan, F5-F7', 'LED strips, optional LCD']
    for i, s in enumerate(SHEETS):
        x, y = 30 + (i % 3) * 125, 60 + (i // 3) * 70
        boxes.append(f'(sheet (at {x} {y}) (size 105 40) (fields_autoplaced) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0)) (uuid {s.sid}) '
            f'(property "Sheetname" {q(s.title)} (at {x} {y-1} 0) (effects (font (size 2 2) bold) (justify left bottom))) (property "Sheetfile" {q(s.file)} (at {x} {y+41} 0) (effects (font (size 1.27 1.27)) (justify left top))) '
            f'(instances (project "EcoPulse" (path "/{ROOT}" (page "{s.page}")))))'
            f'(text {q(info[i])} (at {x+4} {y+20} 0) (effects (font (size 1.8 1.8)) (justify left)) (uuid {uid()}))')
    note = ('EcoPulse wiring, draft 0.3. Sheets connect through global labels with the same name.\n\n'
            'DO NOT POWER FROM THIS DRAWING. It has never been powered and no electrician has reviewed it.\n'
            'Nets: +12V_MOT motors after the E-stop and door switches, +12V_AUX lights and metal sensors, +5V boards, LOAD+ both fuse boxes, +3V3 signals only, GND = LOAD- bar.')
    open(f'{HERE}/EcoPulse.kicad_sch', 'w').write(f'(kicad_sch (version 20230121) (generator ecopulse_generate)\n(uuid {ROOT})\n(paper "A3")\n{titleblock("wiring overview")}\n(lib_symbols)\n'
        + f'(text {q(note)} (at 30 25 0) (effects (font (size 2 2)) (justify left top)) (uuid {uid()}))\n' + '\n'.join(boxes) + '\n(sheet_instances (path "/" (page "1")))\n)\n')
    open(f'{HERE}/EcoPulse.kicad_sym', 'w').write('(kicad_symbol_lib (version 20220914) (generator ecopulse_generate)\n' + '\n'.join(v.replace(f'(symbol "{k}"', f'(symbol "{k[9:]}"', 1) for k, v in LIB.items() if k.startswith('EcoPulse:')) + '\n)\n')
    open(f'{HERE}/sym-lib-table', 'w').write('(sym_lib_table\n  (lib (name "EcoPulse")(type "KiCad")(uri "${KIPRJMOD}/EcoPulse.kicad_sym")(options "")(descr "EcoPulse modules"))\n)\n')
    json.dump({"meta": {"filename": "EcoPulse.kicad_pro", "version": 1}, "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []}, "sheets": [[ROOT, ""]] + [[s.sid, s.title] for s in SHEETS]}, open(f'{HERE}/EcoPulse.kicad_pro', 'w'), indent=2)
