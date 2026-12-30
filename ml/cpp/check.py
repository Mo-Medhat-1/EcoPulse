#!/usr/bin/env python3
"""Checks the files that go on the camera: python ml/cpp/check.py --work WORK   (after export.py)"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
import numpy as np
import tensorflow as tf
from PIL import Image
from export import CAMERA, run_camera_code
from train import scaled, shrink

a = argparse.ArgumentParser(description=__doc__); a.add_argument('--work', required=True); a = a.parse_args()
V1 = os.path.join(HERE, '..', 'v1')
text = open(os.path.join(V1, 'ecopulse_model.h')).read()
blob = open(os.path.join(V1, 'ecopulse_v1_int8.tflite'), 'rb').read()
assert text == open(os.path.join(CAMERA, 'ecopulse_model.h')).read(), 'the camera has another ecopulse_model.h'
assert bytes(int(h, 16) for h in re.findall('0x([0-9a-f]{2})', text)) == blob, 'header and .tflite differ'
print('header, .tflite and camera folder: same model')

subprocess.run([os.path.join(HERE, 'build.sh'), a.work, V1], check=True)
d = np.load(os.path.join(a.work, 'photos.npz')); pics = shrink(d['x'][d['split'] == 2][::5])
got, arena = run_camera_code(a.work, pics)
it = tf.lite.Interpreter(model_content=blob); it.allocate_tensors()
i, o = it.get_input_details()[0], it.get_output_details()[0]; si, zi = i['quantization']
want = []
for p in np.clip(np.round(scaled(pics) / si) + zi, -128, 127).astype(np.int8):
    it.set_tensor(i['index'], p[None]); it.invoke(); want.append((it.get_tensor(o['index'])[0].astype(int) + 128) / 256)
want = np.array(want); same = (got.argmax(1) == want.argmax(1)).mean()
print(f'{len(pics)} test photos: camera code and Python TFLite name the same class in {same:.1%}, '
      f'mean difference {np.abs(got - want).max(1).mean():.3f}; arena {arena} bytes')
assert same >= .97
ino = open(os.path.join(CAMERA, 'ecopulse_camera.ino')).read()
have = int(re.search(r'ARENA_BYTES = (\d+) \* 1024', ino)[1]) * 1024
assert have >= arena * 1.2, 'ARENA_BYTES too small'

# The shrink step against Pillow, on a picture shaped like a decoded camera frame (160x120).
big = [np.asarray(Image.fromarray(p).resize((160, 120), Image.BICUBIC)) for p in pics[:60]]
one = run_camera_code(a.work, big)[0]
two = run_camera_code(a.work, [np.asarray(Image.fromarray(b).resize((96, 96), Image.BOX)) for b in big])[0]
print(f'160x120 shrunk by the camera code or by Pillow: mean output difference {np.abs(one - two).max(1).mean():.3f}')
assert np.abs(one - two).max(1).mean() < .05

use = json.load(open(os.path.join(V1, 'metrics.json')))['thresholds']['used_in_firmware']
rows = run_camera_code(a.work, pics, full=True)[0]
for r, p in zip(rows, got):       # the camera accepts exactly what the report counted as accepted
    level = {0: use['plastic'], 1: use['metal']}.get(int(p.argmax()), 9)
    assert int(r[4]) == p.argmax() and bool(r[5]) == (p.max() >= level), r
print(f'accepted by the camera code: {int(rows[:, 5].sum())} of {len(rows)}, as in metrics.json')
print('PASS')
