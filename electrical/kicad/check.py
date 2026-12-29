#!/usr/bin/env python3
"""Compares the KiCad netlist with the wires drawn in the CAD and the Wokwi sketch pins.

Usage: kicad-cli sch export netlist -o /tmp/ecopulse.net EcoPulse.kicad_sch
       python3 check.py /tmp/ecopulse.net
"""
import json, os, re, sys
from generate import EL, ER, PINS, SHEETS
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
t = open(sys.argv[1]).read(); t = t[t.index('(nets'):]
nets = {}
for part in t.split('(net (code')[1:]:
    name = re.search(r'\(name "([^"]*)"\)', part)[1]
    nets[name] = set(re.findall(r'\(node \(ref "([^"]*)"\) \(pin "([^"]*)"\)', part))
of = {p: n for n, ps in nets.items() for p in ps}
bad = []

# 1. CAD wires -> pairs of schematic pins. Coordinates are those in cad_wires.json.
def near(v, table): return min(table, key=lambda k: abs(k[0] - v))[1]
def num(v): return float(str(v).replace(' mm', ''))
RAIL = {52.5: ('U3', '19'), 49.5: ('U3', '14'), 2.5: ('U3', '1')}
SPOT = {(69, 22): ('U3', '28'), (69, 18): ('U3', '28'), (92, 22): ('R10', '1'), (92, 18): ('R10', '2'), (102, 22): ('R12', '1'), (102, 18): ('R12', '2'),
        (112, 22): ('R14', '1'), (112, 18): ('R14', '2'), (122, 22): ('R16', '1'), (122, 18): ('R16', '2'), (80, 22): ('U4', '2'), (77, 22): ('R8', '1'), (80, 33): ('U4', '4')}
DRVP = {8: 'VMOT', 12.8: 'GND1', 10: 'VDD', 25: 'STEP', 30: 'DIR', 20: 'EN'}
SW = dict(sw_closed='SW1', sw_open='SW2', sw_home='SW3', sw_l='SW4', sw_r='SW5', sw_door_l='SW6', sw_door_r='SW7', sw_door_b='SW8', sw_door_bat='SW12')
def pin(e):
    n = e[0]
    if n == 'battery': return ('BT1', '2' if '{battery.length' in str(e[1]) else '1')      # CAD step 68 takes + from the post at 28 mm; the posts carry no mark
    x, y, z = (num(v) for v in e[1:])
    if n == 'board_main':
        if y > 15: i = round((x - 11.1) / 2.54); return ('U3', str(i + (1 if z > 30 else 20)))
        return RAIL.get(z) or SPOT[(x, z)]
    if n == 'term': return ('TB1', str(12 - round((x - 2.5 - 2) / 10)))
    if n == 'charger': return ('U1', near(x, [(52, '5'), (30, '6'), (96, '3'), (74, '4'), (140, '1'), (118, '2')]))
    if n == 'fuse_box': return near(x, [(100, ('F2', '1')), (75, ('F2', '2')), (50, ('F3', '2')), (25, ('F4', '2'))])
    if n == 'fuse_box2': return near(x, [(100, ('F5', '1')), (75, ('F5', '2')), (50, ('F6', '2')), (25, ('F7', '2'))])
    if n in ('conv_pi', 'conv_cm'): return ('U8' if n == 'conv_pi' else 'U9', near(x, [(10, 'IN+'), (22, 'IN-')]))
    if n == 'fan': return ('FAN1', near(x, [(10, '+'), (16, '-')]))
    if n == 'pi5': return ('U10', 'USB' if x > 80 else near(x, [(17, '8'), (20, '10')]))
    if n == 'estop': return ('S2', '1' if x < 0 else '2')
    if n == 'buck': return ('U2', {(3, 31): '1', (3, 7): '2', (63, 31): '3', (63, 7): '4'}[(x, z)])
    if n.startswith('drv_'): return ('A' + n[4], DRVP[z])
    if n in SW: return (SW[n], near(x, [(-11, 'COM'), (9, 'NO'), (-1, 'NC')]))
    if n == 'cradle.sensor': return ('B1', 'BN' if x > 0 else 'BU' if x < 0 else 'BK')
    if n == 'cam_1': return ('U5', {-20.3: 'USB'}[x])
    if n == 'mosfet': return ('U6', near(z, [(18, 'V+' if x < 20 else 'SIG'), (14, 'O+'), (10, 'O-'), (6, 'V-')]))
    if n in ('led_1', 'led_2'): return ('LED' + n[4], '+' if x < 5 else '-')
    if n == 'fuse_main': return ('F1', '1' if x < 20 else '2')
    if n == 'isolator': return ('S1', '1' if x > 0 else '2')
    raise KeyError(e)
SERIES = {frozenset([('U3', '29'), ('U10', '10')]): 'R20', frozenset([('U3', '35'), ('U10', '8')]): 'R21'}   # 1k drawn as a plain wire in the CAD
CUTOFF = [('S2', '2'), ('SW9', 'COM'), ('SW9', 'NO'), ('SW10', 'COM'), ('SW10', 'NO'), ('SW13', 'COM'), ('SW13', 'NO'), ('SW11', 'COM'), ('SW11', 'NO'), ('TB1', '1')]   # added after the CAD
wires = 0
pairs = [(CUTOFF[i], CUTOFF[i + 1]) for i in range(0, len(CUTOFF), 2)]
cutoff_ok = all(of.get(a) and of.get(a) == of.get(b) for a, b in pairs) and len({of[a] for a, _ in pairs}) == len(pairs)
if not cutoff_ok: bad.append('door cut-off SW9, SW10, SW13, SW11 is not in series between the E-stop and +12V_MOT')
if {of[(f'A{i}', 'VMOT')] for i in (1, 2, 3)} != {of[('SW11', 'NO')]}: bad.append('a driver gets 12 V without passing the doors')
def same(a, b, why):
    global wires; wires += 1
    r = SERIES.get(frozenset([a, b]))
    if {a, b} == {('S2', '2'), ('TB1', '1')}: ok = cutoff_ok
    elif r: ok = {of[a], of[b]} == {of[(r, '1')], of[(r, '2')]}
    else: ok = of.get(a) is not None and of.get(a) == of.get(b)
    if not ok: bad.append(f'{why}: {a} on {of.get(a)}, {b} on {of.get(b)}')
