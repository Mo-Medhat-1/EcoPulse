#!/usr/bin/env python3
"""Draws the whole circuit on one page with every wire visible, and checks it.

Usage: python3 full_page.py /tmp/ecopulse.net ../EcoPulse-full-circuit.svg
The netlist comes from KiCad (see check.py). Net names are read from it, and the
drawn wires are traced again at the end: a missing, extra or shorted wire stops the script.
"""
import html, re, sys
from generate import EL, ER
t = open(sys.argv[1]).read(); t = t[t.index('(nets'):]
NET = {}
for part in t.split('(net (code')[1:]:
    n = re.search(r'\(name "([^"]*)"\)', part)[1]
    for p in re.findall(r'\(node \(ref "([^"]*)"\) \(pin "([^"]*)"\)', part): NET[p] = n
W, H = 2580, 2510
RAILC = {'+12V_MOT': '#d11a1a', '+12V_AUX': '#e07b00', '+5V': '#b0189a', '+3V3': '#0a8f5b', 'GND': '#111111'}
PAL = ['#1f6fd6', '#7a3fc4', '#0f8a99', '#a65a00', '#3f7d1f', '#c2356b', '#4b5fa8', '#8a6d00', '#00796b', '#9c4a2f']
_c = {}
def col(net):
    if net in RAILC: return RAILC[net]
    return _c.setdefault(net, PAL[len(_c) % len(PAL)])
out, segs, pins = [], [], {}
def T(x, y, s, size=13, anchor='start', bold=False, fill='#222', extra=''):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{" font-weight=\"700\"" if bold else ""}{extra}>{html.escape(s)}</text>')
def box(ref, title, x1, y1, x2, y2, left={}, right={}, top={}, bottom={}, opt=False, fill='#fff8dc', size=13, sub=''):
    out.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" rx="5" fill="{fill}" stroke="#444" stroke-width="1.6"{" stroke-dasharray=\"7 5\"" if opt else ""}/>')
    lab = []
    for side, d in (('l', left), ('r', right), ('t', top), ('b', bottom)):
        for num, (pos, name) in d.items():
            x, y = (x1, pos) if side == 'l' else (x2, pos) if side == 'r' else (pos, y1) if side == 't' else (pos, y2)
            pins[(ref, num)] = (x, y)
            if name:
                if side == 'l': T(x1 + 6, y + 4, name, 11)
                elif side == 'r': T(x2 - 6, y + 4, name, 11, 'end')
                elif side == 't': T(x, y1 + 14, name, 11, 'middle')
                else: T(x, y2 - 6, name, 11, 'middle')
    return ref, title
def title(x, y, ref, s, anchor='middle', size=13): T(x, y, f'{ref}  {s}' if ref else s, size, anchor, True)
def wire(net, *pts):
    for a, b in zip(pts, pts[1:]):
        assert a[0] == b[0] or a[1] == b[1], (net, a, b)
        if a != b: segs.append((net, a, b))
