"""Says what the app can and can't do on this PC. Presses nothing, saves nothing."""
import os
import platform
import sys
import time

sys.dont_write_bytecode = True

WINDOWS = os.name == "nt"


def lake(screen):
    """Look for the lake's prompt for a while and say how it went."""
    import prompt
    print("Prompt:   stay in the game, where the Lake / Fish prompt shows, for 15 seconds.")
    end, looks, took, others = time.time() + 15, 0, 0, 0
    img = None
    while time.time() < end:
        rect = screen.roblox_rect()
        if rect:
            x, y, w, h = rect
            left, top, aw, ah = prompt.area(w, h)
            img = screen.grab(x + left, y + top, aw, ah)
            start = time.perf_counter()
            here, other = prompt.find(img)
            took, looks, others = took + time.perf_counter() - start, looks + 1, others + other
            if here:
                print(f"Prompt:   found, size x{prompt.size():.2f}")
                return True
        time.sleep(.1)
    print(f"Prompt:   not recognised ({looks} looks, {others} saw another prompt, "
          f"{took / max(looks, 1) * 1000:.0f} ms each, brightest {img.max() if img is not None else '?'})")
    print("          Open the app with " + ("start.bat" if WINDOWS else "./start.sh")
          + " and press F8 in the game while the prompt shows.")
    print("          Send the two files it saves in app/screenshots.")
    return False


def main():
    if WINDOWS:
        import win32
        win32.dpi_aware()
        print("System:  ", f"Windows {platform.release()} {platform.machine()}, "
                           f"Python {platform.python_version()}")
    else:
        print("System:  ", platform.machine(), "Python", platform.python_version())
        print("Desktop: ", os.environ.get("XDG_CURRENT_DESKTOP", "?"), "on",
              os.environ.get("XDG_SESSION_TYPE", "?"))
    try:
        import inputs
        import screen
        found_windows = screen.windows()
    except OSError as err:
        print("Problem: ", err)
        return 1
    print("Input:   ", "ok" if inputs.available() else "the desktop refuses input")
    names = sorted({screen.window_class(w) for w in found_windows} - {""})
    print("Programs it can see:", ", ".join(names) or "none")
    if not any(screen.is_roblox(w) for w in found_windows):
        print("Roblox:   not found. " + ("Open Roblox and join the game, then run "
              "start.bat --check again." if WINDOWS else
              "On Wayland, close it and open it with ./start-roblox.sh"))
        return 1
    print("Roblox:   found. Click into the game now, you have 10 seconds.")
    end = time.time() + 10
    while time.time() < end:
        rect = screen.roblox_rect()
        if rect:
            print(f"Game:     {rect[2]}x{rect[3]}")
            if screen.needs_admin():
                print("Admin:    Roblox is running as administrator. Close it and open it "
                      "the normal way, or the app can't press keys in it.")
            took = time.perf_counter()
            black = screen.looks_black()
            took = (time.perf_counter() - took) * 1000
            print("Picture: ", "black, so it can't fish here" if black else f"ok ({took:.0f} ms)")
            return int(black or not lake(screen))
        time.sleep(.2)
    print("Game:     it never became the active window")
    return 1


if __name__ == "__main__":
    sys.exit(main())