for st in json.load(open(f'{REPO}/electrical/kicad/cad_wires.json'))['steps']:
    for w in st['wires']:
        a, b = w['from'], w['to']; why = f'CAD step {st["step"]}'
        first = a[0][0] if isinstance(a[0], list) else a[0]
        if first.startswith('mot_'):                 # 4-way ribbon, checked as coils
            m = {'mot_shut': '1', 'mot_tilt_a': '2', 'mot_tilt_b': '3'}[first]
            for d, k in (('A1', 'A+'), ('A2', 'A-'), ('B1', 'B+'), ('B2', 'B-')): same(('A' + m, d), ('M' + m, k), why)
        elif first.startswith('us_'):
            for i, e in enumerate(b): same(('US' + first[3], str(i + 1)), pin(e), why)
        elif first.startswith('canopy'): same(('F8', '2'), ('U1', '1'), why); same(('PV1', '2'), ('U1', '2'), why); same(('PV1', '1'), ('F8', '1'), why)
        elif first in ('conv_pi', 'conv_cm'):         # USB-C lead: 5.1 V and GND in one cable
            for o, k in (('OUT+', 'C5'), ('OUT-', 'CG')): same(('U8' if first == 'conv_pi' else 'U9', o), ('U10' if first == 'conv_pi' else 'U11', k), why)
        elif first in ('cradle.sensor_f', 'cradle.sensor_r'):   # 3-wire cable to the middle sensor
            for k in ('BN', 'BU', 'BK'): same(('B2' if first.endswith('f') else 'B3', k), ('B1', k), why)
        else: same(pin(a), pin(b), why)

if of[('U10', 'ETH')] != of[('U11', 'ETH')]: bad.append('no network cable between the Pi and the CM5 (CAD step 65, text only)')
if of[('U5', 'FPC')] != of[('J1', 'FPC')]: bad.append('camera ribbon')

# 2. Sketch pins
src = open(f'{REPO}/sim/wokwi/sketch.ino').read(); num_of = {n: str(i + 1) for i, n in enumerate(EL + ER)}
gpio = {int(re.match(r'GPIO(\d+)', n)[1]): p for n, p in num_of.items() if n.startswith('GPIO')}
WANT = dict(SHUT_STEP='SHUT_STEP', SHUT_DIR='SHUT_DIR', TILT_STEP='TILT_STEP', TILT_DIR='TILT_DIR', EN='MOT_EN_N', SW_CLOSED='SW_CLOSED', SW_OPEN='SW_OPEN', SW_HOME='SW_HOME', SW_ENDS='SW_ENDS',
            DOORS='DOORS', TRIG_BINS='TRIG_BINS_USER', TRIG_ITEM='TRIG_ITEM', ECHO_PLASTIC='ECHO_PLASTIC', ECHO_METAL='ECHO_METAL', ECHO_ITEM='ECHO_ITEM', ECHO_USER='ECHO_USER', METAL='METAL_N',
            CAM_TX='CAM_TX', CAM_RX='CAM_RX', LED='LED_EN', SDA='SDA', SCL='SCL')
found = {k: int(v) for k, v in re.findall(r'PIN_(\w+) = (\d+)', src)}
for k, n in WANT.items():
    if of.get(('U3', gpio.get(found.get(k)))) != n: bad.append(f'sketch PIN_{k}={found.get(k)}: schematic has {of.get(("U3", gpio.get(found.get(k))))}, expected {n}')
if set(found) != set(WANT): bad.append(f'sketch pins not covered: {set(found) ^ set(WANT)}')

# 3. Rails must stay apart, and every pin is either wired or marked unused
rails = {'GND': ('U1', '6'), 'BAT-': ('U1', '4'), 'PV-': ('U1', '2'), 'PV+': ('U1', '1'), 'PV+ raw': ('PV1', '1'), 'BAT+': ('U1', '3'), 'BAT+ raw': ('BT1', '1'), 'LOAD+': ('U1', '5'),
         'F2 out': ('F2', '2'), 'F3 out': ('F3', '2'), 'E-stop out': ('S2', '2'), '12V mot': ('SW11', 'NO'), '12V aux': ('F4', '2'), '5V': ('U2', '3'), '3V3': ('U3', '1'),
         'F5 out': ('F5', '2'), 'F6 out': ('F6', '2'), 'F7 out': ('F7', '2'), 'Pi 5.1V': ('U8', 'OUT+'), 'CM5 5.1V': ('U9', 'OUT+')}
if len({of[p] for p in rails.values()}) != len(rails): bad.append('two power rails are shorted: ' + str({k: of[p] for k, p in rails.items()}))
for n, ps in nets.items():
    if len(ps) == 1 and not n.startswith('unconnected-'): bad.append(f'net {n} has one pin only: {ps}')
unused = sorted(p for n, ps in nets.items() if n.startswith('unconnected-') for p in ps)
print('\n'.join(bad) if bad else 'OK', f'\n{wires} CAD connections, {len(WANT)} sketch pins, {len(rails)} rails checked. {len(nets) - len(unused)} nets.')
print('Marked unused:', ', '.join('.'.join(p) for p in unused)); sys.exit(bool(bad))
