"""Finds the lake's own "Fish" / "Cast" prompt, and tells it from other E prompts.

Snowballs and other things near the lake show the same panel with other words, so
the words are compared with how "Lake", "Cast" and "Fish" look. In a font or language
it doesn't know, the player can point the prompt out once and it remembers the first line.

Next to another player the prompt says "Gift" instead: E would give your present away. That
word looks a little like "Fish", so it has its own picture and always rules the lake out.
"""
import base64
import json
import os
import time

import numpy as np

def area(w, h):
    """The part of the game window where the prompt can be: (left, top, width, height)."""
    side = .25 if w >= 1500 else .12     # it doesn't shrink with the window
    return int(w * side), int(h * .2), int(w * (1 - 2 * side)), int(h * .72)


ROWS, COLS = 7, 22                       # size of a word at half resolution
# where the words are, from the key's top left corner
AT = {"Lake": (0, 24), "Cast": (10, 24), "Fish": (10, 24), "Gift": (10, 24)}
ACTION, LABEL = .68, .55                 # how alike the words must be (1 = the same)
GIFT = .6                                # rather take a prompt for "Gift" once too often
HIGHER = 5                               # "Gift" may be the only line: then it is this much higher

# average picture of each word, 0-255
_WORDS = {
    "Lake": "JSgkJCQpJEYkJSUnJiYlJSUlJSUmJikwMz1AQySKJ0VFQS4mJSUlJSUlJiYpMD4/ZXE0jWlGjUtqJyUlJSUlJiYlKzRTTGdpO4V8OoNFTCUkJCQkJCYlJUZzdFNpWCOGOldrUUMlJCQjJCUmJSYkJSQjJCIjIyUlJSclJSQkJCUmJyUmJSckIyMjIyQkJCQmJiUlJSUlJigmJg==",
    "Cast": "ObqTk6oiJTYrIic3JiibQikjJiYmJ4SBIyI2IpKrti2gqIxL3qxKIyQlJyenTSIiISJlZLBj3FtEIq03IyIjJCUng4IjIjYzwXiyaVGXvCKsNyMjJCQmJzTElpOlMtZ8vnWlgMUjjptFJSUmKCgkMF1aNCRNY0E6S2hDIy9lPCYmJigpJCMiIiMkJSUlJSUlJCMjIyQmJSYoJw==",
    "Fish": "Li7jfX1KbEA6TjYywztJMjEyMjIrKjIx2z09MZddyKaJMtKpumwyMjIrKyo3Nue0tEOvYM92RzLUNWCbMjIsKysrNTfdQEA2sF1fkbwyxDJLpDIuKysrLys33Dc2N7Btr6C/NMQ0TqQxLCsrKjIrN1I3NjdUN1VfOzdLNzxBMTExLjIyLDY3NzY3NzY3Njc3Nzc3NzY2NTQ1Mw==",
    # not from the game: drawn in the same font. See "Gift" below
    "Gift": "I0DTd3i9JF0lrGYwyicjIyMjIyMjIyOcZiMjJCPEa+W3keqyPCMjIyMjIyMjtkUotLQqxyO6MiPJIyMjIyMjIyMjI5J4IzbOLccjujIjySMjIyMjIyMjIyMzy5+W1SnHI7oyI7OSQCMjIyMjIyMjIyZSVSkjQyNBJiMtWy4jIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIw==",
}
# The same words in DejaVu Sans Mono, which some players have as Roblox's font. Its
# thin letters are compared at full resolution: 14 x 44 pixels, from the key's top left corner.
MONO_AT = {"Lake": (0, 48), "Cast": (16, 48), "Fish": (16, 48), "Gift": (16, 48)}
MONO_ALIKE = .78
_MONO = {
    "Lake": "AAAAJv8aAAAAAAAAAAAAAAAAAKp5AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAm/hoAAAAAAAI0YVsaAAAAqnkAABUgAAABPWVAAQAAAAAAAAAAAAAAAAAAACb/GgAAAAAAbdWhrO4/AACqeQA540cAA6zZntqfAAAAAAAAAAAAAAAAAAAAJv8aAAAAAAANAAAAe7AAAKp5QOQ8AABf1goAD+k0AAAAAAAAAAAAAAAAAAAm/xoAAAAAAANXkJq/yAAAqrn0XQAAAKayWVlZ0WYAAAAAAAAAAAAAAAAAACb+GgAAAAAAl8ZYSYzNAACq4pPWDAAAs76KioqKOgAAAAAAAAAAAAAAAAAAJv4aAAAAAADuNwAAfM0AAKp6ArueAACRlQAAAAAAAAAAAAAAAAAAAAAAAAAm/z8pKSkYANaEDT3kzQAAqnkAG+paAC3wVgwgdR8AAAAAAAAAAAAAAAAAACHa2tra2oMAO9X3v2+wAACSaAAATswVAEXK9+WfEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==",
    "Cast": "AAAAAAAAHFVgNwMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABZP5/Pv+zggAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAoszUAAAAAAAAAAACV/oYTAze2DwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADn/SwAAAAAAAAAAKvqmAAAAAAICAAAADDZJLgQAAAAAAAASPkYqBQAAAAAAOf5LAAAAAAAAAACA/0EAAAAAAAAAAI30/v/+2jkAAAAAePX///7iAAAAu/D0/vXw8MwAAAAAALL5EgAAAAAAAAAAj2YpGDzQ5goAADH9niUZOokAAAA0Qm3/ekJCOAAAAAAAzfEFAAAAAAAAAAAAAAAAAE3+PgAAWP8yAAAAAAAAAAAAOf5LAAAAAAAAAADQ8QUAAAAAAAAAAAAlZH5+nP9RAAA0/bZCDgAAAAAAAAA5/0sAAAAAAAAAAL71CwAAAAAAAAABi/zauLXG/1kAAABx6f760VcAAAAAADn/SwAAAAAAAAAAlP4sAAAAAAAAADv+fAIAAD3/WgAAAAAHMW/d/DMAAAAAOf5LAAAAAAAAAABJ/n4AAAAAAAAAbv4eAAAAbv5aAAAAAAAAACn+bQAAAAA5/0wAAAAAAAAAAATK8TcAAANoDABZ/1oAAB/i/1oAACohAAAAT/9YAAAAACT+ewAAAAAAAAAAACTc+76t4PYNAA3Z+biz8af/WgAAZv3PrLz5zwkAAAAAAL/6uKmPAAAAAAAAAA1rp7KJKwAAABWDs6BJIIoxAAAKVZOzp2wLAAAAAAAACVqFinUAAA==",
    "Fish": "AAAAAAwMDAwMDAwEAAAAAASPSQAAAAAAAAAAAAAAAAAAACCQLwAAAAAAAAAAAAAR+f7+/v7//lkAAAAACP2AAAAAAAAAAAAAAAAAAAAAOf5TAAAAAAAAAAAAABH5xFRUVFRUHQAAAAACUyoAAAAAAAAAAAAAAAAAAAA5/lMAAAAAAAAAAAAAEfmnAAAAAAAAAAAAAAAAAAAAAAAAAAASPkYqBQAAADn+UwY4QA0AAAAAAAAR+acAAAAAAAAAAGrw8PB5AAAAAAAAePX+//7iAAAAOf901v//5isAAAAAABH5pwAAAAAAAAAAHUJJ/YAAAAAAADH9niUZOokAAAA5/+xgGlD2qwAAAAAAEfn039/f37kAAAAAAAj9gAAAAAAAWP4yAAAAAAAAADn+lQAAAKzlAQAAAAAR+dOAgICAawAAAAAACP2AAAAAAAA0/bZCDgAAAAAAOf5bAAAAkPIDAAAAABH5pwAAAAAAAAAAAAAI/YAAAAAAAABx6f760VcAAAA5/lMAAACQ8gMAAAAAEfmnAAAAAAAAAAAAAAj9gAAAAAAAAAAHMW/d/DMAADn/UwAAAJDyAwAAAAAR+acAAAAAAAAAAAAACP2AAAAAAAAAAAAAACn+bQAAOf9TAAAAkPIDAAAAABH5pwAAAAAAAAAAAAAI/YAAAAAAACohAAAAT/9YAAA5/1MAAACQ8gMAAAAAEfmnAAAAAAAAABCpqaz+1KmpXwAAZv3PrLz5zwkAADn+UwAAAJDyAwAAAAAJh1oAAAAAAAAADYqKioqKiopOAAAKVZOzp2wLAAAAH4otAAAAToMBAA==",
    "Gift": "IyMjIyMkTXNvRSMjIyMjIyedYSMjIyMjIyMjJWuYnn4jIyMjIyMjIyMjIyMjIyMjPcn7+fn6rSIiIiIiKvqQIyMjIyMjIyOd+9zTpSMjIyNFu1AjIyMjIyMjIy3Z7WkoKmO1IyMjIyMlakcjIyMjIyMjJO+uIyIjIyMjI1T7YyMjIyMjIyMjiPtuIiMjIyYjIyMjIyMjIyMjIyMjIyMu+ZEjIyIjIyMjVPtjIyMjIyMjIyPT6SgjIyMiIyMjI33v7++KIyMjIyOY7/D79e/vuyMjwu/y+/Pv79AjIyMjK/XDIyIjIyIjIyMjPFth+pAjIyMjI0NbZvqtW1tNIyNPW4D7i1tbUyMjIyM9+q4jIyMlJSUjIyMjIyr6kCMjIyMjIiMx+pEjIyMjIyMjVPtjIyMjIyMjI0D7qyMjWfv7+1sjIyMiKvqQIyMjIyMjIjH6kSMiIyMjIyNU+2MjIyMjIyMjMvi5IiM3cq/7WyMjIyMq+pAjIyMjIyMjMfqRIiMjIyMjIlT7YyMjIiMjIyMj5dkjIiMjg/tbIyMjIir6kCMjIyMjIiMx+pEjIiMjIyIjVPtjIyMjIyMjIyOm+EUjIyKD+1sjIyIjKvqQIyMjIyMjIzH6kSIjIiMjIyNU+2QjIyMjIyMjI0T0wy0jI4j7WyMjIyIq+pAjIyMjIyMjMfqRIyMiIyMjI0H7jCMjIyMjIyMjI3D06LfB9upCIzGzs7X717OzdCMjIyMx+pEiIiMjIyIjI8X3wLOdIyMjIyMiI0KTubSGNSMjLpiYmJiYmJhlIyMjIyqXXiMjIiMjIyMjK3CUmIYjIw==",
}


