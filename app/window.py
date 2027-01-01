"""The app's window: what it is doing, what it caught, and one button."""
import collections
import os
import queue
import threading
import time
import tkinter as tk

import fish
import inputs
import prize
import prompt
import report
import screen
import settings
import shapes

class Colours:
    """One set of colours. rest / fishing / alert are the block at the top."""

    def __init__(self, body, ink, quiet, rest, on_rest, fishing, main):
        self.body, self.ink, self.quiet, self.main = body, ink, quiet, main
        self.rest, self.fishing = (rest, on_rest), (fishing, "#ffffff")
        self.alert = "#f0bd6b", "#33220d"        # it needs you: the same in every set
        self.stop, self.good, self.on_main = "#b23a30", "#2f7a5c", "#ffffff"


COLOURS = {
    "Ice": Colours("#f6f9f9", "#12303b", "#55707a", "#cfe3ea", "#12303b", "#1f5768", "#1f5768"),
    "Night": Colours("#1a2830", "#ecf3f5", "#9db2bb", "#263a45", "#ecf3f5", "#2c7487", "#2c7487"),
    "Gingerbread": Colours("#fdf9f4", "#3a2115", "#7d6252", "#ecd0aa", "#3a2115", "#7a4526", "#7a4526"),
    "Spruce": Colours("#f5f9f6", "#133025", "#547064", "#cbe0d3", "#133025", "#245a43", "#245a43")}
WIDTH, HEIGHT, LEFT = 280, 306, 18
RIGHT = WIDTH - LEFT
PAUSED = "Paused"
WAIT_WORDS = {0: "Never", 30: "30 minutes", 60: "1 hour", 120: "2 hours", 240: "4 hours"}
TOGGLES = (("set camera", "Set the camera for me"), ("open presents", "Open my presents"),
           ("step back", "Step back to the lake"), ("anti afk", "Anti-AFK"),
           ("sound", "Sound when it needs me"), ("on top", "Stay above other windows"),
           ("picture", "Show the present"))
# what the macro says -> headline, line under it, does it need you?
MEANS = {
    "Setting the camera": ("Setting the camera", "Leave the mouse alone.", False),
    "Looking for the lake's prompt": ("Looking for the lake", "Stand where the Lake prompt shows.", False),
    "Casting": ("Casting", "", False),
    "Waiting for a bite": ("Waiting for a bite", "", False),
    "A bite!": ("A bite!", "", False),
    "Following the fish": ("Reeling it in", "", False),
    "Cast was interrupted": ("Cast interrupted", "Trying again.", False),
    "No bite seen": ("No bite", "Casting again.", False),
    "Line still out. Waiting for a late bite.": ("Waiting for a bite", "Still watching your line.", False),
    "Stepping back to the lake": ("Back to the lake", "Stepping forward.", False),
    "Not at the lake. Walk back and it carries on.":
        ("Away from the lake", "Walk back and it carries on.", True),
    "Can't see the lake's prompt. Stand where it shows.":
        ("Can't see the prompt", "Stand where the Lake prompt shows.", True),
    "Got a present! Opening it": ("You got a present", "Opening it.", False),
    "Present opened": ("Present opened", "", False),
    "The present didn't open. Fishing on.": ("The present didn't open", "Fishing on.", False),
    "Someone is next to you. Waiting until they move.":
        ("Someone's close by", "Waiting, so your present stays yours.", False),
    "Anti-AFK nudge": ("Staying active", "Sent anti-AFK nudge.", False),
    PAUSED: ("Paused", "Click into Roblox to carry on.", True),
}


def meaning(message):
    if message in MEANS:
        return MEANS[message]
    if message.startswith("Bite #"):
        result = message.split(": ", 1)[1]
        return {"caught": ("Caught it", "", False), "lost": ("It got away", "Casting again.", False)}.get(
            result, ("No fish bar came up", "Casting again.", False))
    if message.startswith("Caught: "):
        return "Caught it", message[8:], False
    if message.startswith("Stopped by an error: "):
        return "Stopped", message[21:22].upper() + message[22:], True
    return message, "", False


