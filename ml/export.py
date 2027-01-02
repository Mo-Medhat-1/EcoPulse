#!/usr/bin/env python3
"""Step 3: quantize to int8, measure with the camera's own code, choose the confidence levels, export.

Usage: python export.py --work WORK [--out v1]
Reads photos.npz, best.keras and history.json from WORK. Writes the .tflite, ecopulse_model.h, metrics.json and
the plots to --out, and copies the header to firmware/ecopulse_camera. Needs git and g++ (cpp/build.sh).
"""
import argparse, json, os, shutil, struct, subprocess
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')
import numpy as np
import tensorflow as tf
from prepare import CLASSES, SEED
from train import SIZE, scaled, shrink

HERE = os.path.dirname(os.path.abspath(__file__))
CAMERA = os.path.join(HERE, '..', 'firmware', 'ecopulse_camera')
MAIN_MIN_CONF = 0.70              # CAM_MIN_CONF in ecopulse_main.ino
# Never below this, whatever the 2% rule says. Plastic is stricter because no sensor confirms it: on the validation
# photos 0.80 left 2 wrong items of 396, and the 0.723 of the 2% rule left 8 of 417, for 3 points fewer bottles.
FLOOR = dict(plastic=0.80, metal=MAIN_MIN_CONF)
WRONG_BIN = 0.02                  # accepted items of a class that may be something else


def balanced_rounding(model, sample):
    """Puts the 3x3 depthwise weights on the int8 grid before the converter does.
    Plain rounding ruins the first of these layers: its filters add up to almost zero, so a tiny error in the sum
    is multiplied by the bright input. Here each weight goes up or down, whichever mix of the 9 disturbs the real
    output least (all 512 are tried per filter)."""
    layers = [l for l in model.layers if isinstance(l, tf.keras.layers.DepthwiseConv2D)]
    inputs = tf.keras.Model(model.input, [l.input for l in layers]).predict(sample[:128], verbose=0)
    ups = (np.arange(512)[:, None] >> np.arange(9)) & 1
    rng = np.random.default_rng(SEED)
    for l, v in zip(layers, inputs):
        w, rest = l.get_weights()[0], l.get_weights()[1:]        # (3, 3, channels, 1)
        n, h, wd, ch = v.shape
        k, i, j = rng.integers(0, n, 20000), rng.integers(0, h - 2, 20000), rng.integers(0, wd - 2, 20000)
        near = np.stack([v[k, i + a, j + b] for a in range(3) for b in range(3)], 1).astype(np.float64)
        new = w.copy()
        for c in range(ch):
            step = np.abs(w[:, :, c, 0]).max() / 127
            if step == 0:
                continue
            q = np.round(w[:, :, c, 0].reshape(9).astype(np.float64) / step, 4)
            tries = np.floor(q) + ups * (np.ceil(q) > np.floor(q))
            e = tries - q
            m = near[:, :, c].T @ near[:, :, c]
            best = np.einsum('ij,jk,ik->i', e, m, e).argmin()
            new[:, :, c, 0] = (tries[best] * step).reshape(3, 3)
        l.set_weights([new] + rest)


def quantize(model, sample):
    c = tf.lite.TFLiteConverter.from_keras_model(model)
    c.optimizations = [tf.lite.Optimize.DEFAULT]
    c.representative_dataset = lambda: ([s[None]] for s in sample)
    c.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    c.inference_input_type = c.inference_output_type = tf.int8
    return c.convert()


def run_camera_code(work, pics, full=False):
    """Class shares from eco_vision.h + TFLite Micro built for this computer, and the memory it used."""
    data = b''.join(struct.pack('<ii', p.shape[1], p.shape[0]) + p.tobytes() for p in pics)
    r = subprocess.run([os.path.join(work, 'eco_run')], input=data, capture_output=True, check=True)
    rows = np.array([l.split() for l in r.stdout.decode().splitlines()], float)
    return rows if full else (rows[:, :4] + 128) / 256, int(r.stderr)      # softmax output is always 1/256 per step


def measures(p, y, src):
    pred = p.argmax(1)
    cm = np.zeros((4, 4), int)
    np.add.at(cm, (y, pred), 1)
    r = lambda a, b: round(float(a / b), 4) if b else None
    return dict(n=len(y), accuracy=r((pred == y).sum(), len(y)),
                accuracy_without_empty=r((pred == y)[y != 3].sum(), (y != 3).sum()),
                per_dataset={g: dict(accuracy=r((pred == y)[m].sum(), m.sum()), n=int(m.sum()))
                             for g in ('trashnet', 'drinking_waste', 'realwaste')
                             for m in [np.char.startswith(src.astype(str), g + '/')]},
                per_class={c: dict(precision=r(cm[k, k], cm[:, k].sum()), recall=r(cm[k, k], cm[k].sum()),
                                   n=int(cm[k].sum())) for k, c in enumerate(CLASSES)},
                per_source={s: dict(accuracy=r((pred == y)[src == s].sum(), (src == s).sum()), n=int((src == s).sum()))
                            for s in sorted(set(src))},
                confusion_rows_true_columns_predicted=cm.tolist())