def _pictures(words, rows, cols):
    return {k: np.frombuffer(base64.b64decode(v), np.uint8).reshape(rows, cols).astype(np.float32)
            for k, v in words.items()}


WORDS, MONO = _pictures(_WORDS, ROWS, COLS), _pictures(_MONO, 14, 44)


def _keys(a):
    """Top left corners (x, y) of white key squares on a dark panel, in a half-size picture."""
    red, green, blue = a[..., 0], a[..., 1], a[..., 2]       # much faster than a.min(2)
    white = np.minimum(np.minimum(red, green), blue) >= 225
    # upright strokes of the key's square: 11 rows, nearly all white
    total = np.cumsum(np.pad(white.astype(np.int32), ((1, 0), (0, 0))), 0)
    stroke = total[11:] - total[:-11] >= 9
    # bright snow is full of such strokes, so also ask for the grey key and the dark panel
    light = np.maximum(np.maximum(red, green), blue)
    grey_key, panel = (light >= 65) & (light <= 185), light <= 120
    fits = np.zeros_like(stroke)
    fits[:, 9:-3] = grey_key[5:-5, 12:] & panel[5:-5, :-12]
    stroke = stroke & fits, stroke
    seen = []
    for gap in (12, 13, 14):
        for y, x in np.argwhere(stroke[0][:, :-gap] & stroke[1][:, gap:])[:3000]:
            if x < 11 or x + gap + 26 >= a.shape[1]:
                continue
            if any(abs(x - u) < 4 and abs(y - v) < 6 for u, v in seen):
                continue
            key = a[y + 1:y + 10, x + 2:x + 5].reshape(-1, 3)
            left = a[y:y + 11, x - 10:x - 7].reshape(-1, 3)
            right = a[y:y + 11, x + gap + 7:x + gap + 26].reshape(-1, 3)
            grey = np.median(key, 0)
            if (75 <= grey.mean() <= 170 and np.ptp(grey) <= 24
                    and np.median(left.max(1)) <= 110 and np.median(right.max(1)) <= 110
                    and np.median(left.max(1)) < grey.mean() - 20):
                seen.append((x, y))
                yield int(x), int(y)


