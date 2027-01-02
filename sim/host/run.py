#!/usr/bin/env python3
"""Compiles ecopulse_main and ecopulse_test for a PC and runs every scenario in scenarios.h.

Usage: python3 sim/host/run.py [part of a scenario name]     needs gcc, g++ and libmbedtls-dev
With a name it also prints the serial log.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
only = sys.argv[1] if len(sys.argv) > 1 else ''
pool = ThreadPoolExecutor(min(4, os.cpu_count() or 1))


def compile_all(jobs):
    for done in [pool.submit(subprocess.run, [str(a) for a in j], check=True) for j in jobs]:
        done.result()


with tempfile.TemporaryDirectory() as t:
    inc, cpp = ['-I', HERE / 'include'], ['g++', '-std=c++17', '-Wall', '-O1', '-c']
    jobs = [['gcc', '-Wall', '-c', *inc, f'-Dchip_init={f}_init', ROOT / f'sim/wokwi/{chip}.chip.c', '-o', f'{t}/{f}.o']
            for f, chip in (('mech', 'mechanism'), ('cam', 'camera'))]
    for name, flags in (('main', []), ('test', ['-DTEST_SKETCH'])):
        jobs.append([*cpp, *inc, *flags, HERE / 'sim.cpp', '-o', f'{t}/sim_{name}.o'])
        jobs.append([*cpp, *inc, '-include', 'Arduino.h', '-x', 'c++',
                     ROOT / f'firmware/ecopulse_{name}/ecopulse_{name}.ino', '-o', f'{t}/{name}.o'])
    compile_all(jobs)
    compile_all([['g++', f'{t}/{n}.o', f'{t}/sim_{n}.o', f'{t}/mech.o', f'{t}/cam.o', '-lmbedcrypto', '-o', f'{t}/{n}']
                 for n in ('main', 'test')])

    def run(job):
        program, scenario = job
        try:
            p = subprocess.run([program, scenario], capture_output=True, text=True, timeout=60,
                               env={**os.environ, **({'V': '1'} if only else {})})
            verdict = (p.stdout.splitlines() or [f'crashed, code {p.returncode}'])[-1]   # the chips print too
            return scenario, p.returncode == 0 and verdict == 'PASS', p.stderr + verdict
        except subprocess.TimeoutExpired:
            return scenario, False, 'took too long'

    todo = [(f'{t}/{n}', s) for n in ('main', 'test')
            for s in subprocess.run([f'{t}/{n}'], capture_output=True, text=True, check=True).stdout.splitlines() if only in s]
    results = list(pool.map(run, todo))

for scenario, ok, text in results:
    print(f'{scenario:32}{text if only or not ok else "PASS"}')
failed = sum(not ok for _, ok, _ in results)
print(f'{len(results) - failed} of {len(results)} scenarios pass')
sys.exit(failed > 0 or not results)