def small(ref, s, x1, x2, y, l, r, ln='', rn='', h=26, fill='#fff', opt=False):
    box(ref, '', x1, y - h // 2, x2, y + h // 2, {l: (y, ln)}, {r: (y, rn)}, fill=fill, opt=opt)
    T((x1 + x2) / 2, y + 4, s, 12, 'middle', True)
def pin(r, n): return pins[(r, n)]
def go(a, b, *mid):
    """wire between two pins through optional corner points"""
    wire(NET[a], pin(*a), *mid, pin(*b))

# ---------- power strip ----------
Y12, YAUX, Y5, YG = 520, 550, 580, 610
XM, XGL, X5, XA, XG = 290, 320, 2420, 2450, 2480
XF = {'F5': 2500, 'F6': 2520, 'F7': 2540}          # outputs of the second fuse box
box('PV1', '', 60, 100, 220, 170, right={'1': (120, 'PV+'), '2': (150, 'PV-')}, fill='#dfeafc'); title(140, 92, 'PV1', 'Solar panel 160 W')
box('BT1', '', 60, 200, 220, 270, right={'1': (220, '+'), '2': (250, '-')}, fill='#ffd9d9'); title(140, 290, 'BT1', 'Battery 12.8 V')
T(60, 307, 'DO NOT USE until capacity and BMS are proven', 11, fill='#b00000')
small('F8', 'F8 15A', 280, 370, 120, '1', '2'); small('F1', 'F1 30A', 280, 370, 220, '1', '2'); small('S1', 'S1 isolator', 420, 520, 220, '1', '2')
box('U1', '', 570, 100, 750, 270, {'1': (120, 'PV+'), '2': (150, 'PV-'), '3': (220, 'BAT+'), '4': (250, 'BAT-')}, {'5': (120, 'LOAD+'), '6': (250, 'LOAD-')}, fill='#dfeafc'); title(660, 92, 'U1', 'Solar controller 20 A PWM')
go(('PV1', '1'), ('F8', '1')); go(('F8', '2'), ('U1', '1')); go(('PV1', '2'), ('U1', '2')); go(('BT1', '1'), ('F1', '1')); go(('F1', '2'), ('S1', '1')); go(('S1', '2'), ('U1', '3')); go(('BT1', '2'), ('U1', '4'))
small('F2', 'F2 5A', 840, 920, 120, '1', '2'); small('F3', 'F3 5A', 840, 920, 220, '1', '2'); small('F4', 'F4 5A', 840, 920, 320, '1', '2')
L = NET[('U1', '5')]; wire(L, pin('U1', '5'), (800, 120), pin('F2', '1')); wire(L, (800, 120), (800, 220), pin('F3', '1')); wire(L, (800, 220), (800, 320), pin('F4', '1'))
for i, (r, a) in enumerate((('F5', '5A'), ('F6', '5A'), ('F7', '1A'))): small(r, f'{r} {a}', 840, 920, 370 + 45 * i, '1', '2'); wire(L, (800, 320 + (i and 5 + 45 * i)), (800, 370 + 45 * i), pin(r, '1'))
T(1230, 362, 'Second fuse box: F5 Raspberry Pi, F6 CM5, F7 tray fan', 13, bold=True)
small('S2', 'S2 E-STOP', 970, 1080, 120, '1', '2', fill='#ffc9c9')
for i, (r, d) in enumerate((('SW9', 'left'), ('SW10', 'right'), ('SW13', 'batt.'), ('SW11', 'rear'))): small(r, f'{r} {d}', 1115 + i * 168, 1267 + i * 168, 120, 'COM', 'NO', 'COM', 'NO', 34, '#ffe3b8')
T(1425, 84, 'DOOR CUT-OFF: any of the four doors cuts the motor 12 V, even if the program hangs. SW13 is not bought yet.', 15, 'middle', True, '#b00000')
T(1425, 158, 'Drawn with all doors closed (switch pressed, COM joined to NO)', 11, 'middle')
go(('F2', '2'), ('S2', '1')); go(('S2', '2'), ('SW9', 'COM')); go(('SW9', 'NO'), ('SW10', 'COM')); go(('SW10', 'NO'), ('SW13', 'COM')); go(('SW13', 'NO'), ('SW11', 'COM'))
box('U2', '', 980, 200, 1160, 270, {'1': (220, 'IN+'), '2': (250, 'IN-')}, {'3': (220, 'OUT+'), '4': (250, 'OUT-')}, fill='#dfeafc'); title(1070, 192, 'U2', 'XL4015, set to 5.1 V first')
go(('F3', '2'), ('U2', '1'))
wire('+12V_MOT', pin('SW11', 'NO'), (1800, 120), (1800, Y12)); wire('+12V_MOT', (XM, Y12), (1920, Y12))
wire('+12V_AUX', pin('F4', '2'), (940, 320), (940, YAUX)); wire('+12V_AUX', (940, YAUX), (XA, YAUX))
wire('GND', pin('U2', '2'), (960, 250), (960, YG)); wire('GND', pin('U2', '4'), (1180, 250), (1180, YG)); wire('+5V', pin('U2', '3'), (1210, 220), (1210, Y5)); wire('+5V', (980, Y5), (X5, Y5))
wire('GND', pin('U1', '6'), (780, 250), (780, YG)); wire('GND', (XGL, YG), (XG, YG))
tb = {str(i + 1): (1880 + 40 * i, str(i + 1)) for i in range(12)}
box('TB1', '', 1850, 200, 2350, 270, bottom=tb, fill='#e6f4e6'); title(2100, 192, 'TB1', '12-way terminal strip'); T(2100, 226, 'Real joining point: 1-2 motors, 3-4 12 V, 5-6 5 V, 7-12 GND', 12, 'middle')
for n in tb:
    net = NET[('TB1', n)]; wire(net, pin('TB1', n), (pin('TB1', n)[0], {'+12V_MOT': Y12, '+12V_AUX': YAUX, '+5V': Y5, 'GND': YG}[net]))
for y, n, s in ((Y12, '+12V_MOT', '12 V motors (after E-stop and doors)'), (YAUX, '+12V_AUX', '12 V lights and metal sensor'), (Y5, '+5V', '5 V boards and sensors'), (YG, 'GND', 'GND = LOAD-, never the battery -')): T(1300, y - 5, s, 13, bold=True, fill=col(n))

# ---------- drivers and motors ----------
tracks = {'l': {}, 'r': {}}
def sig(side, net, y, x): tracks[side].setdefault(net, []).append((y, x))
D0 = 700
for i, (m, dn, mn) in enumerate((('1', 'DRV8825 no. 1, shutter', '17HS4401S'), ('2', 'DRV8825 no. 2, cradle', '17HS6001'), ('3', 'DRV8825 no. 3, cradle', '17HS6001'))):
    y = D0 + i * 240; a, mm = 'A' + m, 'M' + m
    box(a, '', 390, y - 20, 600, y + 160, {k: (y + 20 * j, n) for j, (k, n) in enumerate((('VMOT', 'VMOT'), ('GND1', 'GND'), ('GND2', 'GND'), ('M2', 'M2'), ('B2', 'B2'), ('B1', 'B1'), ('A1', 'A1'), ('A2', 'A2')))},
        {k: (y + 20 * j, n) for j, (k, n) in enumerate((('EN', 'EN'), ('STEP', 'STEP'), ('DIR', 'DIR'), ('VDD', 'VDD'), ('RST', 'RESET'), ('SLP', 'SLEEP'), ('M0', 'M0'), ('M1', 'M1')))}); title(495, y - 28, a, dn)
    box(mm, '', 60, y + 65, 200, y + 155, right={k: (y + 80 + 20 * j, n) for j, (k, n) in enumerate((('B-', 'coil 2 -'), ('B+', 'coil 2 +'), ('A+', 'coil 1 +'), ('A-', 'coil 1 -')))}, fill='#e8e8e8'); T(130, y + 57, f'{mm}  {mn}', 13, 'middle', True)
    for d, k in (('B2', 'B-'), ('B1', 'B+'), ('A1', 'A+'), ('A2', 'A-')): go((a, d), (mm, k))
    wire('+12V_MOT', (XM, y), pin(a, 'VMOT'))
    for k in ('GND1', 'GND2', 'M2'): wire('GND', (XGL, pin(a, k)[1]), pin(a, k))
    for k in ('EN', 'STEP', 'DIR', 'VDD', 'RST', 'SLP', 'M0', 'M1'): sig('l', NET[(a, k)], pin(a, k)[1], 600)
wire('+12V_MOT', (XM, Y12), (XM, D0 + 480)); wire('GND', (XGL, YG), (XGL, D0 + 540))
box('R1', '', 470, 1385, 600, 1435, right={'1': (1400, '3.3 V'), '2': (1420, 'EN')}, fill='#fff'); T(500, 1415, 'R1 10k', 12, 'middle', True)
for k in '12': sig('l', NET[('R1', k)], pin('R1', k)[1], 600)

# ---------- right-hand side ----------
XL = 1560                                              # left end of the part rows
def left_pin(ref, n): sig('r', NET[(ref, n)], pin(ref, n)[1], pin(ref, n)[0])
def rail(ref, n):
    net = NET[(ref, n)]; x, y = pin(ref, n); wire(net, (x, y), ({'+5V': X5, '+12V_AUX': XA, 'GND': XG}[net], y))
def head(y, s): T(XL, y, s, 15, bold=True, fill='#1d4f91')
y = 700; head(y - 30, 'Distance sensors (5 V echo cut to 3.3 V by 1k / 2k)')
for i, (r, w) in enumerate((('US1', 'plastic bin'), ('US2', 'metal bin'), ('US3', 'item'), ('US4', 'user'))):
    a, b = f'R{10+2*i}', f'R{11+2*i}'
    box(r, '', 1900, y - 14, 2140, y + 34, {'2': (y, 'TRIG'), '3': (y + 20, 'ECHO')}, {'1': (y, 'VCC'), '4': (y + 20, 'GND')}, fill='#dfeafc'); T(2020, y + 4, f'{r}  {"JSN-SR04T" if r == "US4" else "HC-SR04"}', 13, 'middle', True); T(2020, y + 22, w, 12, 'middle')
    small(a, f'{a} 1k', XL + 60, XL + 150, y + 20, '2', '1', h=20); small(b, f'{b} 2k', XL + 60, XL + 150, y + 60, '1', '2', h=20)
    go((r, '3'), (a, '1')); nx = XL + 30; net = NET[(a, '2')]
    wire(net, pin(a, '2'), (nx, y + 20)); wire(net, (nx, y + 20), (nx, y + 60), pin(b, '1')); sig('r', net, y + 20, nx); left_pin(r, '2')
    for n in '14': rail(r, n)
    rail(b, '2'); y += 90
y += 40; head(y - 24, 'Shutter and cradle switches')
for r, w in (('SW1', 'shutter closed'), ('SW2', 'shutter open'), ('SW3', 'cradle centre')):
    small(r, f'{r} {w}', XL + 60, XL + 280, y, 'NO', 'COM', 'NO', 'COM'); left_pin(r, 'NO'); rail(r, 'COM'); y += 40
small('SW5', 'SW5 cradle right', XL + 60, XL + 260, y, 'NC', 'COM', 'NC', 'COM'); small('SW4', 'SW4 cradle left', XL + 310, XL + 510, y, 'NC', 'COM', 'NC', 'COM')
left_pin('SW5', 'NC'); go(('SW5', 'COM'), ('SW4', 'NC')); rail('SW4', 'COM')
y += 80; head(y - 24, 'Door switches read by the program (4 doors in series)')
for i, (r, w) in enumerate((('SW8', 'rear'), ('SW12', 'batt.'), ('SW7', 'right'), ('SW6', 'left'))): small(r, f'{r} {w}', XL + 60 + 200 * i, XL + 220 + 200 * i, y, 'NO', 'COM', 'NO', 'COM', fill='#ffe3b8')
left_pin('SW8', 'NO'); go(('SW8', 'COM'), ('SW12', 'NO')); go(('SW12', 'COM'), ('SW7', 'NO')); go(('SW7', 'COM'), ('SW6', 'NO')); rail('SW6', 'COM')
y += 80; head(y - 26, 'Three metal sensors in parallel, isolated from the ESP32')
box('U4', '', XL + 60, y - 16, XL + 200, y + 36, {'4': (y, 'out'), '3': (y + 20, 'gnd')}, {'1': (y, 'led +'), '2': (y + 20, 'led -')}); T(XL + 130, y + 14, 'U4 PC817', 12, 'middle', True)
small('R8', 'R8 1k', XL + 260, XL + 340, y, '2', '1', h=20); go(('U4', '1'), ('R8', '2')); rail('R8', '1'); left_pin('U4', '4')
for i, (r, w) in enumerate((('B1', 'middle'), ('B2', 'front'), ('B3', 'back'))):
    v = y + 60 * i; box(r, '', 2000, v + 24, 2220, v + 76, {'BK': (v + 40, 'black')}, {'BN': (v + 40, 'brown'), 'BU': (v + 60, 'blue')}, fill='#dfeafc'); T(2105, v + 48, f'{r}  metal, {w}', 12, 'middle', True); T(2105, v + 64, 'NPN NO, 12 V', 11, 'middle'); rail(r, 'BN'); rail(r, 'BU')
    if i: wire(NET[(r, 'BK')], (1960, v - 20), (1960, v + 40), pin(r, 'BK'))
go(('U4', '2'), ('B1', 'BK'), (XL + 230, y + 20), (XL + 230, y + 40))
gx, gy = pin('U4', '3'); wire('GND', (gx, gy), (XL + 30, gy), (XL + 30, y + 210), (XG, y + 210))
y += 290; head(y - 26, 'Camera, Raspberry Pi 5 and processing tray (Pi 5 and CM5 are NOT confirmed)')
small('R20', 'R20 1k', XL + 60, XL + 150, y, '1', '2', h=20); small('R21', 'R21 1k', XL + 60, XL + 150, y + 40, '1', '2', h=20)
box('U10', '', 1790, y - 20, 1990, y + 120, {'10': (y, 'RXD pin 10'), '8': (y + 40, 'TXD pin 8')}, {'USB': (y, 'USB-A'), 'C5': (y + 60, 'USB-C 5.1V'), 'CG': (y + 80, 'USB-C GND')}, bottom={'ETH': (1840, 'network')}, opt=True, fill='#dfeafc'); T(1880, y + 70, 'U10  Pi 5', 14, 'middle', True)
box('U11', '', 1790, y + 150, 1990, y + 220, right={'C5': (y + 170, 'USB-C 5.1V'), 'CG': (y + 190, 'USB-C GND')}, top={'ETH': (1840, 'network')}, opt=True, fill='#dfeafc'); T(1845, y + 195, 'U11  CM5', 14, 'middle', True)
box('U5', '', 2080, y - 20, 2260, y + 30, {'USB': (y, 'USB')}, {'FPC': (y, 'socket')}, fill='#dfeafc'); T(2170, y + 20, 'U5  ESP32-S3-CAM', 13, 'middle', True)
box('J1', '', 2300, y - 20, 2400, y + 30, {'FPC': (y, '')}, fill='#dfeafc'); T(2350, y + 4, 'J1  OV3660', 13, 'middle', True); T(2350, y + 20, '24-way ribbon', 11, 'middle')
T(1996, y - 6, 'one USB cable', 11)
for u, f_, v, w in (('U8', 'F5', y + 60, 'for the Pi'), ('U9', 'F6', y + 170, 'for the CM5')):
    box(u, '', 2080, v - 20, 2320, v + 36, {'OUT+': (v, 'OUT+'), 'OUT-': (v + 20, 'OUT-')}, {'IN+': (v, 'IN+'), 'IN-': (v + 20, 'IN-')}, opt=True); T(2200, v - 4, f'{u}  12 V to 5.1 V', 12, 'middle', True); T(2200, v + 14, f'{w}, 5 A or more', 11, 'middle')
box('FAN1', '', 2080, y + 240, 2320, y + 290, right={'+': (y + 255, '+'), '-': (y + 275, '-')}, opt=True); T(2200, y + 270, 'FAN1  80 mm, 12 V', 12, 'middle', True)
go(('U5', 'USB'), ('U10', 'USB')); go(('U5', 'FPC'), ('J1', 'FPC')); go(('U10', 'ETH'), ('U11', 'ETH')); go(('R20', '2'), ('U10', '10')); go(('R21', '2'), ('U10', '8')); left_pin('R20', '1'); left_pin('R21', '1')
for a, b in (('U10', 'U8'), ('U11', 'U9')): go((a, 'C5'), (b, 'OUT+')); go((a, 'CG'), (b, 'OUT-')); rail(b, 'IN-')
rail('FAN1', '-')
for f_, k in (('F5', ('U8', 'IN+')), ('F6', ('U9', 'IN+')), ('F7', ('FAN1', '+'))): x, v = pin(*k); wire(NET[k], pin(f_, '2'), (XF[f_], pin(f_, '2')[1]), (XF[f_], v), (x, v))
y += 335; head(y - 26, 'Chamber lights')
box('U6', '', XL + 60, y - 16, XL + 240, y + 76, {'SIG': (y, 'SIG')}, {'V+': (y, 'V+'), 'V-': (y + 20, 'V-'), 'O+': (y + 40, 'OUT+'), 'O-': (y + 60, 'OUT-')}); T(XL + 125, y + 34, 'U6 MOSFET', 12, 'middle', True)
left_pin('U6', 'SIG'); rail('U6', 'V+'); rail('U6', 'V-')
for r, dy in (('LED1', 40), ('LED2', 100)): box(r, '', 2000, y + dy - 12, 2160, y + dy + 32, {'+': (y + dy, '+'), '-': (y + dy + 20, '-')}, fill='#fffbe0'); T(2090, y + dy + 14, f'{r} strip 12 V', 12, 'middle', True)
for k, o, x in (('+', 'O+', 1900), ('-', 'O-', 1870)):
    go(('U6', o), ('LED1', k)); a, b = pin('LED1', k), pin('LED2', k); wire(NET[('U6', o)], (x, a[1]), (x, b[1]), b)
y += 190; head(y - 26, 'Display (optional, not bought yet)')
box('U7', '', XL + 60, y - 16, XL + 240, y + 116, {'LV1': (y, 'LV1'), 'LV2': (y + 20, 'LV2'), 'LV': (y + 40, 'LV')}, {'HV1': (y, 'HV1'), 'HV2': (y + 20, 'HV2'), 'HV': (y + 60, 'HV'), 'GH': (y + 80, 'GND'), 'GL': (y + 100, 'GND')}, opt=True); T(XL + 135, y + 65, 'U7 level shifter', 12, 'middle', True)
box('DS1', '', 2000, y - 16, 2160, y + 36, {'SDA': (y, 'SDA'), 'SCL': (y + 20, 'SCL')}, {'VCC': (y, 'VCC'), 'GND': (y + 20, 'GND')}, opt=True); T(2080, y + 14, 'DS1 LCD', 12, 'middle', True)
go(('U7', 'HV1'), ('DS1', 'SDA')); go(('U7', 'HV2'), ('DS1', 'SCL'))
for r, n in (('U7', 'HV'), ('U7', 'GH'), ('U7', 'GL'), ('DS1', 'VCC'), ('DS1', 'GND')): rail(r, n)
for n in ('LV1', 'LV2', 'LV'): left_pin('U7', n)
main = {n: sum(a for a, _ in v) / len(v) for n, v in tracks['r'].items()}      # ESP32 pin order, before the pull-ups
y += 165; head(y - 24, 'Pull-ups to 3.3 V'); y0 = y
for i in range(6): r = f'R{i+2}'; small(r, f'{r} 10k', XL + 60, XL + 150, y, '2', '1', h=18); left_pin(r, '2'); wire('+3V3', pin(r, '1'), (XL + 190, y)); y += 20
wire('+3V3', (XL + 190, y0), (XL + 190, y), (XL + 60, y)); sig('r', '+3V3', y, XL + 60); bottom = y
wire('+5V', (X5, Y5), (X5, max(p[1] for k, p in pins.items() if NET[k] == '+5V' and p[0] > 1200))); wire('+12V_AUX', (XA, YAUX), (XA, max(p[1] for k, p in pins.items() if NET[k] == '+12V_AUX' and p[0] > 1200)))
wire('GND', (XG, YG), (XG, max(p[1] for k, p in pins.items() if k[0] == 'U7')))

# ---------- ESP32 in the middle, one vertical track per signal ----------
GP = {str(i + 1): n for i, n in enumerate(EL + ER)}
num = {v: k[1] for k, v in NET.items() if k[0] == 'U3' and not v.startswith('unconnected-')}
rs = sorted((n for n in main if n != '+3V3'), key=main.get); ls = ['MOT_EN_N', 'SHUT_STEP', 'SHUT_DIR', 'TILT_STEP', 'TILT_DIR']
EX1, EX2, EY = 900, 1130, 810
R = {num[n]: (EY + 50 * i, GP[num[n]].split('/')[0]) for i, n in enumerate(rs)}; Lp = {num[n]: (EY + 100 + 60 * i, GP[num[n]].split('/')[0]) for i, n in enumerate(ls)}; yb = EY + 50 * len(rs)
box('U3', '', EX1, EY - 50, EX2, yb, Lp, R, {'19': (960, '5V'), '14': (1040, 'GND')}, {'1': (1010, '3V3')}, fill='#cfe3ff')
T((EX1 + EX2) / 2, EY + 440, 'U3  ESP32', 20, 'middle', True); T((EX1 + EX2) / 2, EY + 462, 'WROOM-32, 38 pins', 13, 'middle')
wire('+5V', pin('U3', '19'), (960, 680), (980, 680), (980, Y5)); wire('GND', pin('U3', '14'), (1040, YG))
y3 = yb + 30; assert y3 % 20 == 10
def channel(side, xs, order):
    for x, n in zip(xs, order):
        ys = [a for a, _ in tracks[side][n]]
        for a, px in tracks[side][n]: wire(n, (x, a), (px, a))
        if n == '+3V3': ys.append(y3); wire(n, (x, y3), (1010, y3))
        else: e = pins[('U3', num[n])]; ys.append(e[1]); wire(n, e, (x, e[1])); T(e[0] + (8 if side == 'r' else -8), e[1] - 4, n, 10, 'start' if side == 'r' else 'end', fill=col(n))
        wire(n, (x, min(ys)), (x, max(ys)))
wire('+3V3', pin('U3', '1'), (1010, y3))
channel('l', range(640, 640 + 24 * 6, 24), ['+3V3', 'MOT_EN_N', 'SHUT_STEP', 'SHUT_DIR', 'TILT_STEP', 'TILT_DIR'])
up = [n for n in rs if main[n] < pins[('U3', num[n])][1]]; dn = [n for n in rs if n not in up]
channel('r', range(1250, 1250 + 16 * 18, 16), up + dn[::-1] + ['+3V3'])

# ---------- notes ----------
notes = ['How to read it', 'Same colour touching = same wire. A dot is a joint. Lines that cross without a dot do NOT touch.', '',
 'Doors', 'Each door has two micro switches. One cuts the motor 12 V, the other tells the program.', 'SW13 on the battery door is not bought yet (13 needed, 12 bought). Do not bridge its place with a wire.', 'The 5 V boards, the lights and the battery side stay live with a door open.',
 'Before service: press the E-stop, then open the battery isolator S1.', '',
 'Camera and Raspberry Pi', 'The camera board only takes pictures. The Pi names the item and answers the ESP32 in 2 s, or the item is given back.', 'Never connect USB between the Pi and U3, or a second 5 V to the camera or the Pi.',
 'Without a Pi: camera USB unplugged, R20 to camera pin 47, R21 to pin 21, camera 5V to TB1-5 and GND to TB1-11.', '',
 'Check on the real parts first', 'Converters U8 and U9: 5.1 V, and IN- joined to OUT-. LOAD polarity of U1; terminal order of the driver boards; camera pins 21 and 47; ribbon pin order.', 'Micro switch rating at 12 V DC; motor current; 100 uF on each driver VMOT.',
 'Not bought yet: SW13, U2, U4, U6-U11, DS1, B1-B3, US4, FAN1, S1, S2, TB1, fuses, LED strips.', '',
 'Spare, not wired', '3 motors 17HS4401, 4 or 5 DRV8825, 1 HC-SR04, second solar panel.']
ny = 1740
for n in notes:
    h = n in ('How to read it', 'Doors', 'Camera and Raspberry Pi', 'Check on the real parts first', 'Spare, not wired'); T(60, ny, n, 16 if h else 14, bold=h, fill='#1d4f91' if h else '#222'); ny += 22 if n else 10
T(60, 45, 'EcoPulse: full circuit on one page', 26, bold=True); T(640, 45, 'Draft 0.3, 29 Dec 2026. PROVISIONAL: never powered, not reviewed by an electrician. Do not power from this drawing.', 15, bold=True, fill='#b00000')

# ---------- trace the drawing and compare with the netlist ----------
def on(p, a, b): return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])
par = list(range(len(segs)))
def find(i):
    while par[i] != i: i = par[i]
    return i