def _alike(a, x, y, word):
    """How much the panel's text looks like the word, -1..1."""
    dy, dx = AT[word]
    want = WORDS[word] - WORDS[word].mean()
    best = -1.0
    for v in range(y + dy - 2 - (HIGHER if word == "Gift" else 0), y + dy + 5):
        for u in range(x + dx - 3, x + dx + 4):
            if v < 0 or u < 0:
                continue
            part = a[v:v + ROWS, u:u + COLS].min(2).astype(np.float32)
            if part.shape != want.shape:
                continue
            part = part - part.mean()
            size = np.sqrt((part ** 2).sum() * (want ** 2).sum())
            if size > 0:
                best = max(best, float((part * want).sum() / size))
    return best


# The prompt's size follows the desktop's scale, not the size of the game window. 1 is the
# size the words above were taken at; the common ones come first.
SIZES = (1, 1.25, 1.5, 2, 1.8, 1.7, 1.3, 1.2, 1.4, 1.6, 1.1, 1.05, 1.15, 1.35, 1.45, 1.55, 1.65, 1.75,
         1.9, 1.95, 2.1, 2.2, 2.3, 2.4, 2.5, 2.65, 2.8, 2.95, 3.1, .95, .9, .85, .8, .73, .67, .6, .5)
AT_ONCE = 3                              # how many sizes one look tries, to keep looks short


