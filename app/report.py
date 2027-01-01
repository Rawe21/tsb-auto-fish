"""Screenshots for finding out what goes wrong on someone else's PC.

Only taken when the player presses F8, and only of the Roblox window. Each one is a picture
plus a text file with what the app sees. Nothing is sent anywhere.
"""
import glob
import os
import struct
import time
import zlib

import numpy as np

VERSION = "2.1"
HERE = os.path.dirname(os.path.abspath(__file__))
# next to the .exe if this is the packed app, else next to the code
FOLDER = os.path.join(os.path.dirname(HERE) if os.path.basename(HERE) == "files" else HERE,
                      "screenshots")
KEEP = 10                                # older ones are deleted
COVER = (185, 200, 206)


def png(img, level=6):
    """An RGB, RGBA or grey uint8 array as the bytes of a PNG file."""
    img = np.ascontiguousarray(img)
    height, width = img.shape[:2]
    depth = 1 if img.ndim == 2 else img.shape[2]
    rows = np.zeros((height, 1 + width * depth), np.uint8)
    rows[:, 1:] = img.reshape(height, -1)

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    head = struct.pack(">IIBBBBB", width, height, 8, {1: 0, 3: 2, 4: 6}[depth], 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
            + chunk(b"IDAT", zlib.compress(rows.tobytes(), level)) + chunk(b"IEND", b""))


def read(path):
    """The pixels of a picture that png() wrote."""
    with open(path, "rb") as f:
        data = f.read()
    width, height = struct.unpack(">II", data[16:24])
    start = data.index(b"IDAT")
    size = struct.unpack(">I", data[start - 4:start])[0]
    rows = np.frombuffer(zlib.decompress(data[start + 4:start + 4 + size]), np.uint8)
    return rows.reshape(height, -1)[:, 1:].reshape(height, width, -1)


def small(path, wide, tall):
    """A picture made small enough to fit, as PNG bytes."""
    img = read(path)
    by = max(1, -(-img.shape[1] // wide), -(-img.shape[0] // tall))
    h, w = img.shape[0] // by, img.shape[1] // by
    img = img[:h * by, :w * by].reshape(h, by, w, by, -1).mean((1, 3))
    return png(img.round().astype(np.uint8), 1)


def shots():
    """The saved screenshots, newest first."""
    return sorted(glob.glob(os.path.join(FOLDER, "fish_*.png")), reverse=True)


def delete(paths):
    """Delete screenshots, each with its text file."""
    for path in paths:
        for name in (path, path[:-4] + ".txt"):
            if os.path.exists(name):
                os.remove(name)


def cover(img):
    """Paint over the chat (top left) and the player list (top right)."""
    img = img.copy()
    h, w = img.shape[:2]
    img[:int(h * .42), :int(w * .3)] = COVER
    img[:int(h * .5), int(w * .8):] = COVER
    return img


def save(img, lines):
    """Write the picture and its text file. Returns the picture's path."""
    os.makedirs(FOLDER, exist_ok=True)
    path = os.path.join(FOLDER, time.strftime("fish_%Y-%m-%d_%H-%M-%S"))
    with open(path + ".png", "wb") as f:
        f.write(png(cover(img)))
    with open(path + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    delete(shots()[KEEP:])
    return path + ".png"
