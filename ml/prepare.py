#!/usr/bin/env python3
"""Step 1: label the photos, drop near-duplicates, split 70/15/15, make "empty" pictures.

Usage: python prepare.py --data DATA --work WORK
DATA holds one folder per source (any that is missing is skipped and reported):
  trashnet/  drinking_waste/  realwaste/     <- unzipped, class folders at any depth
  drinking_waste: take only rawimgs/ (YOLO_imgs repeats it) and put the YOLO_imgs/*.txt files in boxes/
Writes WORK/photos.npz and WORK/data_report.json. Nothing here goes in git.
"""
import argparse, collections, json, os, pathlib, re
import numpy as np
from PIL import Image, ImageOps

CLASSES = ['plastic', 'metal', 'other', 'empty']
P, M, O, E = range(4)
CACHE = 128                       # side of the stored picture; training crops it to 96
SEED = 2026
# folder name (lower case, letters only) -> class
LABELS = {
    'trashnet': dict(plastic=P, metal=M, glass=O, paper=O, cardboard=O, trash=O),
    'drinking_waste': dict(pet=P, hdpem=P, hdpe=P, alucan=M, glass=O),
    'realwaste': dict(plastic=P, metal=M, cardboard=O, foodorganics=O, glass=O, miscellaneoustrash=O,
                      paper=O, textiletrash=O, vegetation=O),
}
SAME_BITS = 8                     # pHash distance that makes a pair a candidate duplicate
SAME_CORR = 0.95                  # and the 32x32 grey pictures must agree this well
SAME_COLOUR = 45                  # and 99% of the small RGB picture must differ by less than this
SERIES = 40                       # Drinking Waste shows each item in about 20 photos in a row: numbers
                                  # 0-39, 40-79... stay together, or the test would show items already learned
GROUP_BITS, GROUP_CORR = 14, 0.85 # looser: not removed, but kept in the same split


def find(data):
    rows, missing = [], []
    for src, table in LABELS.items():
        n = 0
        for f in sorted(pathlib.Path(data, src).rglob('*')):
            if f.suffix.lower() not in ('.jpg', '.jpeg', '.png') or '__MACOSX' in f.parts or f.name.startswith('.'):
                continue
            for part in reversed(f.relative_to(pathlib.Path(data, src)).parts[:-1]):
                key = re.sub('[^a-z]', '', part.lower())
                if key in table:
                    rows.append((src, key, table[key], str(f)))
                    n += 1
                    break
        if not n:
            missing.append(src)
    return rows, missing


def dct_matrix(n):
    k = np.arange(n)
    return np.cos(np.pi * (2 * k[None] + 1) * k[:, None] / (2 * n)).astype(np.float32)


DCT = dct_matrix(32)


def phash(grey):                  # (n, 32, 32) -> uint64
    c = (DCT @ grey @ DCT.T)[:, :8, :8].reshape(-1, 64)
    bits = c > np.median(c[:, 1:], axis=1, keepdims=True)
    return (bits.astype(np.uint64) << np.arange(64, dtype=np.uint64)).sum(1, dtype=np.uint64)


def turns(g):                     # the 8 flips and quarter turns
    for k in range(4):
        r = np.rot90(g, k, axes=(1, 2))
        yield r
        yield r[:, :, ::-1]


def norm(g):
    v = g.reshape(len(g), -1)
    v = v - v.mean(1, keepdims=True)
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-6)


def pairs(rgb):
    """All pairs (i, j, same) that look alike in any of the 8 orientations."""
    grey = rgb.mean(3)
    h, base, out = phash(grey), norm(grey), []
    for t, tc in zip(turns(grey), turns(rgb)):
        ht, bt = phash(t), norm(t)
        for a in range(0, len(h), 500):
            d = np.bitwise_count(h[a:a + 500, None] ^ ht[None])
            i, j = np.nonzero(d <= GROUP_BITS)
            i += a
            keep = i < j
            i, j = i[keep], j[keep]
            corr = np.einsum('ij,ij->i', base[i], bt[j])
            ok = corr >= GROUP_CORR
            for i, j, c in zip(i[ok], j[ok], corr[ok]):
                same = d[i - a, j] <= SAME_BITS and c >= SAME_CORR
                same = same and np.percentile(np.abs(rgb[i] - tc[j]), 99) <= SAME_COLOUR
                out.append((i, j, bool(same)))
    return out


