#!/usr/bin/env python3
"""Step 2: train MobileNetV2 0.35 at 96x96. First the new last layer, then the top blocks slowly.

Usage: python train.py --work WORK [--epochs 60]
Reads WORK/photos.npz from prepare.py. Writes WORK/best.keras and WORK/history.json. Next: export.py
"""
import argparse, json, os, time
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')
import numpy as np
import tensorflow as tf
from prepare import CLASSES, CACHE, SEED

SIZE, BATCH = 96, 64
HEAD_EPOCHS = 12


def shrink(x):                    # CACHE -> SIZE for validation, test and quantization
    from PIL import Image
    return np.array([np.asarray(Image.fromarray(i).resize((SIZE, SIZE), Image.BOX)) for i in x])


def geometry(x):
    """Any rotation, flips, zoom, shift and stretch in one resampling step, CACHE -> SIZE."""
    n = tf.shape(x)[0]
    u = lambda a, b: tf.random.uniform([n], a, b)
    ang, zoom = u(-np.pi, np.pi), u(.6, 1.15)
    sx = zoom * u(.8, 1.25) * tf.sign(u(-1, 1)) * CACHE / SIZE
    sy = zoom * CACHE / SIZE
    c, s, m, o = tf.cos(ang), tf.sin(ang), CACHE / 2, SIZE / 2
    room = CACHE * tf.maximum(0., 1 - zoom) / 2 + 6
    cx, cy = m + u(-1, 1) * room, m + u(-1, 1) * room
    a0, a1, b0, b1 = c * sx, -s * sy, s * sx, c * sy
    z = tf.zeros([n])
    t = tf.stack([a0, a1, cx - (a0 + a1) * o, b0, b1, cy - (b0 + b1) * o, z, z], 1)
    return tf.raw_ops.ImageProjectiveTransformV3(images=x, transforms=t, output_shape=[SIZE, SIZE],
                                                 interpolation='BILINEAR', fill_mode='REFLECT', fill_value=0.)


def jpeg(img):
    img = tf.cast(tf.clip_by_value(img, 0, 255), tf.uint8)
    img = tf.cond(tf.random.uniform([]) < .5, lambda: tf.image.random_jpeg_quality(img, 35, 95), lambda: img)
    return tf.cast(tf.ensure_shape(img, [SIZE, SIZE, 3]), tf.float32)


def augment(x, y):
    """Phone photo -> something closer to a cheap camera under one LED."""
    x = geometry(tf.cast(x, tf.float32))
    n = tf.shape(x)[0]
    u = lambda a, b, k=1: tf.random.uniform([n, 1, 1, k], a, b)
    x = x * u(.8, 1.2, 3)                                    # white balance
    x = tf.image.random_hue(tf.clip_by_value(x / 255, 0, 1), .05)
    grey = tf.image.rgb_to_grayscale(x)
    x = grey + (x - grey) * u(.5, 1.4)                       # saturation
    x = tf.clip_by_value(x, 0, 1) ** u(.7, 1.5)              # exposure curve
    mean = tf.reduce_mean(x, [1, 2, 3], keepdims=True)
    x = (x - mean) * u(.6, 1.4) + mean * u(.55, 1.4)         # contrast, brightness
    g = tf.linspace(-1., 1., SIZE)
    x = x * (1 + u(-.3, .3) * g[None, None, :, None] + u(-.3, .3) * g[None, :, None, None])   # light from one side
    k = tf.constant([[1., 2, 1], [2, 4, 2], [1, 2, 1]]) / 16
    soft = tf.nn.depthwise_conv2d(x, tf.tile(k[:, :, None, None], [1, 1, 3, 1]), [1] * 4, 'SAME')
    x = x + (soft - x) * u(0, 1) * tf.cast(u(0, 1) < .5, tf.float32)
    x = (x + tf.random.normal(tf.shape(x)) * u(0, .03)) * 255
    return tf.map_fn(jpeg, x, fn_output_signature=tf.TensorSpec([SIZE, SIZE, 3])) / 127.5 - 1, y


def scaled(x): return x.astype(np.float32) / 127.5 - 1


def build():
    base = tf.keras.applications.MobileNetV2((SIZE, SIZE, 3), alpha=.35, include_top=False, weights='imagenet')
    base.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D()(base.output)
    x = tf.keras.layers.Dropout(.3)(x)
    x = tf.keras.layers.Dense(len(CLASSES), activation='softmax', kernel_regularizer=tf.keras.regularizers.l2(1e-4))(x)
    return tf.keras.Model(base.input, x)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--work', required=True)
    a.add_argument('--epochs', type=int, default=60)
    a.add_argument('--fine-from', default='block_3_expand', help='first layer that is trained in the second part')
    a.add_argument('--fine-rate', type=float, default=4e-4)
    a = a.parse_args()
    tf.keras.utils.set_random_seed(SEED)
    d = np.load(os.path.join(a.work, 'photos.npz'))
    x, y, s = d['x'], d['y'], d['split']
    tr, va = s == 0, s == 1
    counts = np.bincount(y[tr], minlength=4)
    weight = {k: float(tr.sum() / (4 * c)) for k, c in enumerate(counts)}
    train = (tf.data.Dataset.from_tensor_slices((x[tr], y[tr])).shuffle(int(tr.sum()), seed=SEED)
             .batch(BATCH).map(augment, tf.data.AUTOTUNE).prefetch(2))
    val = (scaled(shrink(x[va])), y[va])

    model = build()
    ck = os.path.join(a.work, 'best.keras')
    save = tf.keras.callbacks.ModelCheckpoint(ck, monitor='val_loss', save_best_only=True)
    stop = lambda: tf.keras.callbacks.EarlyStopping(monitor='val_loss', patience=8)
    fit = lambda first, last, calls: model.fit(train, validation_data=val, initial_epoch=first, epochs=last,
                                               class_weight=weight, callbacks=calls, verbose=2).history
    model.compile(tf.keras.optimizers.Adam(2e-3), 'sparse_categorical_crossentropy', metrics=['accuracy'])
    t0 = time.time()
    h1 = fit(0, min(HEAD_EPOCHS, a.epochs), [save, stop()])
    start = len(h1['loss'])
    model = tf.keras.models.load_model(ck)
    on = False
    for l in model.layers:                       # BatchNorm stays frozen: small batches would spoil it
        on = on or l.name == a.fine_from
        l.trainable = on and not isinstance(l, tf.keras.layers.BatchNormalization)
    model.compile(tf.keras.optimizers.Adam(tf.keras.optimizers.schedules.CosineDecay(
        a.fine_rate, (a.epochs - start) * len(train), alpha=.05)), 'sparse_categorical_crossentropy', metrics=['accuracy'])
    h2 = fit(start, a.epochs, [save, stop()])
    hist = {k: h1[k] + h2[k] for k in ('loss', 'val_loss', 'accuracy', 'val_accuracy')}
    json.dump(dict(fine_tuned_from=a.fine_from, fine_rate=a.fine_rate, epochs_run=len(hist['loss']), head_epochs=start, best_epoch=int(np.argmin(hist['val_loss'])) + 1,
                   minutes=round((time.time() - t0) / 60, 1), class_weights={c: round(weight[k], 3) for k, c in enumerate(CLASSES)},
                   history={k: [round(float(v), 4) for v in w] for k, w in hist.items()}),
              open(os.path.join(a.work, 'history.json'), 'w'))


if __name__ == '__main__':
    main()
