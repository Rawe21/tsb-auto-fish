"""Screen-capture helpers: Windows GDI on Windows, X11 on Linux.

It only reads the Roblox window's pixels, and only while Roblox is the active
window. Nothing is injected into Roblox and no picture is saved unless the
player presses F8 (see report.py).
"""
import ctypes
import os
import platform
import threading
import time

import numpy as np

if os.name == "nt":
    import win32
else:
    import x11

_seen = threading.local()               # the Roblox window this thread last looked at


def _channel(pixels, mask):
    shift = (mask & -mask).bit_length() - 1
    extra = max(0, (mask >> shift).bit_length() - 8)       # 10-bit colour: keep the top 8
    return ((pixels & mask) >> (shift + extra)).astype(np.uint8)


def to_rgb(raw, width, height, line, masks):
    """32-bit pixels, with their colour masks, as an RGB uint8 array."""
    if masks == (0xff0000, 0xff00, 0xff):
        a = np.frombuffer(raw, np.uint8).reshape(height, line)[:, :width * 4]
        return a.reshape(height, width, 4)[:, :, 2::-1]
    a = np.frombuffer(raw, np.uint32).reshape(height, line // 4)[:, :width]
    return np.dstack([_channel(a, mask) for mask in masks])


if os.name == "nt":
    def is_roblox(window):
        return win32.is_roblox(window)

    def _grab(x, y, width, height):
        return win32.grab(x, y, width, height)

    def grab(x, y, width, height):
        """Capture a screen rectangle of the Roblox window as an RGB uint8 array."""
        for _ in range(4):
            try:
                return _grab(x, y, width, height)
            except OSError:
                time.sleep(.05)             # it was just being moved or resized
                roblox_rect()
        raise OSError("can't see the game. Keep its whole window on the screen.")

    def looks_black():
        """True if the screen hands out an empty picture of the game."""
        rect = roblox_rect()
        if rect is None:
            return False
        x, y, w, h = rect
        return not grab(x + w // 4, y + h // 4, w // 2, h // 2)[::8, ::8].any()

    def roblox_rect():
        """(x, y, w, h) of the Roblox window, or None if it isn't the active window."""
        active = win32.foreground_window()
        if active is None or not is_roblox(active):
            return None
        rect = win32.rect(active)
        if rect is None or rect[2] < 200 or rect[3] < 200:
            return None
        _seen.window = active, rect[0], rect[1]
        return rect

    def windows():
        return win32.windows()

    def window_class(window):
        return win32.class_name(window).lower()

    def find_window():
        """Roblox's window, in front or not, or None."""
        found = [(win32.rect(window) or (0, 0, 0, 0), window)
                 for window in windows() if is_roblox(window)]
        # the player may have a small settings window too: the game is the big one
        return max(found, key=lambda f: f[0][2] * f[0][3])[1] if found else None

    def focus_roblox():
        """Bring the Roblox window to the front. False if Roblox isn't open."""
        return win32.bring_to_front(find_window())

    def picture():
        """All of the game's window for a screenshot, or None if it isn't open."""
        window = find_window()
        rect = win32.rect(window) if window is not None else None
        if rect is None:
            return None
        try:
            img = _grab(*rect)
        finally:
            win32.release_grabber()
        if img is None:
            raise OSError("can't see the game. Keep its whole window on the screen.")
        return img

    def needs_admin():
        """True when Roblox is elevated and this app is not: Windows blocks input then."""
        window = find_window()
        return bool(window is not None and win32.window_elevated(window)
                    and not win32.self_elevated())

    def about():
        """What a report should say about this PC: nothing personal."""
        window = find_window()
        return [("System", f"Windows {platform.release()} {platform.machine()}, "
                           f"Python {platform.python_version()}"),
                ("Desktop", f"build {platform.version()}"),
                ("Player", win32.class_name(window).lower() if window is not None else "not found")]

else:
    PLAYERS = ("sober", "nightcap-mac", "robloxplayer")    # part of their window class

    def is_roblox(window):
        name = x11.window_class(window)
        return any(player in name for player in PLAYERS) and "launcher" not in name

    def _grab(window, x, y, width, height):
        image = x11.X.XGetImage(x11.display(), window, x, y, width, height,
                                ctypes.c_ulong(-1).value, 2)
        if not image:
            return None
        try:
            i = image.contents
            if i.bits_per_pixel != 32:
                raise OSError("this screen isn't in 24-bit colour")
            return to_rgb(ctypes.string_at(i.data, i.bytes_per_line * height), width, height,
                          i.bytes_per_line, (i.red_mask, i.green_mask, i.blue_mask))
        finally:
            x11.X.XDestroyImage(image)

    def grab(x, y, width, height):
        """Capture a screen rectangle of the Roblox window as an RGB uint8 array."""
        for _ in range(4):
            window, left, top = _seen.window
            img = _grab(window, x - left, y - top, width, height)
            if img is not None:
                return img
            time.sleep(.05)                 # it was just being moved or resized
            roblox_rect()
        raise OSError("can't see the game. Keep its whole window on the screen.")

    def looks_black():
        """True if the desktop hands out an empty picture of the game."""
        rect = roblox_rect()
        if rect is None:
            return False
        x, y, w, h = rect
        return not grab(x + w // 4, y + h // 4, w // 2, h // 2)[::8, ::8].any()

    def roblox_rect():
        """(x, y, w, h) of the Roblox window, or None if it isn't the active window."""
        active = x11.numbers(x11.root(), "_NET_ACTIVE_WINDOW")
        if not active or not active[0] or not is_roblox(active[0]):
            return None
        rect = x11.rect(active[0])
        if rect is None or rect[2] < 200 or rect[3] < 200:
            return None
        _seen.window = active[0], rect[0], rect[1]
        return rect

    def windows():
        return x11.numbers(x11.root(), "_NET_CLIENT_LIST")

    def window_class(window):
        return x11.window_class(window)

    def find_window():
        """Roblox's window, in front or not, or None."""
        found = [(x11.rect(window) or (0, 0, 0, 0), window) for window in windows() if is_roblox(window)]
        # the player may have a small settings window too: the game is the big one
        return max(found, key=lambda f: f[0][2] * f[0][3])[1] if found else None

    def focus_roblox():
        """Bring the Roblox window to the front. False if Roblox isn't open."""
        window = find_window()
        if window is None:
            return False
        x11.activate(window)
        return True

    def picture():
        """All of the game's window for a screenshot, or None if it isn't open."""
        window = find_window()
        rect = x11.rect(window) if window is not None else None
        if rect is None:
            return None
        img = _grab(window, 0, 0, rect[2], rect[3])
        if img is None:
            raise OSError("can't see the game. Keep its whole window on the screen.")
        return img

    def needs_admin():
        return False                       # nothing like it here

    def about():
        """What a report should say about this PC: nothing personal."""
        desktop, kind = os.environ.get("XDG_CURRENT_DESKTOP", "?"), os.environ.get("XDG_SESSION_TYPE", "?")
        window = find_window()
        return [("System", f"Linux {platform.machine()}, Python {platform.python_version()}"),
                ("Desktop", f"{desktop} on {kind}"),
                ("Player", x11.window_class(window) if window is not None else "not found")]
