"""Reads the fish bar and decides when to hold the mouse button.

The bar is a dark track with a teal zone (holding lifts it, letting go drops it)
and a fish. Zone size and fish colour vary with how rare the catch is. Progress is
the thin cyan bar to the left of the track. Other players' bars are visible too, so
only the one right beside your own character (screen centre) counts.
"""
import numpy as np

# How the zone moves, measured in the real game; each round refines it while playing.
RISE, FALL = 2.95, 2.7   # track heights per second^2 while holding / after letting go
DELAY = 0.03            # seconds before the game reacts to a press


class Bar:
    """Positions are fractions of the track: 0 = top, 1 = bottom."""

    def __init__(self, box, zone, fish, progress):
        self.box, self.zone, self.fish, self.progress = box, zone, fish, progress


def _runs(column, gap=2):
    rows = np.flatnonzero(column)
    if not len(rows):
        return []
    cuts = np.flatnonzero(np.diff(rows) > gap + 1)
    starts = np.r_[rows[0], rows[cuts + 1]]
    ends = np.r_[rows[cuts], rows[-1]]
    return list(zip(starts, ends + 1))


# -- colours -------------------------------------------------------------------
# Rain, night and some PCs tint the whole picture. The bar always has the same three
# colours, so what they look like now tells how to turn the picture back to normal.
TRACK, ZONE, OUTLINE = (25, 34, 44), (79, 124, 120), (244, 233, 216)


def _correction(img, left, top, right, bottom):
    """A table per colour channel that undoes the tint seen on this bar, or None if it can't tell."""
    width, height = right - left, bottom - top
    # just inside the right edge: neither the fish nor the rod gets there
    edge = max(2, int(width * .15))
    side = np.median(img[top:bottom, right - 1 - edge:right - 1].astype(float), 1)
    above = img[max(0, top - 2 - int(height * .04)):top, left:right].astype(float)
    if len(side) < 20 or not len(above):
        return None
    light = side.sum(1)
    track = np.median(side[light <= np.percentile(light, 25)], 0)
    zone = max(_runs(abs(side - track).sum(1) > 40), key=lambda r: r[1] - r[0], default=None)
    if zone is None or not .04 <= (zone[1] - zone[0]) / height <= .7:
        return None
    zone = np.median(side[zone[0]:zone[1]], 0)
    above = np.median(above, 1)
    seen = np.array([track, zone, above[above.sum(1).argmax()]])
    real = np.array([TRACK, ZONE, OUTLINE], float)
    tables = []
    for c in range(3):
        gain, base = np.polyfit(seen[:, c], real[:, c], 1, w=(2, 2, 1))
        if not .4 <= gain <= 4 or abs(gain * seen[:2, c] + base - real[:2, c]).max() > 14:
            return None
        tables.append(np.clip(gain * np.arange(256) + base, 0, 255).astype(np.uint8))
    return tuple(tables)


def _corrected(img, tables):
    if not tables:
        return img
    return np.stack([tables[c][img[..., c]] for c in range(3)], 2)


def _any_colour(img, min_height):
    """(left, top, right, bottom) of things built like a fish bar, whatever their colours."""
    light = img.max(2)
    most = float(light.max())
    inside, bright = light < .68 * most, light >= .72 * most
    h, w = light.shape
    # upright dark stretches with the bright outline right above and below them
    change = np.diff(np.pad(inside, ((1, 1), (0, 0))).astype(np.int8), axis=0).T
    column, top = np.nonzero(change == 1)
    bottom = np.nonzero(change == -1)[1]
    long = (bottom - top >= min_height) & (top >= 4) & (bottom <= h - 4)
    column, top, bottom = column[long], top[long], bottom[long]
    ok = bright[top - 3, column] & bright[bottom + 2, column]
    column, top, bottom = column[ok], top[ok], bottom[ok]
    found = []
    for i in np.argsort(top - bottom)[:40]:            # tallest first
        c, t, b = int(column[i]), int(top[i]), int(bottom[i])
        if any(l - 3 <= c <= r + 3 for l, _, r, _ in found):
            continue
        same = (abs(top - t) <= 3) & (abs(bottom - b) <= 3) & (abs(column - c) <= .2 * (b - t))
        if same.sum() < 3:
            continue
        body = inside[t:b].mean(0) >= .6
        left = right = c
        while left > 0 and body[left - 1]:
            left -= 1
        while right < w and body[right]:
            right += 1
        if .06 <= (right - left) / (b - t) <= .24:
            found.append((left, t, right, b))
    return found


