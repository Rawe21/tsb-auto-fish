"""What the player chose in the settings, kept in settings.json next to the app."""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
# every setting with its possible values, the usual one first
CHOICES = {
    "colours": ("Ice", "Night", "Gingerbread", "Spruce"),
    "font": ("Round", "Plain", "Sharp"),
    "set camera": (False, True),
    "open presents": (True, False),
    "step back": (True, False),
    "anti afk": (False, True),
    "on top": (True, False),
    "sound": (True, False),
    "picture": (True, False),
    "stop after": (0, 30, 60, 120, 240),         # minutes, 0 = never
}


def load():
    """The saved settings. Anything missing or odd gets its usual value."""
    try:
        with open(PATH, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    return {name: saved[name] if saved.get(name) in values and type(saved[name]) is type(values[0])
            else values[0] for name, values in CHOICES.items()}


def save(chosen):
    try:
        with open(PATH, "w", encoding="utf-8") as f:
            json.dump(chosen, f, indent=1)
    except OSError:
        pass                             # a folder it can't write to: they last until it closes
