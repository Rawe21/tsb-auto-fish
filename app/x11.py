"""The few Xlib / XTest calls the app needs, through ctypes (no extra installs).

Every thread gets its own connection to the display, so the window and the macro
never share one.
"""
import ctypes
import threading
from ctypes import (POINTER, Structure, Union, byref, c_char, c_char_p, c_int, c_long,
                    c_ubyte, c_uint, c_ulong, c_void_p)


class NoDisplay(OSError):
    pass


def _load(name, package):
    try:
        return ctypes.CDLL(name)
    except OSError:
        raise NoDisplay(f"{name} is missing. Install {package} and try again.") from None


class XImage(Structure):
    # only the start of the real structure: Xlib makes and frees it, this just reads it
    _fields_ = [("width", c_int), ("height", c_int), ("xoffset", c_int), ("format", c_int),
                ("data", c_void_p), ("byte_order", c_int), ("bitmap_unit", c_int),
                ("bitmap_bit_order", c_int), ("bitmap_pad", c_int), ("depth", c_int),
                ("bytes_per_line", c_int), ("bits_per_pixel", c_int),
                ("red_mask", c_ulong), ("green_mask", c_ulong), ("blue_mask", c_ulong)]


class XClassHint(Structure):
    _fields_ = [("name", c_void_p), ("cls", c_void_p)]


class XClientMessage(Structure):
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int),
                ("display", c_void_p), ("window", c_ulong), ("message_type", c_ulong),
                ("format", c_int), ("data", c_long * 5)]


class XEvent(Union):
    _fields_ = [("client", XClientMessage), ("pad", c_long * 24)]


X = _load("libX11.so.6", "libX11")
T = _load("libXtst.so.6", "libXtst")


def _declare(lib, name, result, *args):
    call = getattr(lib, name)
    call.restype, call.argtypes = result, args


_declare(X, "XInitThreads", c_int)
_declare(X, "XOpenDisplay", c_void_p, c_char_p)
_declare(X, "XDefaultRootWindow", c_ulong, c_void_p)
_declare(X, "XInternAtom", c_ulong, c_void_p, c_char_p, c_int)
_declare(X, "XGetWindowProperty", c_int, c_void_p, c_ulong, c_ulong, c_long, c_long, c_int,
         c_ulong, POINTER(c_ulong), POINTER(c_int), POINTER(c_ulong), POINTER(c_ulong),
         POINTER(c_void_p))
_declare(X, "XGetClassHint", c_int, c_void_p, c_ulong, POINTER(XClassHint))
_declare(X, "XGetGeometry", c_int, c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_int),
         POINTER(c_int), POINTER(c_uint), POINTER(c_uint), POINTER(c_uint), POINTER(c_uint))
_declare(X, "XTranslateCoordinates", c_int, c_void_p, c_ulong, c_ulong, c_int, c_int,
         POINTER(c_int), POINTER(c_int), POINTER(c_ulong))
_declare(X, "XGetImage", POINTER(XImage), c_void_p, c_ulong, c_int, c_int, c_uint, c_uint,
         c_ulong, c_int)
_declare(X, "XDestroyImage", c_int, POINTER(XImage))
_declare(X, "XSendEvent", c_int, c_void_p, c_ulong, c_int, c_long, POINTER(XEvent))
_declare(X, "XQueryKeymap", c_int, c_void_p, POINTER(c_char))
_declare(X, "XKeysymToKeycode", c_ubyte, c_void_p, c_ulong)
_declare(X, "XSync", c_int, c_void_p, c_int)
_declare(X, "XFree", c_int, c_void_p)
_declare(T, "XTestQueryExtension", c_int, c_void_p, POINTER(c_int), POINTER(c_int),
         POINTER(c_int), POINTER(c_int))
_declare(T, "XTestFakeKeyEvent", c_int, c_void_p, c_uint, c_int, c_ulong)
_declare(T, "XTestFakeButtonEvent", c_int, c_void_p, c_uint, c_int, c_ulong)
_declare(T, "XTestFakeMotionEvent", c_int, c_void_p, c_int, c_int, c_int, c_ulong)
_declare(T, "XTestFakeRelativeMotionEvent", c_int, c_void_p, c_int, c_int, c_ulong)

# A window can close between two calls. Xlib's own answer to that is to end the program;
# here the call just comes back empty. Set before tkinter opens its own connection.
_ErrorHandler = ctypes.CFUNCTYPE(c_int, c_void_p, c_void_p)
_quiet = _ErrorHandler(lambda display, event: 0)
X.XSetErrorHandler.argtypes = [_ErrorHandler]
X.XSetErrorHandler.restype = c_void_p
X.XInitThreads()
X.XSetErrorHandler(_quiet)

_mine = threading.local()


def display():
    if getattr(_mine, "display", None) is None:
        _mine.display = X.XOpenDisplay(None)
        if not _mine.display:
            raise NoDisplay("No X11 display found. On Wayland, XWayland has to be on.")
    return _mine.display


def root():
    return X.XDefaultRootWindow(display())


def atom(name):
    return X.XInternAtom(display(), name.encode(), 0)


def numbers(window, name):
    """A window property that holds windows or atoms, as a list (empty if not set)."""
    kind, fmt, count, rest = c_ulong(), c_int(), c_ulong(), c_ulong()
    data = c_void_p()
    failed = X.XGetWindowProperty(display(), window, atom(name), 0, 4096, 0, 0, byref(kind),
                                  byref(fmt), byref(count), byref(rest), byref(data))
    if failed or not data.value:
        return []
    try:
        # 32-bit properties arrive as C longs, whatever the size of a long is
        return list((c_ulong * count.value).from_address(data.value)) if fmt.value == 32 else []
    finally:
        X.XFree(data)


def window_class(window):
    """The program a window belongs to, in lower case: its two WM_CLASS names."""
    hint = XClassHint()
    if not X.XGetClassHint(display(), window, byref(hint)):
        return ""
    names = []
    for pointer in (hint.name, hint.cls):
        if pointer:
            names.append(ctypes.string_at(pointer).decode("utf-8", "replace").lower())
            X.XFree(pointer)
    return " ".join(names)


def rect(window):
    """(x, y, width, height) of a window on the screen, or None if it is gone."""
    parent, x, y, child = c_ulong(), c_int(), c_int(), c_ulong()
    w, h, border, depth = c_uint(), c_uint(), c_uint(), c_uint()
    if not X.XGetGeometry(display(), window, byref(parent), byref(x), byref(y), byref(w),
                          byref(h), byref(border), byref(depth)):
        return None
    if not X.XTranslateCoordinates(display(), window, parent, 0, 0, byref(x), byref(y),
                                   byref(child)):
        return None
    return x.value, y.value, w.value, h.value


def activate(window):
    """Ask the desktop to bring a window to the front."""
    event = XEvent()
    event.client.type = 33                       # ClientMessage
    event.client.window = window
    event.client.message_type = atom("_NET_ACTIVE_WINDOW")
    event.client.format = 32
    event.client.data[0] = 2                     # asked for by the user
    X.XSendEvent(display(), root(), 0, (1 << 20) | (1 << 19), byref(event))
    X.XSync(display(), 0)
