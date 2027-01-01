"""TSB Auto Fish for Linux. The window itself is in window.py."""
import ctypes
import os
import socket
import subprocess
import sys
import tkinter as tk
from tkinter import font, messagebox

sys.dont_write_bytecode = True       # leave no cache folder behind

import report
import window


class App(window.App):
    CLOSED = "If it is open, start it with ./start-roblox.sh (see READ ME)."

    def open_folder(self):
        try:
            subprocess.Popen(["xdg-open", report.FOLDER])
        except OSError:
            pass                         # no file manager set up


def load_fonts():
    """The two fonts in the fonts folder, for this app only: nothing gets installed."""
    try:
        fontconfig = ctypes.CDLL("libfontconfig.so.1")
        fontconfig.FcConfigAppFontAddDir.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
        fontconfig.FcConfigAppFontAddDir(None, os.fsencode(folder))
    except (OSError, AttributeError):
        pass                             # then it uses the system's font


def fonts(root):
    """{name in the settings: (normal, bold)} for those this system has."""
    have = set(font.families(root))
    usual = font.nametofont("TkDefaultFont").actual("family")
    choice = {"Round": ("Nunito", "Fredoka One")} if have.issuperset(("Nunito", "Fredoka One")) else {}
    choice["Plain"] = usual, usual
    return choice


def main():
    main.lock = socket.socket(socket.AF_UNIX)
    try:
        main.lock.bind("\0TSB-Auto-Fish")      # a name only, no file; free again when the app ends
        running = False
    except OSError:
        running = True
    load_fonts()
    root = tk.Tk(className="TSB-Auto-Fish")
    if running:
        root.withdraw()
        messagebox.showinfo("TSB Auto Fish", "It's already running.")
        return
    App(root, fonts(root))
    root.mainloop()


if __name__ == "__main__":
    main()
