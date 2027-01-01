"""Puts the camera where your character, the fish bar and the prompt are all easy to see.

Zoom and height both have a fixed end, so going there first and then a known way back gives
the same view every time, without ever going into first person:
  1. drag the view up to its highest point and scroll all the way out,
  2. turn it a little and back, to see how far your mouse sensitivity turns it,
  3. scroll in, and lower the view to a slant from behind.
Which way you face doesn't change.
"""
import numpy as np

OUT, IN = 24, 9                # scroll steps to get right out for sure, then in to a good distance
UP = 2200                      # pixels to drag to get to the highest point for sure
LOWER = 42                     # degrees to come back down: ~38 deg behind-the-back slant
TURN = 40                      # pixels for the test turn
USUAL = .26                    # degrees per pixel sideways at 1x Roblox sensitivity
HEIGHT_SHARE = .77             # up and down is slower than sideways by this much
SPOT = .66, .42                # where the mouse is meanwhile: a place with nothing to click on
SIZES = .17, .31               # good heights of the fish bar, as parts of the game's height


def turned(before, after):
    """How many degrees the view turned between two square pictures from above, or None."""
    rings = []
    for img in (before, after):
        grey = img.astype(np.float32).sum(2)
        middle = len(grey) / 2
        angle = np.arange(720) * np.pi / 360
        far = np.linspace(.2, .96, 40)[:, None] * middle
        ring = grey[(middle + far * np.sin(angle)).astype(int), (middle + far * np.cos(angle)).astype(int)]
        ring = ring - ring.mean(1, keepdims=True)
        rings.append(np.fft.rfft(ring / (np.sqrt((ring ** 2).sum(1, keepdims=True)) + 1e-6)))
    like = np.fft.irfft((rings[1] * rings[0].conj()).sum(0), 720) / 40
    best = int(like.argmax())
    if like[best] < .5:
        return None
    return best / 2 if best < 360 else best / 2 - 360


def lower_by(degrees):
    """Pixels to drag for the last step, from the measured turn (None: the usual sensitivity)."""
    per_pixel = USUAL
    # A 40px drag turns ~6..26 deg across 1x..2x DPI; larger values are periodic plank aliasing
    if degrees is not None and .15 <= abs(degrees) / TURN <= .65:
        per_pixel = abs(degrees) / TURN
    return max(3, round(LOWER / (per_pixel * HEIGHT_SHARE)))


def better(tall, view):
    """Scroll steps that would bring the fish bar to a good size: -1, 0 or 1."""
    share = tall / view
    return 1 if share < SIZES[0] else -1 if share > SIZES[1] else 0
