import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

try:
    import tkinter  # noqa: F401
except ImportError:
    sys.modules["tkinter"] = types.SimpleNamespace()

import fish
import inputs
import settings
import window


class TestAntiAfkSettings(unittest.TestCase):
    def test_anti_afk_disabled_by_default_and_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.json")
            with mock.patch.object(settings, "PATH", path):
                loaded = settings.load()
                self.assertIn("anti afk", loaded)
                self.assertFalse(loaded["anti afk"])
                loaded["anti afk"] = True
                settings.save(loaded)
                reloaded = settings.load()
                self.assertTrue(reloaded["anti afk"])

    def test_window_has_clear_anti_afk_toggle_and_meaning(self):
        toggles = dict(window.TOGGLES)
        self.assertIn("anti afk", toggles)
        self.assertIn("Anti-AFK", toggles["anti afk"])
        head, detail, needs_you = window.meaning("Anti-AFK nudge")
        self.assertTrue(head)
        self.assertFalse(needs_you)


class TestFisherAntiAfk(unittest.TestCase):
    def setUp(self):
        self.fisher = fish.Fisher()
        self.assertFalse(self.fisher.anti_afk)
        self.fisher.anti_afk = True
        self.fisher.last_activity = 100.0
        self.messages = []
        self.fisher.say = self.messages.append

    def test_does_nothing_before_interval(self):
        with mock.patch.object(self.fisher, "check") as check_mock, \
             mock.patch.object(inputs, "tap_space") as tap_mock:
            fired = self.fisher.maybe_anti_afk(now=100.0 + fish.ANTI_AFK_EVERY - 1.0)
        self.assertFalse(fired)
        check_mock.assert_not_called()
        tap_mock.assert_not_called()

    def test_does_nothing_when_disabled(self):
        self.fisher.anti_afk = False
        with mock.patch.object(self.fisher, "check") as check_mock, \
             mock.patch.object(inputs, "tap_space") as tap_mock:
            fired = self.fisher.maybe_anti_afk(now=100.0 + fish.ANTI_AFK_EVERY + 10.0)
        self.assertFalse(fired)
        check_mock.assert_not_called()
        tap_mock.assert_not_called()

    def test_does_nothing_while_minigame_bar_active(self):
        self.fisher.bar = object()
        with mock.patch.object(self.fisher, "check") as check_mock, \
             mock.patch.object(inputs, "tap_space") as tap_mock:
            fired = self.fisher.maybe_anti_afk(now=100.0 + fish.ANTI_AFK_EVERY + 10.0)
        self.assertFalse(fired)
        check_mock.assert_not_called()
        tap_mock.assert_not_called()

    def test_fires_space_tap_and_resets_timer_when_idle_long_enough(self):
        now = 100.0 + fish.ANTI_AFK_EVERY + 5.0
        with mock.patch.object(self.fisher, "check", return_value=(0, 0, 1920, 1080)) as check_mock, \
             mock.patch.object(inputs, "tap_space") as tap_mock, \
             mock.patch.object(inputs, "e_down") as e_mock:
            fired = self.fisher.maybe_anti_afk(now=now)
        self.assertTrue(fired)
        check_mock.assert_called_once()
        tap_mock.assert_called_once()
        e_mock.assert_not_called()
        self.assertEqual(self.fisher.last_activity, now)
        self.assertIn("Anti-AFK nudge", self.messages)

    def test_does_not_tap_space_when_unfocused(self):
        now = 100.0 + fish.ANTI_AFK_EVERY + 5.0
        with mock.patch.object(self.fisher, "check", side_effect=fish.Stopped("no focus")), \
             mock.patch.object(inputs, "tap_space") as tap_mock:
            with self.assertRaises(fish.Stopped):
                self.fisher.maybe_anti_afk(now=now)
        tap_mock.assert_not_called()
        self.assertEqual(self.fisher.last_activity, 100.0)

    def test_step_forward_gift_wait_calls_maybe_anti_afk(self):
        self.fisher.gift = True
        calls = []
        waits = [0]

        def fake_wait(_seconds):
            waits[0] += 1
            if waits[0] >= 2:
                raise fish.Stopped("done")

        def fake_anti_afk():
            calls.append("anti_afk")
            raise fish.Stopped("done")

        with mock.patch.object(self.fisher, "open_present", return_value=False), \
             mock.patch.object(self.fisher, "prompt", return_value=False), \
             mock.patch.object(self.fisher, "someone_near"), \
             mock.patch.object(self.fisher, "wait", side_effect=fake_wait), \
             mock.patch.object(self.fisher, "maybe_anti_afk", side_effect=fake_anti_afk):
            with self.assertRaises(fish.Stopped):
                self.fisher.step_forward()
        self.assertEqual(calls, ["anti_afk"])

    def test_app_apply_wires_anti_afk_setting(self):
        fake_app = types.SimpleNamespace(
            fisher=self.fisher,
            set={"open presents": True, "step back": True, "set camera": True, "anti afk": False, "on top": False},
            root=mock.Mock(),
        )
        window.App.apply(fake_app)
        self.assertFalse(self.fisher.anti_afk)


if __name__ == "__main__":
    unittest.main()
