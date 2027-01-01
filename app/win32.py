"""The few Win32 calls the app needs, through ctypes (no extra installs).

Only imported on Windows. Everything here is ordinary Win32: find the Roblox
window, copy pixels from the screen, send normal keyboard/mouse input, and ask
whether a window is running as administrator. Nothing reads Roblox's memory,
nothing injects code, and nothing goes online.
"""
import ctypes
from ctypes import wintypes
import threading

import numpy as np

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
try:
    dwmapi = ctypes.WinDLL("dwmapi")
except OSError:
    dwmapi = None
try:
    shcore = ctypes.WinDLL("shcore")
except OSError:
    shcore = None

ULONG_PTR = ctypes.c_size_t
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

ROBLOX_CLASS = "windowsclient"      # Roblox's main window class, in lower case
SW_RESTORE = 9
GA_ROOT = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TOKEN_ELEVATION = 20
ERROR_ALREADY_EXISTS = 183
FR_PRIVATE = 0x10
SRCCOPY = 0x00CC0020
BI_RGB = 0
DIB_RGB_COLORS = 0
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120
MAPVK_VK_TO_VSC = 0
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36


# -- structures --------------------------------------------------------------
class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 1)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


# -- declarations ------------------------------------------------------------
def _sig(func, restype, *argtypes):
    func.restype = restype
    func.argtypes = argtypes


_sig(user32.EnumWindows, wintypes.BOOL, WNDENUMPROC, wintypes.LPARAM)
_sig(user32.IsWindowVisible, wintypes.BOOL, wintypes.HWND)
_sig(user32.GetClassNameW, ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
_sig(user32.GetWindowTextW, ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
_sig(user32.GetClientRect, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(RECT))
_sig(user32.ClientToScreen, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(POINT))
_sig(user32.GetForegroundWindow, wintypes.HWND)
_sig(user32.GetAncestor, wintypes.HWND, wintypes.HWND, wintypes.UINT)
_sig(user32.GetWindowThreadProcessId, wintypes.DWORD, wintypes.HWND,
     ctypes.POINTER(wintypes.DWORD))
_sig(user32.IsIconic, wintypes.BOOL, wintypes.HWND)
_sig(user32.ShowWindow, wintypes.BOOL, wintypes.HWND, ctypes.c_int)
_sig(user32.SetForegroundWindow, wintypes.BOOL, wintypes.HWND)
_sig(user32.BringWindowToTop, wintypes.BOOL, wintypes.HWND)
_sig(user32.AttachThreadInput, wintypes.BOOL, wintypes.DWORD, wintypes.DWORD,
     wintypes.BOOL)
_sig(user32.GetDC, wintypes.HDC, wintypes.HWND)
_sig(user32.ReleaseDC, ctypes.c_int, wintypes.HWND, wintypes.HDC)
_sig(user32.SetCursorPos, wintypes.BOOL, ctypes.c_int, ctypes.c_int)
_sig(user32.GetAsyncKeyState, wintypes.SHORT, ctypes.c_int)
_sig(user32.SendInput, wintypes.UINT, wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
_sig(user32.MapVirtualKeyW, wintypes.UINT, wintypes.UINT, wintypes.UINT)
_sig(user32.GetParent, wintypes.HWND, wintypes.HWND)
_sig(user32.SetProcessDPIAware, wintypes.BOOL)

_sig(gdi32.CreateCompatibleDC, wintypes.HDC, wintypes.HDC)
_sig(gdi32.DeleteDC, wintypes.BOOL, wintypes.HDC)
_sig(gdi32.CreateCompatibleBitmap, wintypes.HBITMAP, wintypes.HDC, ctypes.c_int,
     ctypes.c_int)
_sig(gdi32.SelectObject, wintypes.HANDLE, wintypes.HDC, wintypes.HANDLE)
_sig(gdi32.BitBlt, wintypes.BOOL, wintypes.HDC, ctypes.c_int, ctypes.c_int,
     ctypes.c_int, ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int,
     wintypes.DWORD)
_sig(gdi32.GetDIBits, ctypes.c_int, wintypes.HDC, wintypes.HBITMAP, wintypes.UINT,
     wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(BITMAPINFO), wintypes.UINT)
_sig(gdi32.DeleteObject, wintypes.BOOL, wintypes.HANDLE)
_sig(gdi32.AddFontResourceExW, ctypes.c_int, wintypes.LPCWSTR, wintypes.DWORD,
     ctypes.c_void_p)
_sig(gdi32.RemoveFontResourceExW, wintypes.BOOL, wintypes.LPCWSTR, wintypes.DWORD,
     ctypes.c_void_p)

_sig(kernel32.GetCurrentProcess, wintypes.HANDLE)
_sig(kernel32.GetCurrentThreadId, wintypes.DWORD)
_sig(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
_sig(kernel32.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL,
     wintypes.DWORD)
_sig(kernel32.CreateMutexW, wintypes.HANDLE, ctypes.c_void_p, wintypes.BOOL,
     wintypes.LPCWSTR)

_sig(advapi32.OpenProcessToken, wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD,
     ctypes.POINTER(wintypes.HANDLE))
_sig(advapi32.GetTokenInformation, wintypes.BOOL, wintypes.HANDLE, ctypes.c_int,
     ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))

if dwmapi is not None:
    _sig(dwmapi.DwmSetWindowAttribute, ctypes.c_long, wintypes.HWND, wintypes.DWORD,
         ctypes.c_void_p, wintypes.DWORD)
if shcore is not None:
    _sig(shcore.SetProcessDpiAwareness, ctypes.c_long, ctypes.c_int)


# -- setup -------------------------------------------------------------------
def dpi_aware():
    """Use real screen pixels, not a stretched copy, on scaled displays."""
    try:
        context = user32.SetProcessDpiAwarenessContext
        _sig(context, wintypes.BOOL, ctypes.c_void_p)
        if context(ctypes.c_void_p(-4)):          # PER_MONITOR_AWARE_V2
            return
    except (AttributeError, OSError):
        pass
    if shcore is not None:
        try:
            shcore.SetProcessDpiAwareness(2)      # PROCESS_PER_MONITOR_DPI_AWARE
            return
        except OSError:
            pass
    try:
        user32.SetProcessDPIAware()
    except OSError:
        pass


def already_running(name="Local\\TSB-Auto-Fish"):
    """A named Windows mutex; returns (already_running, handle_to_keep)."""
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, name)
    return bool(handle) and ctypes.get_last_error() == ERROR_ALREADY_EXISTS, handle


def add_private_font(path):
    """Make one font file available to this process only; nothing is installed."""
    try:
        return bool(gdi32.AddFontResourceExW(path, FR_PRIVATE, None))
    except OSError:
        return False


def remove_private_font(path):
    try:
        gdi32.RemoveFontResourceExW(path, FR_PRIVATE, None)
    except OSError:
        pass


# -- windows -----------------------------------------------------------------
def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    length = user32.GetClassNameW(hwnd, buf, len(buf))
    return buf.value if length else ""


def window_text(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    length = user32.GetWindowTextW(hwnd, buf, len(buf))
    return buf.value if length else ""


def is_roblox(hwnd):
    return class_name(hwnd).lower() == ROBLOX_CLASS


def windows():
    """Every visible top-level window."""
    found = []

    @WNDENUMPROC
    def each(hwnd, _param):
        if user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)
    return found


def rect(hwnd):
    """(x, y, w, h) of a window's client area on the screen, or None if it is gone."""
    box = RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(box)):
        return None
    width, height = box.right - box.left, box.bottom - box.top
    if width <= 0 or height <= 0:
        return None
    point = POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(point)):
        return None
    return point.x, point.y, width, height


