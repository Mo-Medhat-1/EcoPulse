#!/usr/bin/env python3
"""The one daily energy budget of the kiosk, without a Raspberry Pi. Calculated, nothing measured on real parts.

python3 tools/energy_budget.py          writes the tables in docs/energy-budget.md
python3 tools/energy_budget.py check    fails if that file or docs/spec.md shows other numbers
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOC, SPEC = ROOT / 'docs/energy-budget.md', ROOT / 'docs/spec.md'
START, END = '<!-- tables: written by tools/energy_budget.py -->', '<!-- end of tables -->'

ITEMS = (200, 400)            # items a day, ASSUMED
MOTOR_S = (15, 25)            # seconds with the motors powered per item. sim/host: 8.3 s when the person is quick
MOTOR_W = (15, 30)            # all three motors, 1 A per coil. ASSUMED 5 W and 10 W each, heat in the driver included
LIGHT_W, LIGHT_S = (9, 15), (1, 2.5)   # 0.7 s in the simulation, up to 2.3 s if the camera is slow
CONVERTER = (.85, .80)        # XL4015 efficiency, ASSUMED

# Always on, 24 h: name, volts, expected mA, high mA, where the number comes from
ALWAYS = [
    ('ESP32-S3-CAM: camera and its own Wi-Fi always on', 5, 300, 400, 'ASSUMED, the largest load: measure it first'),
    ('Main ESP32 board, Wi-Fi off', 5, 80, 120, 'ASSUMED'),
    ('LCD 1602 with backlight', 5, 30, 50, 'Waveshare lists 26 mA for its module; ours may differ'),
    ('3 x HC-SR04', 5, 45, 60, 'ASSUMED 15 mA each, as if always measuring'),
    ('JSN-SR04T', 5, 30, 40, 'ASSUMED'),
    ('Pull-ups, PC817, small parts', 5, 10, 20, 'ASSUMED'),
    ('3 x metal sensor LJ12A3', 12.8, 30, 60, 'ASSUMED 10 mA each'),
    ('3 x DRV8825, motors off', 12.8, 15, 24, 'TI data sheet: 5 mA typical, 8 mA maximum each (at 24 V)'),
    ('Solar controller itself', 12.8, 20, 30, 'ASSUMED'),
]
PANEL_CLEAR, PANEL_SHADED = 560, 280                 # as already in the spec
DECEMBER = round(160 * 1.97 * .65, -1)               # W x sun hours x losses (PWM, heat, dust), ASSUMED


def rows(high):
    out = []
    for name, volts, *ma, why in ALWAYS:
        wh = volts * ma[high] / 1000 * 24 / (CONVERTER[high] if volts == 5 else 1)
        out.append((name, f'{volts} V, {ma[0]} mA (high {ma[1]})', wh, why))
    out.append(('Motors', f'{MOTOR_W[0]} W for {MOTOR_S[0]} s an item (high {MOTOR_W[1]} W, {MOTOR_S[1]} s)',
                ITEMS[high] * MOTOR_S[high] * MOTOR_W[high] / 3600, 'power ASSUMED, time from the simulation plus waiting'))
    out.append(('LED strip', f'{LIGHT_W[0]} W for {LIGHT_S[0]} s an item (high {LIGHT_W[1]} W, {LIGHT_S[1]} s)',
                ITEMS[high] * LIGHT_S[high] * LIGHT_W[high] / 3600, 'power ASSUMED, time from the simulation'))
    return out


low, high = rows(0), rows(1)
TOTAL, HIGH = (round(sum(r[2] for r in t)) for t in (low, high))
table = ['| Load | Used in the sum | Wh a day | High Wh | Where the number comes from |', '|---|---|---|---|---|']
table += [f'| {a[0]} | {a[1]} | {a[2]:.1f} | {b[2]:.1f} | {a[3]} |' for a, b in zip(low, high)]
table += [f'| **Total** | {ITEMS[0]} items a day (high {ITEMS[1]}) | **{TOTAL}** | **{HIGH}** | |', '',
          '| One 160 W panel | Wh a day | Load, times over | High load, times over |', '|---|---|---|---|']
table += [f'| {n} | {w:.0f} | {w / TOTAL:.1f} | {w / HIGH:.1f} |' for n, w in (
    ('Clear day', PANEL_CLEAR), ('Shaded half the day', PANEL_SHADED),
    ('Average December day', DECEMBER), ('December, shaded half the day', DECEMBER / 2))]
LINE = f'- Load {TOTAL} Wh/day expected, {HIGH} high, without a Pi (table in `docs/energy-budget.md`, calculated, not measured)'

if __name__ == '__main__':
    text = DOC.read_text(encoding='utf-8')
    new = text[:text.index(START)] + START + '\n' + '\n'.join(table) + '\n' + text[text.index(END):]
    if sys.argv[1:] == ['check']:
        assert new == text, 'docs/energy-budget.md is old: run python3 tools/energy_budget.py'
        assert LINE in SPEC.read_text(encoding='utf-8'), f'docs/spec.md must say: {LINE}'
        print(f'OK: {TOTAL} Wh a day, high {HIGH}, in both documents')
    else:
        DOC.write_text(new, encoding='utf-8')
        print('\n'.join(table + ['', LINE]))