class _Size:
    now, known, turn = 1, False, 0       # the size to look for, was it seen, whose turn is next
    gift = False                         # did the last look see a "Gift" prompt


def forget():
    """Look for every size again (after Start: the desktop may have changed)."""
    _Size.known, _Size.turn = False, 0


def size():
    """The prompt's size once it has been seen, or None."""
    return _Size.now if _Size.known else None


def gift():
    """Did the last look see the prompt to give a present to another player?"""
    return _Size.gift


def _alike_mono(img, top, left, scale, word):
    """The same for the other font, with the key's corner in full-resolution pixels."""
    dy, dx = MONO_AT[word]
    up = 4 + (2 * HIGHER if word == "Gift" else 0)
    rows = (top + np.arange(dy - up, dy + 19) * scale).astype(int)
    cols = (left + np.arange(dx - 5, dx + 50) * scale).astype(int)
    if rows[0] < 0 or rows[-1] >= img.shape[0] or cols[-1] >= img.shape[1]:
        return 0.0
    part = img[rows[:, None], cols].min(2).astype(np.float32)
    tries = np.lib.stride_tricks.sliding_window_view(part, (14, 44)).reshape(-1, 14 * 44)
    tries = tries - tries.mean(1, keepdims=True)
    want = (MONO[word] - MONO[word].mean()).ravel()
    size = np.sqrt((tries ** 2).sum(1) * (want ** 2).sum())
    return float((tries @ want / np.maximum(size, 1)).max())


# -- a prompt the player pointed out ------------------------------------------
# The first line of the panel ("Lake"), whatever font or language it is in: 20 rows high,
# starting 5 rows above the key's corner, and as wide as its text.
TAUGHT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lake_prompt.json")
TAUGHT_ALIKE = .8
LINE_TOP, LINE_LEFT, LINE_ROWS, LINE_COLS, SLACK = -5, 42, 20, 150, 4


class _Taught:
    picture = None


class _Unknown:
    picture, scale, seen, when = None, 1, 0, 0.0     # a prompt with words it can't read


