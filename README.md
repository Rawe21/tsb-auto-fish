# TSB Auto Fish

A small auto-fishing helper for **The Strongest Battlegrounds** (the frozen lake).
It reads pixels from the Roblox window and presses normal keys and mouse buttons to
fish. Works on Windows 10/11 and Linux (Sober / Nightcap).

**It is plain Python source. There is no `.exe` in this repo.** You can read every
file before running it, or have an AI check it for you (see
[Is it safe?](#is-it-safe)).

> Macros may be against the game's rules. Use it at your own risk.

---

## Windows: how to run it

1. Install Python 3 from <https://www.python.org/downloads/>.
   Tick **"Add python.exe to PATH"** and keep **"tcl/tk and IDLE"** ticked (it is on by default).
2. Download or clone this repo and extract the whole folder somewhere normal.
3. Double-click **`start.bat`**.
   - If `numpy` is missing, it does **not** install anything. It prints
     `py -3 -m pip install numpy` and waits. Run that line in Command Prompt yourself,
     then run `start.bat` again.
   - `start.bat` starts the app with `pythonw`, so no black console window stays open.
4. Open Roblox (the desktop app, normal windowed or borderless mode), join The Strongest
   Battlegrounds and walk to the frozen lake where the **Lake / Fish** prompt shows.
5. Click into Roblox, then press **Start** in the little window or press **F6** in the game.

You can also run it from a terminal without the `.bat`:

```bat
py -3 -m pip install numpy
py -3 app\fish_app.pyw
```

### While it fishes

- **F6** starts / pauses. **F8** saves a diagnostic screenshot. **F7** quits when running
  `python app\fish.py` without the window.
- Keep the small app window **at the side**, away from your character and the prompt.
  It warns you ("Move this window") if it covers the fishing area.
- Switching to another window pauses it automatically. It only acts while Roblox is the
  active window.
- Face the lake before you start. After each catch it can tap **W** to step back to the
  water if "Step back to the lake" is on.
- Use a normal third-person zoom from behind and above, not first person. Keep **shift
  lock off** so the "Open Present" button can be clicked.
- If a catch gives you a present, it clicks **Open Present** and never **Gift**. If another
  player stands right next to you and the prompt says Gift, it waits for them to move.
- If the prompt uses a font or language it doesn't know, it shows a little picture and asks
  **"Does this prompt say Lake?"** once, then remembers your answer.
- If something goes wrong, press **F8 in the game**. It saves a screenshot and a short text
  file in `app/screenshots/` and sends nothing anywhere.

### If it doesn't work

Open Command Prompt in the folder and run:

```bat
start.bat --check
```

It checks Python, tkinter, numpy, the Roblox window, whether the picture can be read and
whether it can see the lake prompt. It presses nothing and saves nothing. Send the output
(and the two F8 files, if you have them) to whoever is helping you.

Common fixes:

| Problem | Fix |
| --- | --- |
| "Python 3 was not found" | Install from python.org and tick "Add python.exe to PATH". |
| "tkinter is missing" | Re-run the Python installer and keep "tcl/tk and IDLE" ticked. |
| "needs numpy" | Run the `pip install numpy` line it prints, then run `start.bat` again. |
| "Windows blocks it" / keys do nothing | Roblox is running as administrator. Close it and open it normally. |
| Picture is black | Take Roblox out of full screen (use windowed or borderless). |
| It says "Walk up to the lake" | Walk closer until the Lake prompt shows, then click into Roblox. |
| It pauses when I click the app | That's on purpose. Click back into Roblox, or use F6. |

### Settings

The Settings page stores your choices in `app/settings.json`:

- **Colours** and **Font**
- **Set the camera for me** (off by default): zooms and angles the camera when you start.
- **Open my presents** (on by default)
- **Step back to the lake** (on by default): taps W after a catch if you got pushed back.
- **Anti-AFK** (off by default): taps Space after 14 minutes of idle waiting so Roblox
  doesn't kick you for being idle. It never presses E or Space during a cast or catch.
- **Sound when it needs me**
- **Stay above other windows**
- **Show the present** picture in the window
- **Stop by itself** after 30 minutes / 1 / 2 / 4 hours

---

## Is it safe?

You don't have to trust the download. The source is short and readable. Here is exactly
what it does and doesn't do:

**What it does**

- Reads pixels from the screen area of the Roblox window.
- Sends normal **E**, **W**, **Space**, mouse movement, left/right click and scroll wheel
  events using the official OS input API (Windows `SendInput`, Linux XTest), and only
  while Roblox is the active window.
- Saves local files only:
  - `app/settings.json` — the settings you change in the window
  - `app/lake_prompt.json` — only if you teach it an unrecognised prompt
  - `app/catches/log.csv` — your own catch history
  - `app/screenshots/fish_*.png` + `.txt` — only when **you** press F8, newest 10 kept
- The F8 picture covers the chat and player list, but player names above heads can still
  show, so look at a picture before sending it to anyone.

**What it does NOT do**

- No network code. No `requests`, `urllib`, `http.client`, webhooks, telemetry, analytics
  or auto-updates. On Windows it doesn't use sockets at all.
  (The Linux entry point `app/fish_app.py` uses a local Unix-domain socket name only as a
  "don't run twice" lock, and `subprocess` only to open the screenshots folder. Neither
  connects to anything. The Windows entry point uses a Windows mutex instead.)
- No `eval`, `exec`, `compile`, `pickle`, `marshal`, or obfuscated/base64-executed code.
  (The base64 strings in `app/prompt.py` are just tiny greyscale pictures of the words
  "Lake", "Fish", "Cast" and "Gift" used to recognise the prompt.)
- Does not read or write Roblox's memory, inject DLLs/code, hook Roblox, read its files,
  or touch cookies, passwords, tokens or browser data.
- Does not download or install anything, and `start.bat` never installs packages by itself.
- Does not bundle an `.exe` or any compiled program. Everything is `.py` text, two fonts
  (SIL Open Font License, see `app/fonts/OFL.txt`) and one `gift.png` picture.

### Check it with your own AI

Upload the folder (or paste the files) into ChatGPT / Claude / whatever you trust and ask:

> Read every file in this folder. I was told it is a Roblox auto-fishing macro with no
> network access. Please check: (1) does anything send data over the network, make HTTP
> requests, use webhooks or contact a server? (2) does anything execute obfuscated code,
> use eval/exec, or hide what it does? (3) does it read credentials, browser data, cookies
> or tokens, or touch another process's memory? (4) list every file it writes and every
> external program/API it calls. (5) Is `start.bat` safe to run? Tell me if anything looks
> suspicious.

A quick search you can run yourself in the folder:

```bat
findstr /s /i /n "socket urllib request http eval exec subprocess powershell curl wget" app\*.py
```

The only matches should be four lines at the top of `app\fish_app.py`, the Linux-only
entry point that is not used on Windows (a local single-instance lock and opening the
screenshots folder). On Windows the code that runs is `app\fish_app.pyw` → `window.py` →
`fish.py`, `screen.py`, `inputs.py`, `win32.py`.

---

## Linux (Sober / Nightcap)

1. Extract the folder, open a terminal in it.
2. Run `./start.sh`. If something is missing it prints the install line; it installs nothing.
3. On a Wayland desktop, close Sober/Nightcap completely and start Roblox with
   `./start-roblox.sh` (find the app itself, or pass the Nightcap AppImage path). On X11,
   open Roblox as usual.
4. Stand at the lake, press Start or F6.
5. If it can't see Roblox, run `./start.sh --check`.

Linux needs `python3`, `python3-tk`, `python3-numpy` and `libXtst` (the `start.sh` message
gives the exact command for Ubuntu/Debian, Fedora and Arch).

---

## For the curious: what the files do

| File | Job |
| --- | --- |
| `start.bat` / `start.sh` | Check Python/tkinter/numpy and start the app. Install nothing. |
| `app/fish_app.pyw` | Windows entry point: no console, loads fonts privately, single-instance mutex, title bar colour. |
| `app/fish_app.py` | Linux entry point. |
| `app/win32.py` | Windows ctypes bindings: window lookup, GDI capture, `SendInput`, admin check. |
| `app/x11.py` | Linux ctypes bindings: Xlib and XTest. |
| `app/screen.py` | Finds the Roblox window, captures pixels, checks black/focus. |
| `app/inputs.py` | Sends E/W/Space/mouse events and reads F6/F7/F8. |
| `app/window.py` | The little app window, pages and settings. |
| `app/fish.py` | The fishing state machine (cast, wait for bite, reel, step back, log). |
| `app/prompt.py` | Recognises the Lake / Fish / Cast / Gift prompt. |
| `app/bite.py` | Recognises the red "!" bite marker. |
| `app/minigame.py` | Reads the fish bar and holds/releases the mouse to follow it. |
| `app/prize.py`, `app/present.py`, `app/camera.py` | Gingerbread counter OCR, "Open Present" button, optional camera setup. |
| `app/report.py`, `app/shapes.py`, `app/settings.py`, `app/check.py` | F8 screenshots, drawing, saved settings, self-check. |
| `app/catches/log.csv`, `app/screenshots/` | Created at runtime; git-ignored. |

Tests use only the Python standard library (`numpy` too):

```sh
python3 -m unittest discover -s tests -v      # Linux
py -3 -m unittest discover -s tests -v        # Windows (X11-only input tests skip)
```

They cover the bite detector, prompt/prize maths, camera calibration, anti-AFK, input
keycode handling, frame pacing and physics persistence.
