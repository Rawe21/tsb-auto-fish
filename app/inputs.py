"""Ordinary keyboard/mouse input: Windows SendInput, or X11's XTest on Linux."""
import ctypes
import os
import time

if os.name == "nt":
    import win32

    VK_E, VK_W, VK_SPACE = 0x45, 0x57, 0x20
    VK_F6, VK_F7, VK_F8 = 0x75, 0x76, 0x77

    def available():
        return True

    def _key(vk, down):
        win32.key_event(vk, down)

    def e_down():
        _key(VK_E, True)

    def e_up():
        _key(VK_E, False)

    def w_down():
        _key(VK_W, True)

    def w_up():
        _key(VK_W, False)

    def space_down():
        _key(VK_SPACE, True)

    def space_up():
        _key(VK_SPACE, False)

    def tap_space(hold=0.06):
        _key(VK_SPACE, True)
        try:
            time.sleep(hold)
        finally:
            _key(VK_SPACE, False)

    def mouse_down():
        win32.mouse_event(win32.MOUSEEVENTF_LEFTDOWN)

    def mouse_up():
        win32.mouse_event(win32.MOUSEEVENTF_LEFTUP)

    def right_down():
        win32.mouse_event(win32.MOUSEEVENTF_RIGHTDOWN)

    def right_up():
        win32.mouse_event(win32.MOUSEEVENTF_RIGHTUP)

    def move_by(dx, dy):
        win32.mouse_event(win32.MOUSEEVENTF_MOVE, dx, dy)

    def wheel(steps):
        for _ in range(abs(steps)):
            win32.mouse_event(win32.MOUSEEVENTF_WHEEL,
                              data=win32.WHEEL_DELTA if steps > 0 else -win32.WHEEL_DELTA)

    def left_click(hold=0.04):
        mouse_down()
        try:
            time.sleep(hold)
        finally:
            mouse_up()

    def move_to(x, y):
        win32.move_to(x, y)

    def point_at(x, y):
        """Move there in two steps: Roblox's buttons only react to a mouse that moves."""
        move_to(x - 2, y)
        time.sleep(.02)
        move_to(x, y)

    class Hotkey:
        """True once per physical press."""

        def __init__(self, vk):
            self.vk, self.down = vk, False

        def pressed(self):
            now = win32.key_down(self.vk)
            hit = now and not self.down
            self.down = now
            return hit

else:
    import x11

    KEY_E, KEY_W, KEY_SPACE = 26, 25, 65          # evdev fallbacks if keysym lookup returns 0
    XK_E, XK_W, XK_SPACE = 0x0065, 0x0077, 0x0020
    VK_F6, VK_F7, VK_F8 = 0xFFC3, 0xFFC4, 0xFFC5  # X11's names for these keys
    _keycodes = {}

    def keycode_for(keysym, fallback):
        """Resolve an X11 keysym to a keycode, cached per keysym, with a fallback."""
        if keysym not in _keycodes:
            try:
                code = int(x11.X.XKeysymToKeycode(x11.display(), keysym))
            except OSError:
                return fallback
            if not code:
                return fallback
            _keycodes[keysym] = code
        return _keycodes[keysym]

    def available():
        n = [ctypes.c_int() for _ in range(4)]
        return bool(x11.T.XTestQueryExtension(x11.display(), *map(ctypes.byref, n)))

    def _sent(ok):
        x11.X.XSync(x11.display(), 0)
        if not ok:
            raise OSError("the desktop refused the input")

    def _key(code, down):
        _sent(x11.T.XTestFakeKeyEvent(x11.display(), code, down, 0))

    def _mouse(down, button=1):
        _sent(x11.T.XTestFakeButtonEvent(x11.display(), button, down, 0))

    def e_down():
        _key(keycode_for(XK_E, KEY_E), 1)

    def e_up():
        _key(keycode_for(XK_E, KEY_E), 0)

    def w_down():
        _key(keycode_for(XK_W, KEY_W), 1)

    def w_up():
        _key(keycode_for(XK_W, KEY_W), 0)

    def space_down():
        _key(keycode_for(XK_SPACE, KEY_SPACE), 1)

    def space_up():
        _key(keycode_for(XK_SPACE, KEY_SPACE), 0)

    def tap_space(hold=0.06):
        code = keycode_for(XK_SPACE, KEY_SPACE)
        _key(code, 1)
        try:
            time.sleep(hold)
        finally:
            _key(code, 0)

    def mouse_down():
        _mouse(1)

    def mouse_up():
        _mouse(0)

    def right_down():
        _mouse(1, 3)

    def right_up():
        _mouse(0, 3)

    def move_by(dx, dy):
        _sent(x11.T.XTestFakeRelativeMotionEvent(x11.display(), dx, dy, 0))

    def wheel(steps):
        button = 4 if steps > 0 else 5     # X11 has a button for each direction of the wheel
        for _ in range(abs(steps)):
            _mouse(1, button)
            _mouse(0, button)

    def left_click(hold=0.04):
        mouse_down()
        try:
            time.sleep(hold)
        finally:
            mouse_up()

    def move_to(x, y):
        _sent(x11.T.XTestFakeMotionEvent(x11.display(), -1, int(x), int(y), 0))

    def point_at(x, y):
        """Move there in two steps: Roblox's buttons only react to a mouse that moves."""
        move_to(x - 2, y)
        time.sleep(.02)
        move_to(x, y)

    class Hotkey:
        """True once per physical press."""

        def __init__(self, keysym):
            self.keysym, self.code, self.down = keysym, None, False

        def pressed(self):
            if self.code is None:
                self.code = x11.X.XKeysymToKeycode(x11.display(), self.keysym)
            keys = ctypes.create_string_buffer(32)
            x11.X.XQueryKeymap(x11.display(), keys)
            now = bool(self.code and keys.raw[self.code // 8] >> (self.code % 8) & 1)
            hit = now and not self.down
            self.down = now
            return hit
