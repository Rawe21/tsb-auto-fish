"""Finds the "OPEN PRESENT" button that shows above the health bar after a lucky catch.

It is the wide one of two see-through dark buttons side by side; the narrow one on its
right is "GIFT", which would give the present away. The shapes are compared, not the
words, so the size of the game and its font don't matter.
"""
import numpy as np

STEP = 3                       # how far apart the rows on both sides of an edge are
# where to click, as parts of the button's width and height from its middle: a few pixels
# apart at first, then further out. Never outside the button, and never in its right half,
# because "GIFT" is on that side.
SPOTS = ((-.1, 0), (-.13, 0), (-.07, 0), (-.1, .12), (-.1, -.12), (-.2, 0), (-.25, .15),
         (-.3, -.1), (0, 0))


def area(w, h):
    """(left, top, width, height) of the part of the game view where the buttons can be."""
    left, top = int(w * .1), int(h * .5)
    return left, top, w - 2 * left, h - top


def _runs(row):
    """(start, end) of the long stretches in a row of yes/no values, small holes ignored."""
    at = np.flatnonzero(row)
    if len(at) < 30:
        return []
    cut = np.flatnonzero(np.diff(at) > 3)
    starts, ends = at[np.r_[0, cut + 1]], at[np.r_[cut, len(at) - 1]] + 1
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s >= 12]


def _has_text(part):
    """White letters in the middle of a dark button, and none at its left and right ends."""
    h, w = part.shape[:2]
    white = part.min(2) >= 185
    end = max(1, w // 14)
    return (.03 <= white[h // 4:h - h // 4, w // 8:w - w // 8].mean() <= .6
            and white[2:-2, 1:end].mean() < .1 and white[2:-2, w - end:-1].mean() < .1
            and np.median(part.max(2)) <= 130)


def find(img):
    """(left, top, right, bottom) of the button in a picture of area(), or None."""
    a = img[:, ::2]                                   # every second column is plenty
    light = a.max(2).astype(np.int16)
    above, below = light[:-2 * STEP], light[2 * STEP:]
    top = (above * 10 >= below * 16) & (above - below >= 10)
    bottom = (below * 10 >= above * 16) & (below - above >= 10)
    middle = a.shape[1] / 2
    for y in np.flatnonzero(top.sum(1) >= 40):
        runs = _runs(top[y])
        for (a0, a1), (b0, b1) in zip(runs, runs[1:]):
            wide, narrow, gap = a1 - a0, b1 - b0, b0 - a1
            if not (wide >= 30 and 1.45 <= wide / narrow <= 2.5 and gap <= narrow * .25
                    and abs((a0 + b1) / 2 - middle) <= middle * .15):
                continue
            tall = np.arange(int(wide * 2 / 7.5), int(wide * 2 / 3.2) + 1)
            tall = tall[y + tall < len(bottom)]
            if not len(tall):
                continue
            both = np.minimum(bottom[y + tall, a0:a1].mean(1), bottom[y + tall, b0:b1].mean(1))
            if both.max() < .8:
                continue
            y0 = int(y) + STEP
            y1 = y0 + int(round(tall[both >= both.max() - .03].mean()))
            if _has_text(a[y0:y1, a0:a1]) and _has_text(a[y0:y1, b0:b1]):
                return a0 * 2, y0, a1 * 2, y1
    return None


def spots(button):
    """Places to click on the button, best first."""
    x0, y0, x1, y1 = button
    return [(round((x0 + x1) / 2 + dx * (x1 - x0)), round((y0 + y1) / 2 + dy * (y1 - y0)))
            for dx, dy in SPOTS]