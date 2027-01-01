r"""Auto-fishing macro for The Strongest Battlegrounds (frozen lake).

Stand at the lake so the "Fish" prompt shows, then:
    F6  start / pause
    F7  quit

Only acts while Roblox is the active window. Reads the screen and sends normal
key presses and clicks; it does not touch the Roblox process. No pictures are
saved: the only file it writes is a small text log of the prizes, catches/log.csv.

    python fish.py            run the macro without the app window (fish_app.py / .pyw)
    python fish.py --watch    only report when it sees the "!", send nothing
"""
import math
import os
import sys
import time

import bite
import camera
import inputs
import minigame
import present
import prize
import prompt
import screen

# ---- settings -------------------------------------------------------------
PROMPT_DELAY = 1.5    # seconds to wait after the Lake/Fish prompt appears before holding E
E_HOLD = 0.9          # seconds to hold E (the ring takes about 0.5 s to fill)
CAST_SETTLE = 1.5     # ignore the screen this long after casting
BITE_TIMEOUT = 55     # TSB bites can take up to ~45-60s; don't abandon casts early
LATE_BITE_LIMIT = 30  # extra passive line-watch window before declaring away from lake
BAR_APPEARS = 3.0     # after the click, wait this long for the fish bar
BAR_GONE = 0.5        # bar missing this long -> the round is over
BAR_BACK = 2.5        # but if it went away half way, it may still come back this long
ROUND_LIMIT = 60      # never play one round longer than this
BEFORE_RECAST = 0.8   # brief bar-close pause before watching for the prompt to reappear
FIRST_LOOK = 6        # after Start: no lake prompt for this long -> you aren't at the lake
LOST_AFTER = 5        # the same after a cast without a bite: the line may still be out
AFTER_ROUND = 3.0     # give the prompt time to reappear after a catch before stepping forward
STEP_EVERY = 0.5      # then tap W this often until the prompt is back
STEP_HOLD = 0.1       # how long each tap is
STEPS = 20            # after this many taps you were knocked far away: wait for you instead
PRESENT_EVERY = .3    # look for the "Open Present" button this often
PRESENT_GONE = 1.2     # the button closes within this long after a click that worked
PRESENT_RETRY = 20     # couldn't open it: fish on and try again after this long
ANTI_AFK_EVERY = 14 * 60   # seconds of idle waiting before a harmless jump nudge
PLAY_INTERVAL = 1 / 60     # cap minigame polling to ~60 Hz to cut screen-capture load
POLL = 0.03
# ---------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
CATCH_DIR = os.path.join(HERE, "catches")
LOG = os.path.join(CATCH_DIR, "log.csv")


class Quit(Exception):
    pass


class Stopped(Exception):
    """Paused by hotkey, or Roblox is no longer the active window."""


def outcome(trace):
    """Progress just before the bar went away: nearly full = caught, nearly empty = lost."""
    final = max((row[4] for row in trace[-10:] if row[4] is not None), default=0)
    return "caught" if final >= .6 else "lost"


def frame_sleep(loop_start, now, interval=PLAY_INTERVAL):
    """Remaining frame budget to sleep, never negative."""
    return max(0.0, interval - (now - loop_start))


def blend_physics(current, learned, weight=0.5):
    """Smoothly blend learned (rise, fall, delay) into current values, clamped to safe bounds."""
    defaults = (minigame.RISE, minigame.FALL, minigame.DELAY)
    bounds = ((0.5, 20.0), (0.5, 20.0), (0.01, 0.30))
    out = []
    for cur, new, default, (lo, hi) in zip(current, learned, defaults, bounds):
        base = cur if math.isfinite(cur) else default
        val = base + weight * (new - base) if math.isfinite(new) else base
        out.append(min(max(val, lo), hi))
    return tuple(out)