def crop_to_item(im, f, data, rng):
    """Drinking Waste items are small in the frame; in the cradle they are not. Uses the dataset's own boxes."""
    b = pathlib.Path(data, 'drinking_waste', 'boxes', pathlib.Path(f).stem + '.txt')
    rows = [list(map(float, l.split()[1:5])) for l in b.read_text().splitlines() if l.strip()] if b.exists() else []
    if not rows:
        return im
    x, y, w, h = np.array(rows).T
    W, H = im.size
    x0, x1, y0, y1 = (x - w / 2).min() * W, (x + w / 2).max() * W, (y - h / 2).min() * H, (y + h / 2).max() * H
    side = min(max(x1 - x0, y1 - y0) / rng.uniform(.5, .9), W, H)
    place = lambda a, b, size: float(np.clip(rng.uniform(*sorted((b - side, a))), 0, size - side))
    left, top = place(x0, x1, W), place(y0, y1, H)
    return im.crop((int(left), int(top), int(left + side), int(top + side)))


class Sets:
    def __init__(self, n): self.p = list(range(n))
    def root(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a
    def join(self, a, b): self.p[max(self.root(a), self.root(b))] = min(self.root(a), self.root(b))


def split(groups, strata, rng):
    """70/15/15 inside every (source, class), moving whole groups of look-alike photos together."""
    out = np.zeros(len(groups), np.int8)
    where = collections.defaultdict(list)
    for i, g in enumerate(groups):
        where[g].append(i)
    by = collections.defaultdict(list)
    for g, ids in where.items():
        by[collections.Counter(strata[i] for i in ids).most_common(1)[0][0]].append(ids)
    for s in sorted(by):
        lists = [by[s][k] for k in rng.permutation(len(by[s]))]
        lists.sort(key=len, reverse=True)       # big groups first; the split furthest below its share takes the next
        total, have = sum(map(len, lists)), np.zeros(3)
        for ids in lists:
            k = int(np.argmin((have + len(ids) * .5) / (np.array([.70, .15, .15]) * total)))
            have[k] += len(ids)
            out[ids] = k
    return out


def make_empty(x, src, sp, want, rng):
    """Bare backgrounds: the calmest corner of real photos, plus plain synthetic panels.
    A corner keeps the split of the photo it came from."""
    side, cand = CACHE // 3, []
    for i in rng.permutation(len(x)):
        best = None
        for r, c in ((0, 0), (0, CACHE - side), (CACHE - side, 0), (CACHE - side, CACHE - side)):
            t = x[i, r:r + side, c:c + side].astype(np.float32)
            s = float(t.mean(2).std())
            if best is None or s < best[0]:
                best = (s, t)
        if best[0] < 9:
            cand.append((i, best[1]))
    imgs, sps, srcs = [], [], []
    for i, t in cand[:want // 2]:
        imgs.append(np.asarray(Image.fromarray(t.astype(np.uint8)).resize((CACHE, CACHE), Image.BICUBIC)))
        sps.append(sp[i]); srcs.append('background_crop')
    yy, xx = np.mgrid[-1:1:CACHE * 1j, -1:1:CACHE * 1j]
    for n in range(want - len(imgs)):
        base = rng.uniform(25, 235) + rng.normal(0, 10, 3)
        light = 1 + rng.uniform(-.35, .35) * xx + rng.uniform(-.35, .35) * yy
        cx, cy, w = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(.3, 1.5)
        light = light + rng.uniform(0, .6) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / w ** 2)
        if rng.random() < .6:                    # the V of the cradle: two planes and a fold
            a, off = rng.uniform(0, np.pi), rng.uniform(-.3, .3)
            light = light * np.where(np.cos(a) * xx + np.sin(a) * yy > off, 1, rng.uniform(.6, .95))
        if rng.random() < .4:                    # wood grain
            a, f = rng.uniform(0, np.pi), rng.uniform(15, 60)
            u = np.cos(a) * xx + np.sin(a) * yy
            light = light * (1 + rng.uniform(.01, .06) * np.sin(f * u + 2 * np.sin(3 * (yy - xx))))
        img = base[None, None] * light[..., None] + rng.normal(0, rng.uniform(1, 6), (CACHE, CACHE, 3))
        imgs.append(np.clip(img, 0, 255).astype(np.uint8))
        sps.append(int(rng.choice(3, p=[.7, .15, .15]))); srcs.append('synthetic')
    return np.array(imgs), np.array(sps, np.int8), srcs


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--data', required=True); a.add_argument('--work', required=True)
    a = a.parse_args()
    os.makedirs(a.work, exist_ok=True)
    rng = np.random.default_rng(SEED)
    rows, missing = find(a.data)
    keep, x, small, broken = [], [], [], 0
    for row in rows:
        try:
            im = Image.open(row[3])
            im.draft('RGB', (CACHE * 2, CACHE * 2))      # fast JPEG decode, still larger than CACHE
            im = ImageOps.exif_transpose(im).convert('RGB')
        except Exception as e:
            print('unreadable', row[3], e); broken += 1
            continue
        small.append(np.asarray(im.resize((32, 32), Image.BOX), np.float32))   # duplicates: on the full photo
        if row[0] == 'drinking_waste':
            im = crop_to_item(im, row[3], a.data, rng)
        # The whole frame is squeezed into a square, exactly as the camera firmware does.
        x.append(np.asarray(im.resize((CACHE, CACHE), Image.BOX)))
        keep.append(row)
    x, small = np.array(x), np.array(small)
    src = np.array([r[0] for r in keep]); y = np.array([r[2] for r in keep])
    n = len(keep)

    same, group = Sets(n), Sets(n)
    across, first = 0, {}
    for i, k in enumerate(keep):
        if k[0] == 'drinking_waste':
            number = int(re.sub(r'\D', '', pathlib.Path(k[3]).stem) or 0)
            group.join(i, first.setdefault((k[1], number // SERIES), i))
    for i, j, alike in pairs(small):
        group.join(i, j)
        if alike:
            same.join(i, j)
            across += src[i] != src[j]
    members = collections.defaultdict(list)
    for i in range(n):
        members[same.root(i)].append(i)
    use, conflict = [], 0
    for ids in members.values():
        if len(set(y[ids])) > 1:                 # same picture, different labels: trust neither
            conflict += len(ids)
        else:
            use.append(ids[0])
    use = np.array(sorted(use))
    sub = [f'{keep[i][0]}/{keep[i][1]}' for i in use]
    roots = [group.root(i) for i in use]
    sp = split(roots, sub, rng)
    want = int(np.median(np.bincount(y[use], minlength=3)[:3]))
    ex, esp, esrc = make_empty(x[use], src[use], sp, min(want, 1200), rng)

    X = np.concatenate([x[use], ex]); Y = np.concatenate([y[use], np.full(len(ex), E)])
    S = np.concatenate([sp, esp]); names = np.array(sub + esrc)
    np.savez(os.path.join(a.work, 'photos.npz'), x=X, y=Y.astype(np.int64), split=S, source=names)
    count = lambda v: dict(sorted(collections.Counter(map(str, v)).items()))
    rep = dict(sources_missing=missing, read=n, unreadable=broken, read_per_source=count(src),
               removed_near_duplicates=n - len(use) - conflict, removed_label_conflicts=conflict,
               duplicate_pairs_across_sources=int(across),
               groups=len(set(roots)), largest_group=max(collections.Counter(roots).values()),
               kept_per_folder=count(sub), empty=count(esrc),
               split={k: {c: int(((S == i) & (Y == j)).sum()) for j, c in enumerate(CLASSES)}
                      for i, k in enumerate(('train', 'val', 'test'))})
    json.dump(rep, open(os.path.join(a.work, 'data_report.json'), 'w'), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()
