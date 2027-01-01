"""Spots the red "!" above your character, in any weather.

In clear weather the "!" is pure red. Rain and night tint the whole scene, so besides
that exact colour this looks for something red that was not there a moment ago and is
shaped like a "!": solid and much longer than wide. The ball that circles you is
round, and scarves and berries were there all along.

If casts keep ending without a bite, fish.py eases the check a step at a time: a paler
red and a smaller "!" then count too.
"""
import numpy as np

STRICT_RED = 650      # pure red pixels that count as a "!" (for a 1370 px tall game view)


def area(w, h):
    """The part of the game window to watch: (left, top, width, height)."""
    return int(w * .4), int(h * .08), int(w * .2), int(h * .54)


def red_mask(img, ease=0):
    a = img.astype(np.int16)
    r, other = a[..., 0], np.maximum(a[..., 1], a[..., 2])
    return (r >= 120) & (other <= (.3 + .08 * ease) * r)


def strict_count(img):
    """Pure red pixels in the narrow strip straight above the character."""
    w = img.shape[1]
    strip = img[:, int(w * .225):int(w * .775)]
    return int(((strip[..., 0] >= 250) & (strip[..., 1] < 60) & (strip[..., 2] < 60)).sum())


def _grow(mask, n):
    out = mask.copy()
    for k in range(1, n + 1):
        out[k:] |= mask[:-k]
        out[:-k] |= mask[k:]
    side = out.copy()
    for k in range(1, n + 1):
        out[:, k:] |= side[:, :-k]
        out[:, :-k] |= side[:, k:]
    return out


def _grow_max(values, n):
    out = values.copy()
    for k in range(1, n + 1):
        out[k:] = np.maximum(out[k:], values[:-k])
        out[:-k] = np.maximum(out[:-k], values[k:])
    side = out.copy()
    for k in range(1, n + 1):
        out[:, k:] = np.maximum(out[:, k:], side[:, :-k])
        out[:, :-k] = np.maximum(out[:, :-k], side[:, k:])
    return out


def _bridge_vertical(mask, gap=3):
    """True 1D vertical morphological closing: fills vertical gaps <= gap with zero orphan pixels."""
    if gap <= 0 or not mask.shape[0]:
        return mask
    padded = np.pad(mask, ((0, gap), (0, 0)))
    dilated = padded.copy()
    for k in range(1, gap + 1):
        dilated[k:] |= padded[:-k]
    eroded = dilated[:mask.shape[0]].copy()
    for k in range(1, gap + 1):
        eroded &= dilated[k:k + mask.shape[0]]
    return eroded


def _redness(img):
    a = img.astype(np.int16)
    return a[..., 0] - np.maximum(a[..., 1], a[..., 2])


def _blobs(mask):
    """Connected groups of set pixels as (ys, xs), found row by row."""
    parent, runs, last = [], [], []

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    for y in np.flatnonzero(mask.any(1)):
        edge = np.flatnonzero(np.diff(np.concatenate(([0], mask[y].view(np.int8), [0]))))
        here = []
        for x0, x1 in zip(edge[::2], edge[1::2]):
            me = len(parent)
            parent.append(me)
            for (py, p0, p1, k) in last:
                if py == y - 1 and p0 <= x1 and p1 >= x0:
                    parent[root(k)] = root(me)
            here.append((y, x0, x1, me))
        runs += here
        last = here
    groups = {}
    for y, x0, x1, k in runs:
        groups.setdefault(root(k), []).append((y, x0, x1))
    for g in groups.values():
        yield (np.concatenate([np.full(x1 - x0, y) for y, x0, x1 in g]),
               np.concatenate([np.arange(x0, x1) for y, x0, x1 in g]))


def mark_shape(mask, view_height, ease=0):
    """True if the mask (half resolution) holds a solid, long shape like a "!".

    The "!" leans with the character, so its angle does not matter.
    """
    smallest = STRICT_RED / 4 * (view_height / 1370) ** 2 * (1 - .25 * ease)
    if mask.sum() < smallest:
        return False
    for ys, xs in _blobs(mask):
        if len(ys) < smallest or not .225 <= xs.mean() / mask.shape[1] <= .775:
            continue
        spread = np.cov(np.stack((ys, xs)).astype(float))
        small, large = np.linalg.eigvalsh(spread)
        solid = len(ys) / (4 * np.pi * np.sqrt(max(small, .1) * large))
        if large >= 2.6 * small and solid >= .75:       # at least 1.6 times as long as wide
            return True
    return False


class BiteWatch:
    """Feed it the watched area again and again; True once the "!" is there."""

    def __init__(self, ease=0):
        self.ease = ease               # 0 to 2, how much weaker the "!" may be
        self.usual = self.base_red = self.thin = None
        self.frames = self.hits = 0

    def see(self, img, view_height):
        if strict_count(img) >= STRICT_RED * (view_height / 1370) ** 2:
            return True
        half = img[::2, ::2]
        mask, redness = red_mask(half, self.ease), _redness(half)
        thin = img[::16, ::16].astype(np.int16)
        if self.thin is not None and (abs(thin - self.thin).max(2) > 25).mean() > .5:
            self.usual, self.base_red, self.frames = None, None, 0   # the camera moved: start afresh
        self.thin = thin
        if self.usual is None:
            self.usual = np.zeros_like(mask)
            self.base_red = np.zeros(half.shape[:2], np.int16)
        if self.frames < 5:
            self.usual |= _grow(mask, 3)            # what is red around here anyway
            self.base_red = np.maximum(self.base_red, _grow_max(redness, 3))
            self.frames += 1
            return False
        # Bright red "!" overlapping dark crimson hair jumps strongly in redness even where usual is True
        jumped = mask & (redness >= self.base_red + (42 - 6 * self.ease))
        gap = max(2, round(3 * view_height / 1080))
        new = _bridge_vertical((mask & ~self.usual) | jumped, gap)
        self.hits = self.hits + 1 if mark_shape(new, view_height, self.ease) else 0
        return self.hits >= 2