def foreground_window():
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    root = user32.GetAncestor(hwnd, GA_ROOT)
    return root or hwnd


def bring_to_front(hwnd):
    """Bring a window to the front. False if Windows would not let us."""
    if not hwnd:
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if user32.GetForegroundWindow() == hwnd:
        return True
    user32.SetForegroundWindow(hwnd)
    if user32.GetForegroundWindow() == hwnd:
        return True
    # Windows only lets the foreground program hand over focus. Borrow the
    # foreground thread's input state for the call, the same way Alt-Tab does.
    front = user32.GetForegroundWindow()
    current = kernel32.GetCurrentThreadId()
    front_thread = user32.GetWindowThreadProcessId(front, None) if front else 0
    target_thread = user32.GetWindowThreadProcessId(hwnd, None)
    attached = []
    for thread in (front_thread, target_thread):
        if thread and thread != current and thread not in attached:
            if user32.AttachThreadInput(current, thread, True):
                attached.append(thread)
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        for thread in attached:
            user32.AttachThreadInput(current, thread, False)
    return user32.GetForegroundWindow() == hwnd


# -- capture -----------------------------------------------------------------
class _Grabber:
    """One thread's reusable memory bitmap for screen capture."""

    def __init__(self):
        self.screen_dc = None
        self.mem_dc = None
        self.bitmap = None
        self.size = (0, 0)

    def _prepare(self, width, height):
        if self.screen_dc is None:
            self.screen_dc = user32.GetDC(None)
            if not self.screen_dc:
                raise OSError("can't read the screen")
            self.mem_dc = gdi32.CreateCompatibleDC(self.screen_dc)
            if not self.mem_dc:
                raise OSError("can't read the screen")
        if self.size == (width, height):
            return
        if self.bitmap:
            gdi32.DeleteObject(self.bitmap)
            self.bitmap = None
        self.bitmap = gdi32.CreateCompatibleBitmap(self.screen_dc, width, height)
        if not self.bitmap:
            raise OSError("the game window is too large to capture")
        self.size = (width, height)

    def grab(self, x, y, width, height):
        self._prepare(width, height)
        # GetDIBits needs the bitmap out of the memory DC, so select it only for
        # the copy itself and put the DC's original bitmap back afterwards.
        previous = gdi32.SelectObject(self.mem_dc, self.bitmap)
        try:
            ok = gdi32.BitBlt(self.mem_dc, 0, 0, width, height, self.screen_dc, x, y, SRCCOPY)
        finally:
            gdi32.SelectObject(self.mem_dc, previous)
        if not ok:
            raise OSError("can't see the game. Keep its whole window on the screen.")
        info = BITMAPINFO()
        info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height          # negative: top row first
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        info.bmiHeader.biCompression = BI_RGB
        buf = ctypes.create_string_buffer(width * height * 4)
        got = gdi32.GetDIBits(self.mem_dc, self.bitmap, 0, height, buf,
                              ctypes.byref(info), DIB_RGB_COLORS)
        if got != height:
            raise OSError("can't read the game's pixels")
        pixels = np.frombuffer(buf, np.uint8).reshape(height, width, 4)
        return pixels[:, :, 2::-1].copy()          # BGRA -> RGB