class AppFisher(fish.Fisher):
    """The macro, run on a worker thread and controlled by the window."""

    def __init__(self):
        super().__init__()
        self.running = threading.Event()
        self.closing = threading.Event()
        self.messages = queue.Queue()
        self.sees_prompt = self.knows_prompt = False
        self.view = self.counter = None        # the game's size, the last gingerbread count read
        self.idle_since = time.monotonic()

    def say(self, message):
        self.messages.put(message)

    def check(self):
        if self.closing.is_set():
            raise fish.Quit
        if not self.running.is_set():
            raise fish.Stopped("stopped")
        rect = screen.roblox_rect()
        if rect is None:
            raise fish.Stopped("no focus")
        return rect

    def prompt(self):
        self.sees_prompt = here = super().prompt()
        self.knows_prompt = self.knows_prompt or here
        return here

    def watch_money(self):
        super().watch_money()
        if self.money is not None:
            self.counter = self.money

    def look(self):
        """While stopped: check now and then what it can see, so problems show before you start."""
        rect = screen.roblox_rect()
        if rect is None:
            return
        x, y, w, h = rect
        self.view = w, h
        left, top, aw, ah = prompt.area(w, h)
        self.sees_prompt = prompt.find(screen.grab(x + left, y + top, aw, ah))[0]
        self.knows_prompt = self.knows_prompt or self.sees_prompt
        rows, cols = prize.part(w, h)
        number = prize.read_counter(screen.grab(
            x + cols.start, y + rows.start, cols.stop - cols.start, rows.stop - rows.start), h)
        if number is not None:
            self.counter = number

    def work(self):
        waiting, next_look = False, 0
        while not self.closing.is_set():
            if not self.running.is_set():
                waiting = False
                if time.monotonic() >= next_look:
                    try:
                        self.look()
                    except OSError:
                        pass             # it says so when you press Start
                    fresh = time.monotonic() - self.idle_since < 60 and not self.sees_prompt
                    next_look = time.monotonic() + (.7 if fresh else 3)
            elif screen.roblox_rect() is None:
                if not waiting:
                    self.say(PAUSED)
                waiting = True
            else:
                waiting = False
                try:
                    time.sleep(0.4)      # let the game window settle after switching
                    self.view = (screen.roblox_rect() or (0, 0, 0, 0))[2:]
                    if screen.looks_black():
                        raise OSError("the game's picture is black. "
                                      "Take Roblox out of full screen.")
                    self.fish()
                except fish.Stopped:
                    pass
                except fish.Quit:
                    return
                except Exception as err:
                    self.running.clear()
                    self.say(f"Stopped by an error: {err}")
                self.idle_since = time.monotonic()
            time.sleep(fish.POLL)