def find_tracks(img, min_height=60):
    """Every fish bar in an RGB image, as (left, top, right, bottom, zone, progress)."""
    # a quick look at every second pixel first: only go on round columns with the zone's colour
    r, g, b = (img[::2, ::2, c].astype(np.int16) for c in range(3))
    teal = ((g - r >= 30) & (b - r >= 25) & (g >= 100) & (g <= 190)
            & (b >= 95) & (b <= 180) & (g >= b - 6))
    enough = np.flatnonzero(teal.sum(0) >= max(1, min_height * .02))
    if not len(enough):
        return []
    room = max(60, img.shape[0] // 8)
    first, last = max(0, 2 * int(enough[0]) - room), 2 * int(enough[-1]) + room
    return [(l + first, t, r + first, b, zone, progress)
            for l, t, r, b, zone, progress in _tracks(img[:, first:last], min_height)]


def _tracks(img, min_height):
    a = img.astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    teal = ((g - r >= 30) & (b - r >= 25) & (g >= 100) & (g <= 190)
            & (b >= 95) & (b <= 180) & (g >= b - 6))
    enough = np.flatnonzero(teal.sum(0) >= max(3, min_height * .05))
    if len(enough) < 3:
        return []
    dark = (r <= 36) & (g <= 48) & (b <= 60) & (b - r >= 6)
    cyan = (r <= 135) & (g >= 185) & (b >= 200) & (b > g)
    # anything but the pale outline: bluish, dark, or the gold rod drawn over the track
    inside = (((b - r >= 6) & (g - r >= 1) & (r <= 135))
              | ((r <= 100) & (g <= 100) & (b <= 100)) | (r - b >= 30)
              | (a.max(2) - a.min(2) >= 60)                          # strongly coloured fish
              | ((a.min(2) >= 225) & (a.max(2) - a.min(2) <= 12)))    # white fish
    spans = []
    for c in enough:
        for top, bottom in _runs(inside[:, c], gap=0):
            size = bottom - top
            if (size >= min_height and .03 <= teal[top:bottom, c].sum() / size <= .7
                    and dark[top:bottom, c].sum() / size >= .2):
                spans.append((c, top, bottom))
    spans = np.array(spans).reshape(-1, 3)
    found = []
    while len(spans) >= 2:
        # a track is where neighbouring columns agree on the same top and bottom
        near = ((abs(spans[:, None, 1] - spans[None, :, 1]) <= 3)
                & (abs(spans[:, None, 2] - spans[None, :, 2]) <= 3)
                & (abs(spans[:, None, 0] - spans[None, :, 0]) <= .2 * (spans[:, 2] - spans[:, 1])))
        # tallest first: a fish can split the columns it covers into shorter pieces
        agree = near.sum(1)
        solid = np.flatnonzero(agree >= min(4, agree.max()))
        size = spans[solid, 2] - spans[solid, 1]
        group = spans[near[solid[size.argmax()]]]
        if len(group) < 2:
            break
        top, bottom = int(np.median(group[:, 1])), int(np.median(group[:, 2]))
        height, middle = bottom - top, int(np.median(group[:, 0]))
        spans = spans[abs(spans[:, 0] - middle) > .25 * height]
        body = (dark | teal | cyan)[top:bottom].mean(0) >= .6
        left = right = middle
        while left > 0 and body[left - 1]:
            left -= 1
        while right < len(body) - 1 and body[right + 1]:
            right += 1
        right += 1
        width = right - left
        zone = np.flatnonzero(teal[top:bottom, left:right].mean(1) >= .3)
        if not .06 <= width / height <= .24 or len(zone) < .04 * height:
            continue
        # progress bar: about one track width to the left, slightly shorter than the track
        x1, x0 = max(0, left - int(.7 * width)), max(0, left - int(1.5 * width))
        filled = (cyan[top:bottom, x0:x1].sum(1) >= 1).sum() if x1 > x0 else 0
        found.append((left, top, right, bottom,
                      (zone[0] / height, (zone[-1] + 1) / height),
                      min(1.0, float(filled / (.8 * height)))))
    return found


class BarReader:
    """Follows your own bar through one round."""

    def __init__(self):
        self.box = None            # where the bar was, in game-window pixels
        self.heights, self.zones = [], []
        self.fish = self.colour = None
        self.sightings = self.unseen = self.missed = 0
        self.tables = ()           # how to undo a tint, see _correction
        self.blank = 0             # looks in a row without a bar
        self.shape, self.same = None, 0        # something bar-shaped in other colours

    def area(self, w, h):
        """The part of the game window worth looking at: (left, top, width, height)."""
        if self.box is None:
            return int(w * .34), int(h * .12), int(w * .22), int(h * .74)
        l, t, r, b = self.box
        bw, bh = r - l, b - t
        x, y = max(0, l - 3 * bw), max(0, t - bh // 8)
        return x, y, min(6 * bw, w - x), min(bh + bh // 4, h - y)

    def _own(self, img, area, w, h):
        """Your own bar among all bars in the picture, or None."""
        best = None
        for l, t, r, b, zone, progress in find_tracks(img, int(h * .05)):
            l, r, t, b = l + area[0], r + area[0], t + area[1], b + area[1]
            off = self._off(l, t, r, b, w)
            if off <= .35 and (best is None or off < best[0]):
                best = off, (l, t, r, b), zone, progress
        return best

    @staticmethod
    def _off(l, t, r, b, w):
        # your bar floats just left of your character, who is mid-screen
        return abs((l + r) / 2 - (w / 2 - .47 * (b - t))) / (b - t)

    def _recolour(self, img, area, w, h):
        """The bar isn't there in its usual colours: look for its shape and learn them."""
        for l, t, r, b in _any_colour(img, int(h * .05)):
            if self._off(l + area[0], t, r + area[0], b, w) > .35:
                continue
            # it fades in and grows at first: its colours mean nothing until it stays the same
            tall, self.shape = self.shape, b - t
            self.same = self.same + 1 if tall and abs(self.shape / tall - 1) <= .03 else 0
            if self.same < 3:
                return None, img
            tables = _correction(img, l, t, r, b)
            if tables:
                fixed = _corrected(img, tables)
                best = self._own(fixed, area, w, h)
                if best is not None:
                    self.tables = tables
                    return best, fixed
        return None, img

    def read(self, img, area, w, h):
        """A Bar, or None if your bar isn't there. Bar.zone is None on a blurred read."""
        raw, img = img, _corrected(img, self.tables)
        best = self._own(img, area, w, h)
        if best is None and self.tables:
            best = self._own(raw, area, w, h)      # the usual colours after all?
            if best is not None:
                self.tables, img = (), raw
        if best is None and self.blank >= 15 and self.box is None and (self.tables or self.sightings < 3):
            best, img = self._recolour(raw, area, w, h)
        if best is None:
            self.missed += 1
            self.blank += 1
            if self.missed > 4:        # a bad look or two: it is probably still in the same place
                self.box = None
            return None
        self.missed = self.blank = 0
        _, box, zone, progress = best
        size, span = box[3] - box[1], zone[1] - zone[0]
        steady = True
        if len(self.heights) >= 6:
            # neither the track nor the zone changes size during a round
            steady = (abs(size / np.median(self.heights[-9:]) - 1) <= .07
                      and abs(span - np.median(self.zones[-9:])) <= .05)
        self.heights.append(size)
        self.zones.append(span)
        self.box = box if steady else None
        if not steady:
            return Bar(box, None, None, progress)
        l, t, r, b = box
        ox, oy = area[0], area[1]
        fish = self._find_fish(img[t - oy:b - oy, l - ox:r - ox], zone)
        return Bar(box, zone, fish, progress)

    def _find_fish(self, track, zone):
        """The fish is whatever is neither track, zone nor the rod's handle, of any colour."""
        a = track.astype(np.int16)
        height, width, _ = a.shape
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        teal = ((g - r >= 18) & (g - r <= 84) & (abs(g - b) <= 28)      # a cyan fish is stronger
                & (g <= 185) & (b <= 175) & (g >= 50))
        odd = ~((a.max(2) <= 80) | teal)
        x0, x1 = int(width * .22), max(int(width * .8), int(width * .22) + 3)
        middle = odd[:, x0:x1]
        # the rod's handle reaches in from the left edge; the fish never touches it
        edge = odd[:, 1:max(2, int(width * .16))].any(1)
        best = None
        for top, bottom in _runs(middle.sum(1) >= max(2, .14 * width)):
            tall = (bottom - top) / height
            handle = edge[top:bottom].mean() > .25
            place = (top + bottom) / 2 / height
            pixels = a[top:bottom, x0:x1][middle[top:bottom]]
            if self.colour is None:
                if handle or not .025 <= tall <= .15:
                    continue
                # a round starts with the fish inside the zone, or it just left it
                if self.unseen < 8 and not zone[0] - .05 <= place <= zone[1] + .05:
                    continue
                cost = 0 if self.fish is None else abs(place - self.fish)
            else:
                match = np.sqrt(((pixels - self.colour) ** 2).sum(1)) < 70
                if match.mean() < .15:
                    continue
                if tall > .1 or handle:        # touching the handle: keep the fish's part
                    close = (np.sqrt(((a[top:bottom, x0:x1] - self.colour) ** 2).sum(2)) < 70)
                    rows = np.flatnonzero(close.sum(1) >= 2)
                    if not len(rows):
                        continue
                    if (rows[-1] - rows[0]) / height > .15:
                        rows = rows[abs((rows + top) / height - self.fish) < .08]
                        if not len(rows):
                            continue
                    place = top + (rows[0] + rows[-1] + 1) / 2
                    place /= height
                cost = 3 * abs(place - self.fish) / (1 + self.unseen / 3) + (1 - match.mean()) + .3 * handle
            if best is None or cost < best[0]:
                best = cost, place, np.median(pixels, 0)
        if best is None or (self.sightings and best[0] > 1.2):
            self.unseen += 1
            return None
        self.unseen = 0
        _, self.fish, colour = best
        if self.sightings < 3:
            self.colour = colour if self.colour is None else (self.colour + colour) / 2
        self.sightings += 1
        return self.fish

class Follower:
    """Keeps the zone over the fish by holding or letting go.

    It learns how hard the zone rises and falls and how late the game reacts,
    predicts where the zone will be once a press takes effect, and decides on that.
    """

    TRUST, PULL = .4, .1           # how much better a new fit must be; pull to the usual values
    DELAYS = (.02, .05, .08, .11, .14, .17, .2, .24, .28)

    def __init__(self, rise=RISE, fall=FALL, delay=DELAY):
        self.rise, self.fall, self.delay = rise, fall, delay
        self.usual = rise, fall, delay      # measured in real rounds; trusted unless clearly wrong
        self.z = self.v = None
        self.half = .155
        self.seen = []            # (time, zone, fish)
        self.presses = []         # (time, holding from then on)
        self.last_fit = None
        self.fitted = False

    # -- the zone's motion ---------------------------------------------------
    def _holding(self, when):
        for t, hold in reversed(self.presses):
            if t <= when:
                return hold
        return False

    def _advance(self, z, v, start, end):
        t = start
        while t < end - 1e-6:
            h = min(.01, end - t)
            a = -self.rise if self._holding(t + h / 2 - self.delay) else self.fall
            z += v * h + a * h * h / 2
            v += a * h
            if z < self.half:
                z, v = self.half, max(v, 0.0)
            elif z > 1 - self.half:
                z, v = 1 - self.half, min(v, 0.0)
            t += h
        return z, v

    def _learn(self, now):
        """Fit rise, fall and delay to the last few seconds of movement."""
        recent = [s for s in self.seen if s[0] > now - 6]
        if len(recent) < 25 or recent[-1][0] - recent[0][0] < .6:
            return
        step, half_window = .01, 8
        t = np.arange(recent[0][0], recent[-1][0], step)
        z = np.interp(t, [s[0] for s in recent], [s[1] for s in recent])
        n = half_window
        bend = z[2 * n:] - 2 * z[n:-n] + z[:-2 * n]
        edge = (z < self.half + .02) | (z > 1 - self.half - .02)
        touched = np.convolve(edge, np.ones(2 * n + 1), "valid") > 0
        free = ~touched
        if free.sum() < 30:
            return
        weight = np.maximum(0, n - abs(np.arange(-n, n + 1))) * step * step
        total = weight.sum()
        times = np.array([p[0] for p in self.presses])
        holds = np.array([p[1] for p in self.presses], float)
        best = usual_miss = None
        for delay in (self.usual[2],) + self.DELAYS:
            k = np.searchsorted(times, t - delay, "right") - 1
            held = np.where(k >= 0, holds[np.maximum(k, 0)], 0.0)
            share = np.convolve(held, weight, "valid")[free]
            # bend = fall * released - rise * held, pulled towards the usual values
            m = np.stack([total - share, -share], 1)
            if usual_miss is None:
                usual_miss = ((m @ (self.usual[1], self.usual[0]) - bend[free]) ** 2).mean()
            keep = len(share) * total ** 2 * self.PULL
            lhs = m.T @ m + keep * np.eye(2)
            rhs = m.T @ bend[free] + keep * np.array([self.usual[1], self.usual[0]])
            fall, rise = np.linalg.solve(lhs, rhs)
            miss = ((m @ (fall, rise) - bend[free]) ** 2).mean()
            if .3 < fall < 25 and .3 < rise < 25 and (best is None or miss < best[0]):
                best = miss, float(rise), float(fall), delay
        accepted = best is not None and best[0] <= self.TRUST * usual_miss
        if not accepted:
            best = 0, *self.usual      # a little data can fit nonsense, so it has to fit far better
        if best:
            self.rise += .6 * (best[1] - self.rise)
            self.fall += .6 * (best[2] - self.fall)
            self.delay += .6 * (best[3] - self.delay)
            if accepted:
                self.fitted = True

    def _fish_speed(self):
        last = self.seen[-6:]
        if len(last) < 4:
            return 0.0
        t = np.array([s[0] for s in last])
        f = np.array([s[2] for s in last])
        t = t - t.mean()
        spread = (t * t).sum()
        return float((t * (f - f.mean())).sum() / spread) if spread > 0 else 0.0

    # -- the decision ----------------------------------------------------------
    def should_hold(self, now, bar):
        zone = (bar.zone[0] + bar.zone[1]) / 2
        self.half = (bar.zone[1] - bar.zone[0]) / 2
        fish = bar.fish
        if fish is None:
            fish = self.seen[-1][2] if self.seen else .5

        # where the zone is and how fast it moves, from the model corrected by what we see
        if self.z is None or now - self.seen[-1][0] > .2:
            self.z, self.v = zone, 0.0
        else:
            before = self.seen[-1][0]
            z, v = self._advance(self.z, self.v, before, now)
            off = zone - z
            self.z = z + .5 * off
            self.v = v + min(.12 / max(now - before, .005), 8) * off
        self.seen.append((now, zone, fish))
        if self.last_fit is None:
            self.last_fit = now
        elif now - self.last_fit > .3:
            self.last_fit = now
            self._learn(now)

        return self._decide(now, fish)

    def blind(self, now):
        """The bar can't be read for a moment: go on from where the zone and the fish should be."""
        if not self.seen or self.z is None:
            return False
        z, v = self.z, self.v
        self.z, self.v = self._advance(z, v, self.seen[-1][0], now)
        hold = self._decide(now, self.seen[-1][2])
        self.z, self.v = z, v
        return hold

    def _decide(self, now, fish):
        # where both will be when a press made now takes effect
        z, v = self._advance(self.z, self.v, now, now + self.delay)
        drift = .7 * self._fish_speed()
        target = fish + drift * min(self.delay, .2)
        target = min(max(target, self.half), 1 - self.half)
        gap, closing = z - target, v - drift
        # distance the zone still travels before it can be stopped
        brake = self.fall if closing < 0 else self.rise
        hold = gap + closing * abs(closing) / (2 * brake) + .03 * closing > 0
        if not self.presses or self.presses[-1][1] != hold:
            self.presses.append((now, hold))
        return hold