_grabbers = threading.local()


def grab(x, y, width, height):
    """A rectangle of the screen as an RGB uint8 array."""
    grabber = getattr(_grabbers, "grabber", None)
    if grabber is None:
        grabber = _grabbers.grabber = _Grabber()
    return grabber.grab(int(x), int(y), int(width), int(height))


def release_grabber():
    """Free this thread's capture bitmap (used by the one-off F8 screenshot thread)."""
    grabber = getattr(_grabbers, "grabber", None)
    if grabber is None:
        return
    if grabber.bitmap:
        gdi32.DeleteObject(grabber.bitmap)
    if grabber.mem_dc:
        gdi32.DeleteDC(grabber.mem_dc)
    if grabber.screen_dc:
        user32.ReleaseDC(None, grabber.screen_dc)
    _grabbers.grabber = None


# -- input -------------------------------------------------------------------
def _send(inp):
    if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
        raise OSError("the desktop refused the input")


def key_event(vk, down):
    """Press or release a key by its virtual-key code, using its scan code too."""
    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
    flags = 0 if down else KEYEVENTF_KEYUP
    if scan:
        flags |= KEYEVENTF_SCANCODE
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = KEYBDINPUT(wVk=0 if scan else vk, wScan=scan, dwFlags=flags,
                          time=0, dwExtraInfo=0)
    _send(inp)


def key_down(vk):
    """True while the physical key is held, whatever window is active."""
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def mouse_event(flags, dx=0, dy=0, data=0):
    inp = INPUT(type=INPUT_MOUSE)
    inp.u.mi = MOUSEINPUT(dx=dx, dy=dy, mouseData=data & 0xFFFFFFFF, dwFlags=flags,
                          time=0, dwExtraInfo=0)
    _send(inp)


def move_to(x, y):
    if not user32.SetCursorPos(int(x), int(y)):
        raise OSError("the desktop refused the input")


# -- permissions and title bar ------------------------------------------------
def _token_elevated(process):
    """True/False, or None if the process refused to say (usually access denied)."""
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(process, TOKEN_QUERY, ctypes.byref(token)):
        return None if ctypes.get_last_error() == 5 else False
    try:
        elevated, size = wintypes.DWORD(), wintypes.DWORD()
        if not advapi32.GetTokenInformation(token, TOKEN_ELEVATION, ctypes.byref(elevated),
                                            ctypes.sizeof(elevated), ctypes.byref(size)):
            return None
        return bool(elevated.value)
    finally:
        kernel32.CloseHandle(token)


def self_elevated():
    return _token_elevated(kernel32.GetCurrentProcess()) is True


def window_elevated(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return False
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not process:
        # Access denied is what a normal app sees when the target is elevated.
        return ctypes.get_last_error() == 5
    try:
        return _token_elevated(process) is not False
    finally:
        kernel32.CloseHandle(process)


def top_level_hwnd(root):
    """The real top-level window behind a Tk window."""
    hwnd = root.winfo_id()
    parent = user32.GetParent(hwnd)
    return parent or hwnd


def title_bar_colour(hwnd, dark, colourref, textref):
    """Ask Windows 10/11 to tint the title bar. Older versions just say no."""
    if dwmapi is None:
        return
    flag = wintypes.DWORD(1 if dark else 0)
    for attribute in (DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD):
        if dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(flag),
                                        ctypes.sizeof(flag)) == 0:
            break
    colour = wintypes.DWORD(colourref)
    dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(colour),
                                 ctypes.sizeof(colour))
    text = wintypes.DWORD(textref)
    dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_TEXT_COLOR, ctypes.byref(text),
                                 ctypes.sizeof(text))