class App:
    CLOSED = "Join the game, then come back here."      # under "Open Roblox first"

    def __init__(self, root, fonts):
        """fonts: {name in the settings: (normal, bold)}. Names the system lacks are left out."""
        self.root, self.fisher, self.families = root, AppFisher(), fonts
        self.set = settings.load()
        if self.set["font"] not in fonts:
            self.set["font"] = next(iter(fonts))
        self.start_key, self.shot_key = inputs.Hotkey(inputs.VK_F6), inputs.Hotkey(inputs.VK_F8)
        self.log = collections.deque(maxlen=60)
        self.said = self.note = None         # the macro's last words, a passing note at the bottom
        self.trouble = None                  # why it stopped or can't start
        self.started = 0                     # when Start was pressed
        self.alerted = False
        self.shot = queue.Queue()
        self.asking = None                   # the prompt you are being asked about
        self.quiet_until = 0
        self.page, self.which, self.sure = "main", 0, False
        self.k = k = min(max(root.winfo_fpixels("1i") / 96, 1), 3)

        root.title("TSB Auto Fish")
        root.resizable(False, False)
        self.icon = tk.PhotoImage(data=shapes.icon(64, "#1f5768", "#f6f9f9"))
        root.iconphoto(True, self.icon)
        self.c = tk.Canvas(root, width=round(WIDTH * k), height=round(HEIGHT * k),
                           highlightthickness=0, bd=0)
        self.c.pack()
        self.apply()
        self.build()

        root.update_idletasks()
        # left edge, low down: clear of the "!", the chat and the click position
        high = root.winfo_screenheight()
        root.geometry(f"+24+{max(0, min(int(high * .62), high - round((HEIGHT + 90) * k)))}")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.worker = threading.Thread(target=self.fisher.work, daemon=True)
        self.worker.start()
        self.tick()

    # -- small helpers ---------------------------------------------------------
    def at(self, *places):
        return [round(place * self.k) for place in places]

    @staticmethod
    def picture(png):
        return tk.PhotoImage(data=png)

    def text(self, x, y, font, words="", anchor="w", colour=None, tags=(), wrap=0):
        return self.c.create_text(*self.at(x, y), font=self.fonts[font], anchor=anchor, text=words,
                                  fill=colour or self.now.ink, tags=tags, width=round(wrap * self.k))

    def image(self, x, y, picture, anchor="w", tags=()):
        return self.c.create_image(*self.at(x, y), anchor=anchor, image=self.pictures[picture], tags=tags)

    def press(self, tag, does):
        self.c.tag_bind(tag, "<ButtonRelease-1>", lambda event: does())
        self.c.tag_bind(tag, "<Enter>", lambda event: self.c.config(cursor="hand2"))
        self.c.tag_bind(tag, "<Leave>", lambda event: self.c.config(cursor=""))

    def link(self, x, y, words, does, anchor="w", tag=None):
        tag = tag or "link " + words
        self.press(tag.replace(" ", "_"), does)
        return self.text(x, y, "small", words, anchor, self.now.quiet, tag.replace(" ", "_"))

    def show(self, item, **what):
        """Change an item only if it really changes: this runs 20 times a second."""
        if self.shown.get(item) != what:
            self.shown[item] = what
            self.c.itemconfig(item, **what)
            return True
        return False

    def words_shown(self):
        """Everything the window says, for tests."""
        words = {name: self.c.itemcget(getattr(self, name), "text")
                 for name in ("head", "detail", "caught", "bites", "earned", "unit", "words", "foot")
                 } if self.page == "main" else {}
        words["all"] = [self.c.itemcget(i, "text") for i in self.c.find_all()
                        if self.c.type(i) == "text" and self.c.itemcget(i, "state") != "hidden"]
        return words

    # -- the pages ---------------------------------------------------------------
    def apply(self):
        """Put the settings to work."""
        self.fisher.opens, self.fisher.steps = self.set["open presents"], self.set["step back"]
        self.fisher.sets_camera = self.set["set camera"]
        self.fisher.anti_afk = self.set["anti afk"]
        self.root.attributes("-topmost", self.set["on top"])

    def build(self, page=None):
        """Draw a page from scratch, in the chosen colours and font."""
        if page:
            self.page = page
        k, now = self.k, COLOURS[self.set["colours"]]
        self.now, self.shown = now, {}
        normal, bold = self.families[self.set["font"]]
        px = lambda size: -round(size * k)
        self.fonts = {"head": (bold, px(23)), "text": (normal, px(14)), "number": (bold, px(23)),
                      "button": (bold, px(17)), "small": (normal, px(13))}
        self.c.delete("all")
        self.c.config(bg=now.body, cursor="")
        self.pictures = {}
        {"main": self.main_page, "settings": self.settings_page, "shots": self.shots_page}[self.page]()
        self.colour_title_bar(now)
        self.draw()

    def colour_title_bar(self, now):
        """Only Windows 11 can, see fish_app.pyw."""

    def main_page(self):
        k, now = self.k, self.now
        wide = WIDTH - 2 * LEFT
        for name, png in (("start", shapes.button(k, wide, 46, now.main, now.body, 9)),
                          ("stop", shapes.button(k, wide, 46, now.stop, now.body, 9)),
                          ("yes", shapes.button(k, 116, 30, now.good, now.body, 7)),
                          ("no", shapes.button(k, 116, 30, now.quiet, now.body, 7)),
                          (True, shapes.light(k, True, now.good, now.body)),
                          (False, shapes.light(k, False, now.quiet, now.body))):
            self.pictures[name] = self.picture(png)
        self.block = self.c.create_rectangle(0, 0, *self.at(WIDTH, 92), width=0)
        self.round = self.c.create_rectangle(0, 0, 0, 0, width=0, fill="#ffffff")   # how full the catch is
        if self.set["picture"]:
            self.pictures["gift"] = self.picture(shapes.gift(k, 112, .5))
            self.image(WIDTH - 8, 118, "gift", "e")
        self.head = self.text(LEFT, 13, "head", anchor="nw")
        self.detail = self.text(LEFT, 44, "text", anchor="nw", wrap=wide)

        self.caught = self.text(LEFT, 132, "number", anchor="sw", tags="stats")
        self.bites = self.text(0, 129.5, "text", anchor="sw", colour=now.quiet, tags="stats")
        self.earned = self.text(LEFT, 160, "number", anchor="sw", tags="stats")
        self.unit = self.text(0, 157.5, "text", anchor="sw", colour=now.quiet, tags="stats")
        self.lights = []
        for x, name in ((LEFT, "Game"), (98, "Prompt"), (186, "Counter")):
            self.lights.append(self.image(x, 181, False, tags="stats"))
            self.text(x + 19, 181, "small", name, colour=now.quiet, tags="stats")

        self.text(LEFT, 101, "text", "Does this prompt say Lake?", "nw", tags="ask")
        self.sample = self.c.create_image(*self.at(LEFT, 139), anchor="w", tags="ask")
        for x, name, words, does in ((LEFT, "yes", "Yes, it does", self.teach),
                                     (RIGHT - 116, "no", "No, it doesn't", self.not_that)):
            self.image(x, 176, name, tags=("ask", name))
            self.text(x + 58, 176, "small", words, "center", "#ffffff" if name == "yes" else now.body,
                      ("ask", name))
            self.press(name, does)
        self.c.itemconfig("ask", state="hidden")
        if self.asking is not None:
            self.show_sample()

        self.button = self.image(LEFT, 214, "start", "nw", "go")
        self.words = self.text(LEFT + 17, 237, "button", colour=now.on_main, tags="go")
        self.text(RIGHT - 17, 237, "button", "F6", "e", now.on_main, "go")
        self.press("go", self.toggle)
        self.foot = self.link(LEFT, 288, "", lambda: self.build("shots"), tag="foot")
        self.link(RIGHT, 288, "Settings", lambda: self.build("settings"), "e")

    def top(self, title):
        self.text(LEFT, 13, "head", title, "nw")
        self.link(RIGHT, 28, "Back", lambda: self.build("main"), "e")

    def settings_page(self):
        k, now = self.k, self.now
        for on in (True, False):
            self.pictures[on] = self.picture(shapes.switch(
                k, on, now.good if on else now.quiet, now.body))
        self.top("Settings")
        y = 63
        self.text(LEFT, y, "text", "Colours")
        for i, (name, look) in enumerate(COLOURS.items()):
            self.pictures[name] = self.picture(shapes.swatch(
                k, look.main if name != "Night" else "#0f181d", look.rest[0], name == self.set["colours"],
                now.ink, now.body))
            tag = "colour" + name
            self.image(RIGHT - 24 * (len(COLOURS) - i) + 4, y, name, tags=tag)
            self.press(tag, lambda name=name: self.choose("colours", name))
        y += 25
        self.text(LEFT, y, "text", "Font")
        self.link(RIGHT, y, self.set["font"], lambda: self.next("font", tuple(self.families)), "e", "font")
        for name, words in TOGGLES:
            y += 22
            tag = name.replace(" ", "_")
            self.text(LEFT, y, "text", words, tags=tag)
            self.image(RIGHT, y, self.set[name], "e", tag)
            self.press(tag, lambda name=name: self.choose(name, not self.set[name]))
        y += 22
        self.text(LEFT, y, "text", "Stop by itself")
        self.link(RIGHT, y, WAIT_WORDS[self.set["stop after"]],
                  lambda: self.next("stop after", settings.CHOICES["stop after"]), "e", "stop")
        if prompt.taught():
            self.link(LEFT, 288, "Forget the prompt I taught it", self.unteach)

    def shots_page(self):
        now = self.now
        self.top("Screenshots")
        self.text(LEFT, 47, "small", "Only of the Roblox window, only on F8.\n"
                                     "They stay on this PC.", "nw", now.quiet)
        found = report.shots()
        self.which = max(0, min(self.which, len(found) - 1))
        if not found:
            self.text(LEFT, 112, "text", "None yet. Press F8 in the game to take one, for "
                                         "example when something goes wrong.", "nw", wrap=WIDTH - 2 * LEFT)
            return
        path = found[self.which]
        try:
            self.pictures["shot"] = self.picture(report.small(path, *self.at(WIDTH - 2 * LEFT, 136)))
            self.image(WIDTH / 2, 156, "shot", "center")
        except (OSError, ValueError):
            self.text(WIDTH / 2, 156, "text", "This picture can't be opened.", "center")
        taken = time.strftime("%d/%m  %H:%M", time.localtime(os.path.getmtime(path)))
        self.text(WIDTH / 2, 260, "small", f"{taken}   ({self.which + 1} of {len(found)})",
                  "center", now.quiet)
        if self.which + 1 < len(found):
            self.link(LEFT, 260, "Older", lambda: self.turn(1))
        if self.which:
            self.link(RIGHT, 260, "Newer", lambda: self.turn(-1), "e")
        self.link(LEFT, 288, "Open folder", self.open_folder)
        self.link(RIGHT, 288, f"Really delete {len(found)}?" if self.sure else "Delete all",
                  self.delete_shots, "e")

    def choose(self, name, value):
        self.set[name] = value
        settings.save(self.set)
        self.apply()
        self.build()

    def next(self, name, values):
        self.choose(name, values[(values.index(self.set[name]) + 1) % len(values)])

    def turn(self, by):
        self.which, self.sure = self.which + by, False
        self.build()

    def open_folder(self):
        os.startfile(report.FOLDER)

    def delete_shots(self):
        if self.sure:
            report.delete(report.shots())
        self.sure = not self.sure
        self.build()

    # -- start and stop ----------------------------------------------------------
    def toggle(self):
        fisher = self.fisher
        if fisher.running.is_set():
            fisher.running.clear()
            self.said = self.trouble = None
        elif not screen.focus_roblox():
            self.trouble = "Open Roblox first", self.CLOSED, True
        elif screen.needs_admin():
            self.trouble = ("Windows blocks it", "Roblox runs as administrator. Close it and "
                                                 "open it the normal way.", True)
        else:
            self.trouble, self.said = None, ("Starting", "", False)
            self.started = time.monotonic()
            fisher.camera_set = False
            fisher.running.set()

    def in_the_way(self):
        rect = screen.roblox_rect()
        if rect is None:
            return False
        x, y, w, h = rect
        left, top = self.root.winfo_rootx(), self.root.winfo_rooty()
        return (left < x + w * .56 and left + self.root.winfo_width() > x + w * .34
                and top < y + h * .86 and top + self.root.winfo_height() > y + h * .1)

    # -- a prompt in a font or language it can't read ------------------------------
    def teach(self):
        try:
            prompt.teach(self.asking)
        except OSError:
            pass                         # a folder it can't write to: known until it closes
        self.asking, self.note = None, ("Got it, it knows your prompt", time.monotonic() + 8)

    def not_that(self):
        self.asking, self.quiet_until = None, time.monotonic() + 60

    def unteach(self):
        prompt.unteach()
        self.fisher.knows_prompt = False
        self.build()

    def ask(self):
        """Offer to learn a prompt that is there but can't be read."""
        if self.fisher.knows_prompt:
            self.asking = None
        elif self.asking is None and time.monotonic() > self.quiet_until:
            self.asking = prompt.unknown()
            if self.asking is not None and self.page == "main":
                self.show_sample()

    def show_sample(self):
        by = max(2, round(1.6 * self.k))
        grey = self.asking.clip(0, 255).astype("uint8").repeat(by, 0).repeat(by, 1)
        self.pictures["sample"] = self.picture(report.png(grey))
        self.c.itemconfig(self.sample, image=self.pictures["sample"])

    # -- screenshots ---------------------------------------------------------------
    def take_shot(self):
        lines = self.about()

        def work():
            try:
                img = screen.picture()
                if img is None:
                    self.shot.put("Open Roblox first, then F8")
                    return
                report.save(img, lines + [f"Picture: {img.shape[1]}x{img.shape[0]}, average colour "
                                          f"{img[::8, ::8].reshape(-1, 3).mean(0).round().astype(int).tolist()}"])
                self.shot.put("Screenshot saved")
            except Exception as err:
                self.shot.put(f"No screenshot: {err}")
        threading.Thread(target=work, daemon=True).start()

    def about(self):
        """The text that goes with a screenshot. Nothing personal in it."""
        fisher, size = self.fisher, prompt.size()
        seen = ("found" if fisher.knows_prompt else
                "there, but it can't read it" if prompt.unknown() is not None else "not found")
        bar = fisher.bar
        lines = [f"TSB Auto Fish {report.VERSION}"]
        lines += [f"{name}: {value}" for name, value in screen.about()]
        lines += [f"Prompt: {seen}" + (f", size x{size:.2f}" if size else "")
                  + (", taught by the player" if prompt.taught() else ""),
                  f"Counter: {'not read' if fisher.counter is None else fisher.counter}",
                  f"Fishing: {'yes' if fisher.running.is_set() else 'no'}, bites {fisher.clicks}, "
                  f"caught {fisher.caught}, gingerbread +{fisher.earned}, eased {fisher.ease}",
                  "Fish bar: not showing" if bar is None else
                  f"Fish bar: at {tuple(map(int, bar.box))}, zone {bar.zone}, fish {bar.fish}",
                  "", "What it said last:"]
        return lines + list(self.log)

    # -- keeping the window up to date --------------------------------------------
    def status(self):
        """(headline, line under it, does it need you?)"""
        fisher = self.fisher
        if fisher.running.is_set():
            if self.in_the_way():
                return "Move this window", "It covers the fishing area. Put it at the side.", True
            return self.said or ("Starting", "", False)
        if self.trouble:
            return self.trouble
        if fisher.view is None:
            return "Ready when you are", "Click into Roblox at the lake.", False
        if fisher.sees_prompt:
            return "Ready to fish", "Press Start, or F6 in the game.", False
        return "Walk up to the lake", "Stop where the Lake prompt shows.", False

    def tick(self):
        if self.start_key.pressed():
            self.toggle()
        if self.shot_key.pressed():
            self.take_shot()
        fisher = self.fisher
        while not fisher.messages.empty():
            message = fisher.messages.get()
            self.log.append(f"{time.strftime('%H:%M:%S')}  {message}")
            if message.startswith("Stopped by"):
                self.trouble = meaning(message)
            else:
                self.said = meaning(message)
        limit = self.set["stop after"]
        if limit and fisher.running.is_set() and time.monotonic() - self.started > limit * 60 \
                and fisher.bar is None:                  # not in the middle of a catch
            fisher.running.clear()
            self.trouble = "Time's up", f"It stopped after {WAIT_WORDS[limit]}, as you asked.", True
        while not self.shot.empty():
            self.note = self.shot.get(), time.monotonic() + 12
            if self.page == "shots":
                self.which = 0
                self.build()
        if self.note and time.monotonic() > self.note[1]:
            self.note = None
        self.ask()
        head, _, needs_you = self.status()
        if needs_you and not self.alerted and self.set["sound"] and head not in (
                "Paused", "Open Roblox first", "Move this window"):
            self.root.bell()
        self.alerted = needs_you
        self.draw()
        self.root.after(50, self.tick)

    def draw(self):
        if self.page != "main":
            return
        fisher, running = self.fisher, self.fisher.running.is_set()
        head, detail, needs_you = self.status()
        now = self.now
        ground, ink = now.alert if needs_you else now.fishing if running else now.rest
        self.show(self.block, fill=ground)
        self.show(self.head, text=head, fill=ink)
        self.show(self.detail, text=detail, fill=ink)
        bar = fisher.bar
        width = round(WIDTH * self.k * bar.progress) if bar is not None else 0
        if self.shown.get("round") != width:
            self.shown["round"] = width
            self.c.coords(self.round, 0, *self.at(88), width, *self.at(92))

        for number, words, value, label in (
                (self.caught, self.bites, fisher.caught,
                 f"caught of {fisher.clicks} bite{'' if fisher.clicks == 1 else 's'}"),
                (self.earned, self.unit, f"+{fisher.earned}", "gingerbread")):
            changed = self.show(number, text=str(value))
            if self.show(words, text=label) or changed:
                self.c.coords(words, self.c.bbox(number)[2] + self.at(6)[0], self.c.coords(words)[1])
        for item, on in zip(self.lights, (fisher.view is not None, fisher.knows_prompt,
                                          fisher.counter is not None)):
            self.show(item, image=self.pictures[on])
        asking = self.asking is not None
        if self.shown.get("asking") != asking:
            self.shown["asking"] = asking
            self.c.itemconfig("ask", state="normal" if asking else "hidden")
            self.c.itemconfig("stats", state="hidden" if asking else "normal")

        self.show(self.button, image=self.pictures["stop" if running else "start"])
        self.show(self.words, text="Stop fishing" if running else "Start fishing")
        self.show(self.foot, text=self.note[0] if self.note else "Screenshots (F8)")

    def close(self):
        self.fisher.closing.set()
        self.worker.join(2)          # lets it release E if it is mid-cast
        self.root.destroy()
