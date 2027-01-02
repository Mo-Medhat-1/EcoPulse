#!/usr/bin/env python3
"""EcoPulse points code: reference implementation of docs/points-code-spec.md.

  python3 points_code.py newkey                                  a new secret key and its check value
  python3 points_code.py keycheck                                check value of a key you type (hidden)
  python3 points_code.py code MACHINE COUNTER PLASTIC METAL      code with the public TEST key
  python3 points_code.py vectors                                 rewrite points_code_vectors.json

The key belongs in the board and in the server's secrets, never in a file of this project.
"""
import getpass
import hmac
import json
import pathlib
import secrets
import sys

VERSION = 1
TEST_KEY = bytes(range(32))         # public, for machine 0 and the test vectors only
MAX_ITEMS = 20                      # SESSION_MAX_ITEMS in ecopulse_main.ino
WINDOW = 300                        # sessions searched on each side of the newest one seen
POINTS_PLASTIC, POINTS_METAL = 10, 15
VECTORS = pathlib.Path(__file__).with_name('points_code_vectors.json')


def points_code(key, machine, counter, plastic, metal):
    """Ten digits, without the space the display puts in the middle."""
    msg = (bytes([VERSION]) + machine.to_bytes(2, 'big') + counter.to_bytes(4, 'big')
           + bytes([plastic, metal]))
    return f'{int.from_bytes(hmac.digest(key, msg, "sha256")[:8], "big") % 10**10:010d}'


def key_check(key):
    return hmac.digest(key, b'EcoPulse key check', 'sha256')[:4].hex()


def verify(typed, key, machine, newest, used):
    """Checks what a student typed. Saves nothing.

    newest = highest counter already accepted for this machine (0 at the start)
    used   = counters already accepted for this machine
    Returns ('ok', counter, plastic, metal, points), ('used',) or ('wrong',).
    """
    digits = ''.join(str(int(c)) for c in typed if c.isdecimal())    # also Arabic digits
    if len(digits) != 10 or machine == 0 or key == TEST_KEY:
        return ('wrong',)
    found = [(c, p, m)
             for c in range(max(1, newest - WINDOW), min(newest + WINDOW, 2**32 - 1) + 1)
             for p in range(MAX_ITEMS + 1) for m in range(MAX_ITEMS + 1 - p)
             if p + m and points_code(key, machine, c, p, m) == digits]
    if not found:
        return ('wrong',)
    if any(c in used for c, _, _ in found):
        return ('used',)
    # Two matches are about a 1 in 70,000 event: pay the smaller one
    points, c, p, m = min((p * POINTS_PLASTIC + m * POINTS_METAL, c, p, m) for c, p, m in found)
    return ('ok', c, p, m, points)


CASES = [(0, 1, 1, 0), (0, 1, 0, 1), (0, 1, 1, 1), (1, 1, 1, 0), (1, 2, 1, 0), (1, 42, 3, 2), (1, 42, 2, 3),
         (1, 255, 20, 0), (1, 256, 0, 20), (1, 65536, 10, 10), (258, 16909060, 5, 6), (65535, 4294967295, 255, 255)]


def main(args):
    if args[:1] == ['newkey']:
        key = secrets.token_bytes(32)
        print('key        ', key.hex(), '\nkey check  ', key_check(key))
        print('Type it in ecopulse_provision and in the server secrets. Do not save it in a file or a chat.')
    elif args[:1] == ['keycheck']:
        print('key check  ', key_check(bytes.fromhex(getpass.getpass('key: '))))
    elif args[:1] == ['code'] and len(args) == 5:
        c = points_code(TEST_KEY, *map(int, args[1:]))
        print('TEST CODE', c[:5], c[5:])
    elif args == ['vectors']:
        leading_zero = next(n for n in range(1, 10**6) if points_code(TEST_KEY, 1, n, 1, 1)[0] == '0')
        rows = [dict(zip(('machine', 'counter', 'plastic', 'metal'), c), code=points_code(TEST_KEY, *c))
                for c in CASES + [(1, leading_zero, 1, 1)]]
        VECTORS.write_text('{\n "key": "public test key: bytes 0, 1, 2 ... 31",\n "vectors": [\n  '
                           + ',\n  '.join(map(json.dumps, rows)) + '\n ]\n}\n')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
