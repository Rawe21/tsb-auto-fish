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
import prompt
import settings
import window


class TestCameraDefaultOff(unittest.TestCase):
    def test_set_camera_disabled_by_default_and_kept_in_settings_ui(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.json")
            with mock.patch.object(settings, "PATH", path):
                loaded = settings.load()
                self.assertFalse(loaded["set camera"])
                loaded["set camera"] = True
                settings.save(loaded)
                self.assertTrue(settings.load()["set camera"])
        self.assertFalse(fish.Fisher().sets_camera)
        self.assertIn("set camera", dict(window.TOGGLES))


class TestPostPromptCastDelay(unittest.TestCase):
    def test_prompt_delay_and_post_round_reappear_budget(self):
        self.assertGreaterEqual(fish.PROMPT_DELAY, 1.0)
        self.assertLessEqual(fish.PROMPT_DELAY, 2.0)
        self.assertGreaterEqual(fish.BEFORE_RECAST + fish.AFTER_ROUND, 3.5)

    def test_cast_waits_after_prompt_appears_and_rechecks_in_exact_order(self):
        fisher = fish.Fisher()
        fisher.say = lambda _m: None
        order = []

        def fake_prompt():
            order.append("prompt")
            fisher.gift = False
            return True

        def fake_present():
            order.append("open_present")
            return False

        def fake_wait(seconds):
            order.append(("wait", seconds))

        with mock.patch.object(fisher, "prompt", side_effect=fake_prompt), \
             mock.patch.object(fisher, "open_present", side_effect=fake_present), \
             mock.patch.object(fisher, "wait", side_effect=fake_wait), \
             mock.patch.object(inputs, "e_down", side_effect=lambda: order.append("e_down")), \
             mock.patch.object(inputs, "e_up", side_effect=lambda: order.append("e_up")), \
             mock.patch.object(fish.time, "perf_counter", side_effect=[0.0, 1.0]), \
             mock.patch.object(fish.time, "sleep"):
            ok = fisher.cast()

        self.assertTrue(ok)
        e_idx = order.index("e_down")
        self.assertEqual(order[:e_idx], ["prompt", ("wait", fish.PROMPT_DELAY), "open_present", "prompt"])
        self.assertIn("e_up", order[e_idx + 1:])

    def test_cast_aborts_separately_on_vanished_prompt_gift_prompt_or_present_opened(self):
        for seq, present_opened in (
            ([(True, False), (False, False)], False),
            ([(True, False), (True, True)], False),
            ([(True, False)], True),
        ):
            fisher = fish.Fisher()
            fisher.say = lambda _m: None
            prompts = iter(seq)

            def fake_prompt():
                here, gift = next(prompts)
                fisher.gift = gift
                return here

            with mock.patch.object(fisher, "prompt", side_effect=fake_prompt), \
                 mock.patch.object(fisher, "open_present", return_value=present_opened), \
                 mock.patch.object(fisher, "wait"), \
                 mock.patch.object(inputs, "e_down") as e_down_mock, \
                 mock.patch.object(inputs, "e_up") as e_up_mock:
                self.assertFalse(fisher.cast())
                e_down_mock.assert_not_called()
                e_up_mock.assert_not_called()

    def test_aborted_cast_after_reel_preserves_can_step_for_recovery(self):
        fisher = fish.Fisher()
        fisher.sets_camera = False
        fisher.say = lambda _m: None
        # Round 1: prompt -> cast(True) -> bite -> reel(True) sets can_step=True
        # Post-round: prompt flickers -> cast(False) aborts during delay -> next look returns None -> step_forward runs!
        looks = iter(["prompt", "prompt", None])
        casts = iter([True, False])

        def fake_step():
            raise fish.Stopped("stepped")

        with mock.patch.object(prompt, "size", return_value=0.97), \
             mock.patch.object(fisher, "look_round", side_effect=lambda _s: next(looks)), \
             mock.patch.object(fisher, "cast", side_effect=lambda: next(casts)), \
             mock.patch.object(fisher, "wait_for_bite", return_value=True), \
             mock.patch.object(fisher, "reel", return_value=True), \
             mock.patch.object(fisher, "wait_for_lake", side_effect=fish.Stopped("unexpected wait_for_lake")), \
             mock.patch.object(fisher, "step_forward", side_effect=fake_step) as step_mock:
            with self.assertRaises(fish.Stopped):
                fisher.fish_on()

        step_mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