class Fisher:
    def __init__(self):
        self.start_key = inputs.Hotkey(inputs.VK_F6)
        self.quit_key = inputs.Hotkey(inputs.VK_F7)
        self.clicks = self.caught = 0
        self.money = self.last_read = None      # the gingerbread counter
        self.earned = self.banked = 0           # won so far, and without the last catch
        self.catch = None              # a round whose prize isn't known yet
        self.other_prompt = False      # some other E prompt is showing
        self.gift = False              # it is the one that gives your present to another player
        self.opens = self.steps = True         # open presents, tap W back to the lake
        self.sets_camera = False
        self.anti_afk = False
        self.last_activity = time.monotonic()
        self.camera_set = False        # once per Start, not after every pause
        self.tall = None               # the fish bar's height in the last round, and the game's
        self.next_present = 0          # when to look for a present again
        self.told_near = 0
        self.ease = 0                  # how much weaker the "!" may be, see bite.py
        self.bar = None                # the fish bar as last seen, while playing
        self.physics = (minigame.RISE, minigame.FALL, minigame.DELAY)

    def say(self, message):
        print(f"{time.strftime('%H:%M:%S')}  {message}")

    def check(self):
        if self.quit_key.pressed():
            raise Quit
        if self.start_key.pressed():
            raise Stopped("paused")
        rect = screen.roblox_rect()
        if rect is None:
            raise Stopped("Roblox is not the active window")
        return rect

    def wait(self, seconds):
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            self.check()
            time.sleep(POLL)

    def _mark_activity(self):
        self.last_activity = time.monotonic()

    def maybe_anti_afk(self, now=None):
        """Send a harmless Space jump if idle-waiting long enough to risk Roblox's 20m kick."""
        if not self.anti_afk or self.bar is not None:
            return False
        now = time.monotonic() if now is None else now
        if now - self.last_activity < ANTI_AFK_EVERY:
            return False
        self.check()
        inputs.tap_space()
        self.last_activity = now
        self.say("Anti-AFK nudge")
        return True

    def cast(self):
        """Hold E after letting the prompt settle. False if another prompt took its place."""
        if not self.prompt() or self.gift:
            return False
        self.wait(PROMPT_DELAY)
        if self.open_present():
            return False
        if not self.prompt() or self.gift:
            return False
        self.say("Casting")
        self._mark_activity()
        inputs.e_down()
        gifts, end = 0, time.perf_counter() + E_HOLD
        try:
            while time.perf_counter() < end:
                self.prompt()
                gifts = gifts + 1 if self.gift else 0
                if gifts == 2:             # someone just walked up: let go before it counts
                    return False
                time.sleep(POLL)
        finally:
            inputs.e_up()
        self.wait(CAST_SETTLE)
        return True

    def prompt(self):
        """Is the lake's Fish / Cast prompt on screen? Other E prompts (snowballs) don't count."""
        x, y, w, h = self.check()
        left, top, aw, ah = prompt.area(w, h)
        here, other = prompt.find(screen.grab(x + left, y + top, aw, ah))
        self.other_prompt, self.gift = bool(other), prompt.gift()
        return here

    def watch_area(self):
        x, y, w, h = self.check()
        left, top, aw, ah = bite.area(w, h)
        return screen.grab(x + left, y + top, aw, ah), h

    def find_present(self):
        """The "Open Present" button on the screen, or None."""
        x, y, w, h = self.check()
        left, top, aw, ah = present.area(w, h)
        button = present.find(screen.grab(x + left, y + top, aw, ah))
        if button is None:
            return None
        return (x + left + button[0], y + top + button[1], x + left + button[2], y + top + button[3])

    def open_present(self):
        """Click "Open Present" if a catch gave one. True if it was opened."""
        if not self.opens or time.perf_counter() < self.next_present:
            return False
        self.next_present = time.perf_counter() + PRESENT_EVERY
        if not self.find_present():
            return False
        self.wait(.15)                 # it may still be sliding in
        self.say("Got a present! Opening it")
        self._mark_activity()
        for i in range(len(present.SPOTS)):
            button = self.find_present()
            if button is None:
                break
            inputs.point_at(*present.spots(button)[i])
            self.wait(.08)
            inputs.left_click()
            end, missing = time.perf_counter() + PRESENT_GONE, 0
            while time.perf_counter() < end and missing < 3:
                self.wait(.08)
                missing = 0 if self.find_present() else missing + 1
            if missing >= 3:
                break
        else:
            self.say("The present didn't open. Fishing on.")
            self.next_present = time.perf_counter() + PRESENT_RETRY
            return False
        self.say("Present opened")
        return True

    def look_round(self, seconds):
        """"prompt", "bite", or None if neither shows up in time."""
        start, watch, other = time.perf_counter(), bite.BiteWatch(self.ease), 0
        while time.perf_counter() - start < seconds:
            if self.open_present():
                start = time.perf_counter()
            if watch.see(*self.watch_area()):
                return "bite"
            if self.prompt():
                for _ in range(2):
                    self.watch_money()
                return "prompt"
            self.maybe_anti_afk()
            # another E prompt: no line can be out, and this isn't the lake's edge
            if self.gift:
                self.someone_near()
                start = time.perf_counter()        # don't walk off, their prompt hides the lake's
            other = other + 1 if self.other_prompt and not self.gift else 0
            if other >= 10:
                return None
            time.sleep(POLL)
        return None

    def wait_for_bite(self):
        """True on a "!". False if the cast was cancelled (you were hit) or nothing came."""
        now = time.perf_counter()
        end, next_look, back = now + BITE_TIMEOUT, now, 0
        watch = bite.BiteWatch(self.ease)
        while time.perf_counter() < end:
            if watch.see(*self.watch_area()):
                return True
            if time.perf_counter() >= next_look:
                if self.open_present():        # with a present in hand there is no line out
                    return False
                back = back + 1 if self.prompt() or (self.other_prompt and not self.gift) else 0
                if back == 2:
                    self.say("Cast was interrupted")
                    return False
                self.watch_money()
                next_look = time.perf_counter() + .4
            time.sleep(POLL)
        self.ease = min(self.ease + 1, 2)      # maybe there was one and it looks different here
        self.say("No bite seen")
        return False

    def step_forward(self):
        """Each catch pushes you back a little: tap W until the lake's prompt shows again.

        True once it does, False if it still isn't there after STEPS taps."""
        if not self.steps:
            return False
        self.say("Stepping back to the lake")
        taps = 0
        while taps < STEPS:
            self.open_present()
            if any(self.prompt() for _ in range(3)):      # never walk while it is there
                return True
            if self.gift:
                self.someone_near()
                self.maybe_anti_afk()
                self.wait(STEP_EVERY)
                continue
            taps += 1
            self._mark_activity()
            inputs.w_down()
            try:
                self.wait(STEP_HOLD)
            finally:
                inputs.w_up()
            end = time.perf_counter() + STEP_EVERY - STEP_HOLD
            while time.perf_counter() < end:
                if self.prompt():
                    return True
                time.sleep(POLL)
        return False

    def someone_near(self):
        """The prompt is "Gift", for the player next to you. Never press E on that: wait."""
        if time.perf_counter() > self.told_near:
            self.say("Someone is next to you. Waiting until they move.")
        self.told_near = time.perf_counter() + 5

    def wait_for_lake(self, line_out=False):
        """Wait without pressing W. Watches for a late bite only when a cast line is still out."""
        if line_out:
            self.say("Line still out. Waiting for a late bite.")
            end = time.perf_counter() + LATE_BITE_LIMIT
            back, hits, watch = 0, 0, bite.BiteWatch(self.ease)
            while time.perf_counter() < end:
                self.wait(POLL)
                if self.open_present():
                    return "prompt"
                if watch.see(*self.watch_area()):
                    hits += 1
                    if hits >= 2:
                        return "bite"
                else:
                    hits = 0
                self.maybe_anti_afk()
                back = back + 1 if self.prompt() else 0
                if back >= 3:
                    return "prompt"

        self.say("Not at the lake. Walk back and it carries on." if prompt.size() else
                 "Can't see the lake's prompt. Stand where it shows.")
        back = 0
        while back < 3:                # a few looks in a row, not just walking past
            self.wait(.2)
            self.open_present()
            self.maybe_anti_afk()
            back = back + 1 if self.prompt() else 0
        return "prompt"
    # -- prizes ----------------------------------------------------------------
    def watch_money(self):
        """Keep the gingerbread count up to date; the rise after a catch is its prize."""
        x, y, w, h = self.check()
        rows, cols = prize.part(w, h)
        now = prize.read_counter(
            screen.grab(x + cols.start, y + rows.start, cols.stop - cols.start, rows.stop - rows.start), h)
        if now is None or now != self.last_read:       # believe it once it reads the same twice
            self.last_read = now
            return
        self.money = now
        # The prize can come late and in parts, so a catch stays open until the next bite.
        won = self.won()
        if won and self.banked + won != self.earned:
            self.earned = self.banked + won
            if self.catch[2] == "lost":            # it paid, so it was caught after all
                self.catch = self.catch[:2] + ("caught",) + self.catch[3:]
                self.caught += 1
            self.say(f"Caught: +{won} gingerbread")

    def won(self):
        """What the last catch gave so far, or None if that isn't known."""
        if not self.catch or None in (self.catch[3], self.money):
            return None
        rise = max(0, self.money - self.catch[3])
        return rise if rise or self.catch[2] == "caught" else None

    def log_catch(self):
        """Write down the last catch with what it gave."""
        if not self.catch:
            return
        won, (stamp, number, result, _) = self.won(), self.catch
        self.catch = None
        if won is None:
            won = "?" if result == "caught" else ""
        else:
            self.earned = self.banked = self.banked + won
        header, rows = "time,bite,result,gingerbread,total", []
        if os.path.exists(LOG):
            with open(LOG, newline="") as f:
                rows = f.read().splitlines()
        rows = [header] + rows[1:]
        rows.append(f"{stamp},{number},{result},{won},{'' if self.money is None else self.money}")
        os.makedirs(CATCH_DIR, exist_ok=True)
        with open(LOG + ".new", "w", newline="") as f:
            f.write("\n".join(rows) + "\n")
        os.replace(LOG + ".new", LOG)

    # -- the fish bar ----------------------------------------------------------
    def play(self):
        """Follow the fish until the bar disappears. Returns what it saw of it."""
        reader, follower = minigame.BarReader(), minigame.Follower(*self.physics)
        trace, held = [], False
        start = last_seen = time.perf_counter()
        try:
            while True:
                loop_start = time.perf_counter()
                x, y, w, h = self.check()
                area = reader.area(w, h)
                img = screen.grab(x + area[0], y + area[1], area[2], area[3])
                now = time.perf_counter()
                bar = self.bar = reader.read(img, area, w, h)
                if bar is None:
                    missing = now - last_seen
                    if missing > (BAR_GONE if trace else BAR_APPEARS) and not (
                            missing < BAR_BACK and self.half_way(trace)):
                        return trace
                    if trace and now - last_seen > .1:
                        hold = missing < BAR_GONE and follower.blind(now)
                        if hold != held:
                            inputs.mouse_down() if hold else inputs.mouse_up()
                            held = hold
                else:
                    if not trace:
                        self.say("Following the fish")
                    last_seen = now
                    self.tall = bar.box[3] - bar.box[1], h
                    if bar.zone is None:         # blurred read: keep doing what we were doing
                        row = (now - start, None, None, None, bar.progress, int(held))
                    else:
                        hold = follower.should_hold(now, bar)
                        if hold != held:
                            inputs.mouse_down() if hold else inputs.mouse_up()
                            held = hold
                        row = (now - start, bar.zone[0], bar.zone[1], bar.fish,
                               bar.progress, int(held))
                    trace.append(row)
                if now - start > ROUND_LIMIT:
                    return trace
                wait = frame_sleep(loop_start, time.perf_counter())
                if wait > 0:
                    time.sleep(wait)
        finally:
            self.bar = None
            if held:
                inputs.mouse_up()
            if getattr(follower, "fitted", False):
                self.physics = blend_physics(self.physics, (follower.rise, follower.fall, follower.delay))

    @staticmethod
    def half_way(trace):
        """Was the catch neither nearly full nor nearly empty when the bar went away?"""
        last = [row[4] for row in trace[-5:] if row[4] is not None]
        return bool(last) and .15 < last[-1] < .85

    # -- the camera --------------------------------------------------------------
    def drag(self, dx, dy):
        """Turn the camera: hold the right mouse button and move."""
        x, y, w, h = self.check()
        inputs.point_at(x + int(w * camera.SPOT[0]), y + int(h * camera.SPOT[1]))
        self.wait(.05)
        steps = max(1, abs(dx) // 10, abs(dy) // 10)
        inputs.right_down()
        try:
            self.wait(.08)
            for i in range(steps):
                self.check()
                inputs.move_by(dx * (i + 1) // steps - dx * i // steps, dy * (i + 1) // steps - dy * i // steps)
                time.sleep(.004 if steps > 60 else .008)
            self.wait(.08)
        finally:
            inputs.right_up()

    def scroll(self, steps):
        """Zoom in (more than 0) or out."""
        x, y, w, h = self.check()
        inputs.point_at(x + int(w * camera.SPOT[0]), y + int(h * camera.SPOT[1]))
        for _ in range(abs(steps)):
            self.check()
            inputs.wheel(1 if steps > 0 else -1)
            time.sleep(.05)

    def from_above(self):
        x, y, w, h = self.check()
        side = int(min(w, h) * .8)
        return screen.grab(x + (w - side) // 2, y + (h - side) // 2, side, side)

    def set_camera(self):
        self.say("Setting the camera")
        self._mark_activity()
        self.drag(0, camera.UP)
        self.scroll(-camera.OUT)
        self.wait(.6)
        before = self.from_above()
        self.drag(camera.TURN, 0)
        self.wait(.3)
        degrees = camera.turned(before, self.from_above())
        self.drag(-camera.TURN, 0)
        self.scroll(camera.IN)
        self.drag(0, -camera.lower_by(degrees))
        self.wait(.4)

    def fit_camera(self):
        """After a round: a step closer or back if the fish bar was very small or large."""
        if self.sets_camera and self.tall:
            step = camera.better(*self.tall)
            if step:
                self.scroll(step)
        self.tall = None

    def reel(self):
        x, y, w, h = self.check()
        self._mark_activity()
        # keep the click inside the game, away from menus and pop-ups
        inputs.move_to(x + w // 2, y + int(h * .6))
        inputs.left_click()
        self.clicks += 1
        self.say("A bite!")
        self.log_catch()               # the one before, if its prize never showed
        before = self.money
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        trace = self.play()
        ended = time.perf_counter()

        if not trace:
            result = "no fish bar seen"
            self.ease = max(self.ease - 1, 0)      # that was something else
        else:
            result = outcome(trace)
            if result == "caught":
                self.caught += 1
        self.catch = stamp, self.clicks, result, before
        if not trace:
            self.log_catch()
        self.say(f"Bite #{self.clicks}: {result}")
        self.fit_camera()
        self.wait(BEFORE_RECAST - (time.perf_counter() - ended))
        return bool(trace)

    def fish(self):
        try:
            self.fish_on()
        finally:
            self.log_catch()

    def fish_on(self):
        # right after starting, a line may already be out: then there is no prompt, only a "!"
        self._mark_activity()
        prompt.forget()
        prize.forget()
        if self.sets_camera and not self.camera_set:
            self.set_camera()
            self.camera_set = True
        self.say("Looking for the lake's prompt")
        patience, can_step, line_out = FIRST_LOOK, False, False
        while True:
            seen = self.look_round(patience)
            patience = LOST_AFTER
            if seen is None:
                # Only tap W back to the lake right after a played catch pushed us back
                stepped = can_step and prompt.size() is not None and self.step_forward()
                can_step = False
                if stepped:
                    line_out = False
                    continue
                was_out, line_out = line_out, False
                if self.wait_for_lake(line_out=was_out) != "bite":
                    continue
                seen = "bite"
            if seen == "prompt":
                line_out = False
                if not self.cast():
                    continue
                can_step = False
                line_out = True
                self.say("Waiting for a bite")
                if not self.wait_for_bite():
                    continue
            line_out = False
            can_step = self.reel()
            patience = AFTER_ROUND

    def run(self):
        print("Ready. Stand at the lake, then F6 = start/pause, F7 = quit.")
        try:
            while True:
                if self.quit_key.pressed():
                    raise Quit
                if self.start_key.pressed():
                    if screen.roblox_rect() is None:
                        print("Click into Roblox first, then press F6.")
                    else:
                        try:
                            self.fish()
                        except Stopped as why:
                            print(f"Stopped: {why}. F6 to start again.")
                time.sleep(POLL)
        except (Quit, KeyboardInterrupt):
            print(f"Bye. Bites: {self.clicks}, caught: {self.caught}")


def watch():
    print('Watching only, nothing is pressed. F7 = quit.')
    quit_key, seen, eye = inputs.Hotkey(inputs.VK_F7), False, bite.BiteWatch()
    while not quit_key.pressed():
        rect = screen.roblox_rect()
        now = False
        if rect is not None:
            left, top, w, h = bite.area(*rect[2:])
            now = eye.see(screen.grab(rect[0] + left, rect[1] + top, w, h), rect[3])
        if now and not seen:
            print(f'{time.strftime("%H:%M:%S")}  "!" seen')
        seen = now
        time.sleep(POLL)


if __name__ == "__main__":
    watch() if "--watch" in sys.argv[1:] else Fisher().run()