err = []
for i, (n, a, b) in enumerate(segs):
    for j in range(i):
        m, c, d = segs[j]
        if any(on(p, c, d) for p in (a, b)) or any(on(p, a, b) for p in (c, d)):
            par[find(i)] = find(j)
            if n != m: err.append(f'{n} touches {m} at {a}{b} / {c}{d}')
        elif n != m and ((a[0] == b[0] == c[0] == d[0] or a[1] == b[1] == c[1] == d[1]) and (on(a, c, d) or on(c, a, b))): err.append(f'{n} lies on {m}')
grp = {}
for k, p in pins.items():
    g = {find(i) for i, (_, a, b) in enumerate(segs) if on(p, a, b)}
    if len(g) != 1: err.append(f'pin {k} on {len(g)} wires')
    else: grp[k] = g.pop()
for n in {NET[k] for k in pins}:
    g = {grp.get(k) for k in pins if NET[k] == n}
    if len(g) != 1: err.append(f'{n} is broken into {len(g)} pieces')
    if any(grp.get(k) in g and NET[k] != n for k in pins): err.append(f'{n} is shorted')
missing = [k for k, n in NET.items() if k not in pins and not n.startswith('unconnected-') and not k[0].startswith('#')]
if missing: err.append(f'not drawn: {missing}')
wires = []
for n, a, b in segs: wires.append(f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}" stroke="{col(n)}" stroke-width="{3.2 if n in ("+12V_MOT", "+12V_AUX", "+5V", "GND") else 2}" fill="none" stroke-linecap="round"/>')
pts = {p for _, a, b in segs for p in (a, b)}; nd = 0
for p in pts:
    arms = set()
    for _, a, b in segs:
        if on(p, a, b):
            for q in (a, b):
                if q != p: arms.add(((q[0] > p[0]) - (q[0] < p[0]), (q[1] > p[1]) - (q[1] < p[1])))
    if len(arms) >= 3: nd += 1; net = next(n for n, a, b in segs if on(p, a, b)); wires.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="4.5" fill="{col(net)}"/>')
open(sys.argv[2], 'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="DejaVu Sans, Arial, sans-serif"><rect width="{W}" height="{H}" fill="#fff"/>' + ''.join(wires) + ''.join(out) + '</svg>')
print('\n'.join(sorted(set(err))[:40]) if err else 'OK', f'\n{len(pins)} pins, {len({NET[k] for k in pins})} nets, {len({k[0] for k in pins})} parts, {nd} joints, bottom {bottom}')
sys.exit(bool(err))
