"""TSB Auto Fish for Windows. The window itself is in window.py.

Started by start.bat with pythonw, so there is no black console window.
"""
import os
import sys

sys.dont_write_bytecode = True       # leave no cache folder behind

import win32
win32.dpi_aware()                    # real pixels on scaled displays

import tkinter as tk
from tkinter import font, messagebox

import window

_loaded_fonts = []
_mutex = None                        # kept alive until the program ends


class App(window.App):
    def colour_title_bar(self, now):
        """Tint the title bar to match the chosen colours, where Windows allows it."""
        try:
            hwnd = win32.top_level_hwnd(self.root)
            r, g, b = (int(now.body[i:i + 2], 16) for i in (1, 3, 5))
            dark = .299 * r + .587 * g + .114 * b < 128
            colourref = r | (g << 8) | (b << 16)
            textref = 0x00FFFFFF if dark else 0x000000
            win32.title_bar_colour(hwnd, dark, colourref, textref)
        except Exception:
            pass                         # older Windows: the normal title bar is fine


def load_fonts():
    """The two fonts in the fonts folder, for this app only: nothing gets installed."""
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    for name in ("Nunito-Regular.ttf", "FredokaOne-Regular.ttf"):
        path = os.path.join(folder, name)
        if win32.add_private_font(path):
            _loaded_fonts.append(path)


def fonts(root):
    """{name in the settings: (normal, bold)} for those this system has."""
    have = set(font.families(root))
    usual = font.nametofont("TkDefaultFont").actual("family")
    choice = {"Round": ("Nunito", "Fredoka One")} if have.issuperset(("Nunito", "Fredoka One")) else {}
    choice["Plain"] = usual, usual
    return choice


def main():
    global _mutex
    running, _mutex = win32.already_running()
    load_fonts()
    root = tk.Tk(className="TSB-Auto-Fish")
    try:
        if running:
            root.withdraw()
            messagebox.showinfo("TSB Auto Fish", "It's already running.")
            return
        App(root, fonts(root))
        root.mainloop()
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass
        for path in _loaded_fonts:
            win32.remove_private_font(path)


if __name__ == "__main__":
    main()