def _line(img, top, left, scale):
    """The panel's first line at the usual size, with SLACK extra pixels all round, or None."""
    rows = (top + np.arange(LINE_TOP - SLACK, LINE_TOP + LINE_ROWS + SLACK) * scale).astype(int)
    cols = (left + np.arange(LINE_LEFT - SLACK, LINE_LEFT + LINE_COLS + SLACK) * scale).astype(int)
    if rows[0] < 0 or rows[-1] >= img.shape[0] or cols[0] < 0:
        return None
    return img[rows[:, None], cols[cols < img.shape[1]]].min(2).astype(np.float32)


def _cut(line):
    """Just the text of a line, with a little of the empty panel after it, or None."""
    text = line[SLACK:-SLACK, SLACK:-SLACK]
    if text.shape[1] < 30:
        return None
    lit = np.flatnonzero(text.max(0) >= np.median(text[:, :40]) + 60)
    if not len(lit) or lit[0] > 16:
        return None
    gap = np.flatnonzero(np.diff(lit) > 10)
    end = lit[gap[0]] if len(gap) else lit[-1]
    if not 8 <= end - lit[0] <= 120 or end + 6 > text.shape[1]:
        return None
    return text[:, :end + 6]


def _soft(a):
    """Blurred a little: where a letter falls between two pixels then matters less."""
    a = np.pad(a, 1, mode="edge")
    a = a[:-2] + 2 * a[1:-1] + a[2:]
    return (a[:, :-2] + 2 * a[:, 1:-1] + a[:, 2:]) / 16


def _best(area, part):
    """How alike the part and the best fitting place in the area are, -1..1, and that place."""
    tries = np.lib.stride_tricks.sliding_window_view(area, part.shape)
    down, across = tries.shape[:2]
    tries = tries.reshape(down * across, -1)
    tries = tries - tries.mean(1, keepdims=True)
    want = (part - part.mean()).ravel()
    like = tries @ want / np.maximum(np.sqrt((tries ** 2).sum(1) * (want ** 2).sum()), 1)
    return float(like.max()), divmod(int(like.argmax()), across)


def _same(line, picture):
    """How much a line looks like a picture made by _cut, -1..1: that of its worst letter."""
    rows, cols = picture.shape
    if line is None or line.shape[0] < rows + 2 * SLACK or line.shape[1] < cols + 2 * SLACK:
        return 0.0
    line, picture = _soft(line[:, :cols + 2 * SLACK]), _soft(picture)
    like, (y, x) = _best(line, picture)
    if like < .6:
        return like
    lit = np.flatnonzero(picture.max(0) >= np.median(picture) + 40)
    first = max(0, int(lit[0]) - 1) if len(lit) else 0
    parts = max(1, round((cols - first) / 10))
    edges = np.linspace(first, cols, parts + 1).astype(int)
    y0, y1 = max(0, y - 1), min(line.shape[0], y + rows + 1)
    for a, b in zip(edges, edges[1:]):
        near = line[y0:y1, max(0, x + a - 1):x + b + 1]
        like = min(like, _best(near, picture[:, a:b])[0])
    return like


def _remember(line, scale):
    """Keep a prompt it can't read, in case the player says it is the lake's."""
    picture = _cut(line) if line is not None else None
    if picture is None:
        return
    now = time.monotonic()
    if _Unknown.picture is not None and now - _Unknown.when < 6 and _same(line, _Unknown.picture) >= .7:
        _Unknown.seen, _Unknown.when = _Unknown.seen + 1, now
    elif _Unknown.picture is None or now - _Unknown.when > 2:
        _Unknown.picture, _Unknown.scale, _Unknown.seen, _Unknown.when = picture, scale, 1, now


def unknown():
    """The first line of a prompt that stays on screen but can't be read, as a grey picture."""
    if _Unknown.seen >= 3 and time.monotonic() - _Unknown.when < 20:
        return _Unknown.picture
    return None


