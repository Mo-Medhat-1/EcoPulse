#!/usr/bin/env python3
"""Checks that the ESP32 code and points_code.py give the same codes, and the verifier's rules.

Usage: python3 tools/check_points_code.py      needs g++ and libmbedtls-dev
The C code is cut out of ecopulse_main.ino itself, so there is no second copy to go stale.
"""
import json
import pathlib
import random
import re
import secrets
import subprocess
import tempfile

import points_code as pc

ROOT = pathlib.Path(__file__).resolve().parent.parent
ino = (ROOT / 'firmware/ecopulse_main/ecopulse_main.ino').read_text()
assert ino == (ROOT / 'sim/wokwi/sketch.ino').read_text(), 'sim/wokwi/sketch.ino is not a copy of ecopulse_main.ino'
assert int(re.search(r'SESSION_MAX_ITEMS = (\d+)', ino)[1]) == pc.MAX_ITEMS, 'different session limits'

# 1. Same codes in C and Python: the saved vectors, then random ones
saved = json.loads(pc.VECTORS.read_text())['vectors']
cases = [(v['machine'], v['counter'], v['plastic'], v['metal']) for v in saved]
for c, v in zip(cases, saved):
    assert pc.points_code(pc.TEST_KEY, *c) == v['code'], ('Python differs from the saved vector', v)
rnd = random.Random(1)
cases += [(rnd.getrandbits(16), rnd.getrandbits(32), rnd.getrandbits(8), rnd.getrandbits(8)) for _ in range(5000)]
part = ino[ino.index('// ---------- Points code'):ino.index('// ---------- End of points code')]
MAIN = '''
int main() {
  uint8_t key[32]; testKey(key); unsigned long a, b, c, d; char out[12];
  while (scanf("%lu %lu %lu %lu", &a, &b, &c, &d) == 4) { pointsCode(key, a, b, c, d, out); puts(out); }
}'''
with tempfile.TemporaryDirectory() as t:
    src = pathlib.Path(t, 'code.cpp')
    src.write_text('#include <cstdint>\n#include <cstdio>\n#include <psa/crypto.h>\n' + part + MAIN)
    subprocess.run(['g++', '-Wall', '-Werror', src, '-o', t + '/code', '-lmbedcrypto'], check=True)
    got = subprocess.run([t + '/code'], input='\n'.join(' '.join(map(str, c)) for c in cases),
                         capture_output=True, text=True, check=True).stdout.splitlines()
want = [(lambda s: f'{s[:5]} {s[5:]}')(pc.points_code(pc.TEST_KEY, *c)) for c in cases]
assert len(got) == len(want), 'missing answers'
for c, g, w in zip(cases, got, want):
    assert g == w, ('C and Python differ', c, g, w)

# 2. The verifier
key = secrets.token_bytes(32)
code = pc.points_code(key, 7, 42, 3, 2)
assert pc.verify(f'{code[:5]} {code[5:]}', key, 7, 40, set()) == ('ok', 42, 3, 2, 60)
assert pc.verify(code.translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')), key, 7, 40, set())[0] == 'ok'
assert pc.verify(code, key, 7, 42, {42}) == ('used',), 'a replay was accepted'
assert pc.verify(pc.points_code(key, 7, 42, 2, 2), key, 7, 42, {42}) == ('used',), 'an earlier code of a paid session'
assert pc.verify(code, key, 7, 50, {50})[0] == 'ok', 'a late code inside the window'
assert pc.verify(code, key, 7, 42 + pc.WINDOW + 1, set()) == ('wrong',), 'older than the window'
assert pc.verify(pc.points_code(key, 7, 400, 1, 0), key, 7, 0, set()) == ('wrong',), 'past the window'
assert pc.verify(code, key, 8, 40, set()) == ('wrong',), 'another machine'
assert pc.verify(code, secrets.token_bytes(32), 7, 40, set()) == ('wrong',), 'another key'
assert pc.verify(pc.points_code(pc.TEST_KEY, 0, 1, 1, 0), pc.TEST_KEY, 0, 0, set()) == ('wrong',), 'a TEST code'

# 3. No key-like text in the files that deal with keys
for f in subprocess.run(['git', '-C', ROOT, 'ls-files', '-co', '--exclude-standard', 'firmware', 'tools', 'sim', 'docs', '.github'],
                        capture_output=True, text=True, check=True).stdout.splitlines():
    if pathlib.Path(f).suffix in ('.ino', '.py', '.json', '.md', '.h', '.c', '.yml', '.txt'):
        assert not re.search(r'(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])', (ROOT / f).read_text()), f'{f} holds something like a key'

print(f'OK: {len(saved)} vectors and {len(cases) - len(saved)} random codes match, verifier rules hold, no key in the files')