def threshold(p, y, k):
    """Lowest confidence (steps of 1/256, what int8 can express) at which the accepted items of class k are
    at most WRONG_BIN something else."""
    conf, hit = p.max(1), p.argmax(1) == k
    for t in np.arange(64, 256) / 256:
        take = hit & (conf >= t)
        if take.any() and (y[take] != k).mean() <= WRONG_BIN:
            return float(t)
    return None


def machine(p, y, use):
    """What the kiosk would do with each picture when the thresholds in `use` are applied."""
    conf, pred = p.max(1), p.argmax(1)
    go = np.where((pred == 0) & (conf >= use['plastic']), 0, np.where((pred == 1) & (conf >= use['metal']), 1, 2))
    out = dict(answers_rows_true_columns_PLASTIC_METAL_NONE=
               {c: [int(((y == k) & (go == g)).sum()) for g in range(3)] for k, c in enumerate(CLASSES)})
    for k, c in ((0, 'plastic'), (1, 'metal')):
        a = go == k
        out[c] = dict(accepted=int(a.sum()), wrong_in_bin=int((a & (y != k)).sum()),
                      wrong_in_bin_rate=round(float((y[a] != k).mean()), 4) if a.any() else None,
                      recall=round(float((a & (y == k)).sum() / (y == k).sum()), 4))
    out['other_answered_as_plastic'] = f"{int(((y == 2) & (go == 0)).sum())} of {int((y == 2).sum())}"
    return out


def header(blob, use, path):
    hexes = [','.join(f'0x{b:02x}' for b in blob[i:i + 16]) for i in range(0, len(blob), 16)]
    ops = sorted({d['op_name'] for d in tf.lite.Interpreter(model_content=blob)._get_ops_details()} - {'DELEGATE'})
    with open(path, 'w') as f:
        f.write(f"""// Made by ml/export.py. Do not edit. Trained on public photos, not on photos from the kiosk.
// Input {SIZE}x{SIZE}x3 RGB int8, output int8 softmax: {', '.join(CLASSES)}.
// Operators: {', '.join(ops)}
#pragma once
#include <stdint.h>
#define ECO_MODEL_SIDE {SIZE}
#define ECO_MODEL_CLASSES {len(CLASSES)}
enum {{ {', '.join('ECO_' + c.upper() for c in CLASSES)} }};
// Lowest confidence that may be answered: the larger of a floor (plastic {FLOOR['plastic']:.2f}, because no sensor confirms it,
// metal {FLOOR['metal']:.2f}, what the main board asks for) and the level that kept wrong items in the bin at or under
// {WRONG_BIN:.0%} on the validation photos.
#define ECO_MIN_CONF_PLASTIC {use['plastic']:.8f}f
#define ECO_MIN_CONF_METAL {use['metal']:.8f}f
alignas(16) const unsigned char eco_model_tflite[] = {{
""" + ',\n'.join(hexes) + f"\n}};\nconst unsigned int eco_model_tflite_len = {len(blob)};\n")
    return ops