def teach(picture):
    """The player says this picture from unknown() is the lake's prompt."""
    _Taught.picture, _Size.now, _Unknown.seen = picture, _Unknown.scale, 0
    with open(TAUGHT, "w") as f:
        json.dump({"scale": round(float(_Size.now), 3), "rows": picture.shape[0], "text":
                   base64.b64encode(np.clip(picture, 0, 255).astype(np.uint8).tobytes()).decode()}, f)


def taught():
    return _Taught.picture is not None


def unteach():
    _Taught.picture, _Unknown.seen, _Size.known = None, 0, False
    if os.path.exists(TAUGHT):
        os.remove(TAUGHT)


def _load():
    try:
        with open(TAUGHT) as f:
            saved = json.load(f)
        picture = np.frombuffer(base64.b64decode(saved["text"]), np.uint8)
        _Taught.picture = picture.reshape(saved["rows"], -1).astype(np.float32)
        _Size.now = float(saved["scale"])
    except (OSError, ValueError, KeyError, TypeError):
        _Taught.picture = None           # nothing taught, or the file is damaged


def _look(img, scale):
    """(how sure it is that this is the lake's prompt or 0, is there any prompt) at one size."""
    best, other = 0, False
    step = 2 * scale
    for start in (0, scale):             # thin lines can fall between two of the pixels taken
        rows = np.arange(start, img.shape[0], step).astype(int)
        cols = np.arange(start, img.shape[1], step).astype(int)
        rows, cols = rows[rows < img.shape[0]], cols[cols < img.shape[1]]      # rounding can add one
        if len(rows) < 41 or len(cols) < 81:
            continue
        if scale == 1:
            a = np.ascontiguousarray(img[int(start)::2, int(start)::2])
        else:
            a = img[rows].take(cols, 1)
        for x, y in _keys(a):
            action = max(_alike(a, x, y, "Cast"), _alike(a, x, y, "Fish"))
            gift = _alike(a, x, y, "Gift")
            if gift >= max(action, GIFT):
                _Size.gift = other = True
                continue
            label = _alike(a, x, y, "Lake") if action >= ACTION else 0
            if label >= LABEL:
                best = max(best, action + label)
            else:
                key = img, start + y * step, start + x * step, scale
                action = max(_alike_mono(*key, "Cast"), _alike_mono(*key, "Fish"))
                gift = _alike_mono(*key, "Gift")
                if gift >= max(action, MONO_ALIKE):
                    _Size.gift = other = True
                    continue
                label = _alike_mono(*key, "Lake") if action >= MONO_ALIKE else 0
                if label >= MONO_ALIKE:
                    best = max(best, action + label)
                else:
                    line = _line(*key)
                    like = _same(line, _Taught.picture) if taught() else 0
                    if like >= TAUGHT_ALIKE:
                        best = max(best, 1 + like)
                    elif not taught():
                        _remember(line, scale)
            other = True
        if best:
            break
    return best, other


def find(img):
    """(is the lake's prompt there, is it some other E prompt) for a full-resolution picture."""
    _Size.gift = False
    sure, other = _look(img, _Size.now)
    if sure and _Size.known:
        return True, False
    if _Size.known:
        # just missed? Try a touch smaller and larger in turn, and stay with what works
        _Size.turn += 1
        scale = _Size.now * (.97 if _Size.turn % 2 else 1.03)
        if _look(img, scale)[0]:
            _Size.now = scale
            return True, False
        return False, other
    if not sure:
        sizes = [SIZES[(_Size.turn + i) % len(SIZES)] for i in range(AT_ONCE)]
        _Size.turn += AT_ONCE
        if _Unknown.seen and time.monotonic() - _Unknown.when < 6:
            sizes[0] = _Unknown.scale    # there is a prompt it can't read: look at that one again
        for scale in sizes:
            sure = _look(img, scale)[0]
            if sure:
                _Size.now = scale
                break
    if not sure:
        return False, other
    # seen for the first time: settle on the size that fits best
    near = {_Size.now: sure}
    for by in (.94, .97, 1.03, 1.06):
        near[_Size.now * by] = _look(img, _Size.now * by)[0]
    _Size.now, _Size.known = max(near, key=near.get), True
    return True, False


_load()
