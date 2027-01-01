"""The window's few shapes with smooth edges, which tkinter's own shapes don't have.

They are worked out four times too large and averaged down. The present in the background
is the only picture file, gift.png.
"""
import os

import numpy as np

import report

FINE = 4


def rgb(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


class Shape:
    """A small picture. Sizes don't depend on the display scale."""

    def __init__(self, width, height, scale, ground):
        self.size = round(height * scale), round(width * scale)
        rows, cols = self.size[0] * FINE, self.size[1] * FINE
        self.y = ((np.arange(rows) + .5) / (scale * FINE))[:, None]
        self.x = ((np.arange(cols) + .5) / (scale * FINE))[None, :]
        self.paint = np.zeros((rows, cols, 3), np.float32)
        self.paint[:] = rgb(ground)

    def box(self, x0, y0, x1, y1, colour, r):
        dx = np.maximum(np.maximum(x0 + r - self.x, self.x - x1 + r), 0)
        dy = np.maximum(np.maximum(y0 + r - self.y, self.y - y1 + r), 0)
        self.paint[dx * dx + dy * dy <= r * r] = rgb(colour)

    def stroke(self, x0, y0, x1, y1, thick, colour):
        dx, dy = x1 - x0, y1 - y0
        along = np.clip(((self.x - x0) * dx + (self.y - y0) * dy) / (dx * dx + dy * dy), 0, 1)
        off = (self.x - x0 - along * dx) ** 2 + (self.y - y0 - along * dy) ** 2
        self.paint[off <= (thick / 2) ** 2] = rgb(colour)

    def png(self):
        rows, cols = self.size
        img = self.paint.reshape(rows, FINE, cols, FINE, 3).mean((1, 3))
        return report.png(img.round().astype(np.uint8), 1)


def button(scale, width, height, colour, ground, r=6):
    shape = Shape(width, height, scale, ground)
    shape.box(0, 0, width, height, colour, r)
    return shape.png()


def light(scale, on, colour, ground):
    """On: a filled dot with a tick. Off: an empty ring."""
    shape = Shape(14, 14, scale, ground)
    shape.box(.5, .5, 13.5, 13.5, colour, 6.5)
    if on:
        shape.stroke(4, 7.2, 6.2, 9.5, 1.7, ground)
        shape.stroke(6.2, 9.5, 10.2, 4.8, 1.7, ground)
    else:
        shape.box(2, 2, 12, 12, ground, 5)
    return shape.png()


def gift(scale, tall, strength):
    """The present, see-through: strength 1 would be solid."""
    img = report.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gift.png")).astype(np.float32)
    alpha = img[..., 3:] / 255
    img = np.dstack([img[..., :3] * alpha, alpha])          # so the edges don't get dark
    by = tall * scale / img.shape[0]
    for axis in (0, 1):
        size = img.shape[axis]
        at = np.clip((np.arange(round(size * by)) + .5) / by - .5, 0, size - 1.001)
        first = at.astype(int)
        part = (at - first).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
        img = np.take(img, first, axis) * (1 - part) + np.take(img, first + 1, axis) * part
    alpha = img[..., 3:]
    img = np.dstack([img[..., :3] / np.maximum(alpha, 1e-3), alpha * 255 * strength])
    return report.png(img.round().clip(0, 255).astype(np.uint8), 1)


def switch(scale, on, colour, ground):
    shape = Shape(32, 18, scale, ground)
    shape.box(0, 0, 32, 18, colour, 9)
    x = 23 if on else 9
    shape.box(x - 6.5, 2.5, x + 6.5, 15.5, "#ffffff", 6.5)
    return shape.png()


def swatch(scale, half, other, chosen, ring, ground):
    """A round sample of a colour set, ringed if it is the one in use."""
    shape = Shape(24, 24, scale, ground)
    if chosen:
        shape.box(0, 0, 24, 24, ring, 12)
        shape.box(2, 2, 22, 22, ground, 10)
    shape.box(4, 4, 20, 20, half, 8)
    left = (shape.x - 12) ** 2 + (shape.y - 12) ** 2 <= 64
    shape.paint[left & (shape.x > 12)] = rgb(other)
    return shape.png()


def icon(size, ground, colour):
    """The game's "!" on a plain square, for the title bar."""
    shape = Shape(32, 32, size / 32, ground)
    shape.stroke(16, 7, 16, 17.5, 6, colour)
    shape.stroke(16, 25, 16, 25.1, 6, colour)
    return shape.png()