def plots(hist, start, best, cm, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ink, soft = '#191919', '#666666'
    plt.rcParams.update({'font.size': 10, 'text.color': ink, 'axes.labelcolor': soft, 'xtick.color': soft,
                         'ytick.color': soft, 'axes.edgecolor': '#cccccc'})
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    e = range(1, len(hist['loss']) + 1)
    for key, name, col in (('loss', 'Train (augmented photos)', '#257de0'), ('val_loss', 'Validation', '#f47230')):
        ax.plot(e, hist[key], color=col, lw=2, label=name)
    ax.axvline(start + .5, color='#999999', lw=1)
    top = ax.get_ylim()[1]
    ax.text(start + .8, top, 'fine-tuning starts', va='top', color=soft)
    ax.plot(best, hist['val_loss'][best - 1], 'o', ms=8, color='#f47230', mec='white', mew=2)
    ax.annotate(f"kept: epoch {best}, {hist['val_loss'][best - 1]:.3f}", (best, hist['val_loss'][best - 1]),
                xytext=(0, -20), textcoords='offset points', ha='center')
    ax.set(xlabel='Epoch', ylabel='Loss', ylim=(0, top)); ax.grid(axis='y', color='#eeeeee')
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(frameon=False); ax.set_title('Training and validation loss', loc='left', color=ink)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'loss.png')); plt.close(fig)

    from matplotlib.colors import LinearSegmentedColormap
    cm = np.array(cm); share = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(5.6, 4.8), dpi=160)
    ax.imshow(share, cmap=LinearSegmentedColormap.from_list('b', ['#f3f8fe', '#257de0', '#0d3f7a']), vmin=0, vmax=1)
    for i in range(4):
        for j in range(4):
            ax.text(j, i, f'{cm[i, j]}\n{share[i, j]:.0%}', ha='center', va='center',
                    color='white' if share[i, j] > .4 else ink)
    ax.set_xticks(range(4), CLASSES); ax.set_yticks(range(4), CLASSES)
    ax.set_xticks(np.arange(3) + .5, minor=True); ax.set_yticks(np.arange(3) + .5, minor=True)
    ax.grid(which='minor', color='white', lw=2); ax.tick_params(which='both', length=0)
    ax.spines[:].set_visible(False)
    ax.set(xlabel='Model said', ylabel='Really is'); ax.set_title('int8 model, public test photos', loc='left', color=ink)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'confusion.png')); plt.close(fig)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--work', required=True); a.add_argument('--out', default=os.path.join(HERE, 'v1'))
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = np.load(os.path.join(a.work, 'photos.npz'))
    y, s, src, small = d['y'], d['split'], d['source'], shrink(d['x'])
    tr, va, te = s == 0, s == 1, s == 2
    model = tf.keras.models.load_model(os.path.join(a.work, 'best.keras'))
    hist = json.load(open(os.path.join(a.work, 'history.json')))
    pf = {k: model.predict(scaled(small[m]), verbose=0) for k, m in (('val', va), ('test', te))}

    rng = np.random.default_rng(SEED)
    pick = rng.permutation(np.concatenate([rng.permutation(np.flatnonzero(tr & (y == k)))[:75] for k in range(4)]))
    balanced_rounding(model, scaled(small[pick]))
    blob = quantize(model, scaled(small[pick]))
    open(os.path.join(a.out, 'ecopulse_v1_int8.tflite'), 'wb').write(blob)

    # A first header with levels nobody can reach, to measure; then the real one.
    h = os.path.join(a.out, 'ecopulse_model.h')
    header(blob, dict(plastic=2, metal=2), h)
    subprocess.run([os.path.join(HERE, 'cpp', 'build.sh'), a.work, a.out], check=True)
    pq, arena = {}, 0
    for k, m in (('val', va), ('test', te)):
        pq[k], arena = run_camera_code(a.work, small[m])
    t = {c: threshold(pq['val'], y[va], k) for k, c in enumerate(CLASSES)}
    use = {c: max(FLOOR[c], t[c] or 1.1) for c in ('plastic', 'metal')}   # 1.1 = never answered
    ops = header(blob, use, h)
    shutil.copy(h, CAMERA)
    fl, q = measures(pf['test'], y[te], src[te]), measures(pq['test'], y[te], src[te])
    json.dump(dict(
        warning='Measured on public photos, NOT inside the kiosk. Do not quote as the accuracy of the machine.',
        model=dict(name='MobileNetV2 alpha 0.35, 96x96 RGB, int8 in and out', classes=CLASSES,
                   parameters=int(model.count_params()), tflite_bytes=len(blob), operators=ops,
                   arena_bytes=arena, arena_note='measured on a PC, 32-bit build, with the memory requests of the ESP32-S3 kernels'),
        data=json.load(open(os.path.join(a.work, 'data_report.json'))),
        training=dict(hist, representative_photos=len(pick)),
        test_float=fl, test_int8=q, int8_measured_with='firmware/ecopulse_camera/eco_vision.h + TFLite Micro on a PC',
        val_accuracy=dict(float=measures(pf['val'], y[va], src[va])['accuracy'], int8=measures(pq['val'], y[va], src[va])['accuracy']),
        int8_agrees_with_float_on_test=round(float((pf['test'].argmax(1) == pq['test'].argmax(1)).mean()), 4),
        thresholds=dict(rule=f'lowest confidence that keeps wrong items among the accepted ones <= {WRONG_BIN} on validation (int8)',
                        from_validation=t, floor=FLOOR, used_in_firmware=use),
        kiosk_decision=dict(val=machine(pq['val'], y[va], use), test=machine(pq['test'], y[te], use)),
    ), open(os.path.join(a.out, 'metrics.json'), 'w'), indent=1)
    plots(hist['history'], hist['head_epochs'], hist['best_epoch'], q['confusion_rows_true_columns_predicted'], a.out)
    print('float', fl['accuracy'], 'int8', q['accuracy'], 'bytes', len(blob), 'levels', t)


if __name__ == '__main__':
    main()
