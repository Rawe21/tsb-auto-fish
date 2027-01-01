import math
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import fish
import minigame


class TestFramePacing(unittest.TestCase):
    def test_frame_sleep_returns_remaining_budget_for_fast_frame(self):
        remaining = fish.frame_sleep(10.0, 10.004, interval=1 / 60)
        self.assertAlmostEqual(remaining, 1 / 60 - 0.004, places=6)

    def test_frame_sleep_returns_zero_when_frame_exceeds_interval(self):
        remaining = fish.frame_sleep(10.0, 10.025, interval=1 / 60)
        self.assertEqual(remaining, 0.0)


class TestPhysicsPersistence(unittest.TestCase):
    def test_blend_physics_interpolates_and_clamps(self):
        blended = fish.blend_physics((3.0, 2.5, 0.04), (4.0, 3.5, 0.12), weight=0.5)
        self.assertAlmostEqual(blended[0], 3.5, places=6)
        self.assertAlmostEqual(blended[1], 3.0, places=6)
        self.assertAlmostEqual(blended[2], 0.08, places=6)

        clamped = fish.blend_physics((3.0, 2.5, 0.04), (999.0, -50.0, 5.0), weight=1.0)
        self.assertEqual(clamped, (20.0, 0.5, 0.30))

    def test_blend_physics_ignores_non_finite_values(self):
        safe = fish.blend_physics((2.95, 2.7, 0.03), (math.nan, math.inf, -math.inf), weight=0.5)
        self.assertTrue(all(math.isfinite(v) for v in safe))
        self.assertEqual(safe, (2.95, 2.7, 0.03))

    def test_follower_tracks_fitted_flag(self):
        follower = minigame.Follower()
        self.assertFalse(follower.fitted)

        # Simulate distinct physics (rise=5.5, fall=5.0, delay=0.11s) in the free middle of the track
        z, v = 0.5, 0.0
        dt = 0.01
        presses = [(0.0, False)]
        for i in range(180):
            t = i * dt
            # Toggle hold cleanly to keep z well away from track edges
            desired = z > 0.52 or (z > 0.48 and v > 0)
            if presses[-1][1] != desired:
                presses.append((t, desired))
            delayed_t = t - 0.11
            held = False
            for pt, ph in reversed(presses):
                if pt <= delayed_t:
                    held = ph
                    break
            a = -5.5 if held else 5.0
            z += v * dt + 0.5 * a * dt * dt
            v += a * dt
            follower.seen.append((t, z, 0.5))
        follower.presses = presses

        follower._learn(1.8)
        self.assertTrue(follower.fitted)

    def test_follower_keeps_fitted_false_when_fit_rejected(self):
        follower = minigame.Follower()
        # Too few samples / flat data -> _learn rejects
        follower.presses = [(0.0, False)]
        follower.seen = [(i * 0.02, 0.5, 0.5) for i in range(50)]
        follower._learn(1.0)
        self.assertFalse(follower.fitted)

    def test_fisher_passes_persisted_physics_and_updates_only_when_fitted(self):
        fisher = fish.Fisher()
        fisher.physics = (3.2, 2.6, 0.08)

        class FakeBarReader:
            def area(self, w, h):
                return (0, 0, 10, 10)

            def read(self, img, area, w, h):
                return None

        created = []

        class FakeFollower:
            def __init__(self, rise, fall, delay):
                self.rise, self.fall, self.delay = rise, fall, delay
                self.fitted = False
                created.append(self)

        with mock.patch.object(minigame, "BarReader", FakeBarReader), \
             mock.patch.object(minigame, "Follower", FakeFollower), \
             mock.patch.object(fisher, "check", return_value=(0, 0, 100, 100)), \
             mock.patch.object(fish.screen, "grab", return_value=None), \
             mock.patch.object(fish.time, "sleep") as sleep_mock, \
             mock.patch.object(fish.time, "perf_counter", side_effect=[0.0, 0.0, 0.002, 0.004, 5.0, 5.0]):
            fisher.play()

        self.assertEqual((created[0].rise, created[0].fall, created[0].delay), (3.2, 2.6, 0.08))
        # Not fitted -> unchanged
        self.assertEqual(fisher.physics, (3.2, 2.6, 0.08))
        # First frame took 0.004s -> slept remaining budget (1/60 - 0.004)
        sleep_mock.assert_called_once()
        self.assertAlmostEqual(sleep_mock.call_args[0][0], fish.PLAY_INTERVAL - 0.004, places=6)

        class FittedFollower(FakeFollower):
            def __init__(self, rise, fall, delay):
                super().__init__(rise, fall, delay)
                self.rise, self.fall, self.delay = 4.0, 3.0, 0.12
                self.fitted = True

        with mock.patch.object(minigame, "BarReader", FakeBarReader), \
             mock.patch.object(minigame, "Follower", FittedFollower), \
             mock.patch.object(fisher, "check", return_value=(0, 0, 100, 100)), \
             mock.patch.object(fish.screen, "grab", return_value=None), \
             mock.patch.object(fish.time, "sleep") as sleep_mock, \
             mock.patch.object(fish.time, "perf_counter", side_effect=[0.0, 0.0, 0.02, 0.03, 5.0, 5.0]):
            fisher.play()

        # First frame took 0.03s (> 1/60) -> skipped sleep
        sleep_mock.assert_not_called()
        self.assertAlmostEqual(fisher.physics[0], 3.6, places=6)
        self.assertAlmostEqual(fisher.physics[1], 2.8, places=6)
        self.assertAlmostEqual(fisher.physics[2], 0.10, places=6)


if __name__ == "__main__":
    unittest.main()
