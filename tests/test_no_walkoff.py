import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import fish
import prompt


class TestNoWalkOffOnMissedBite(unittest.TestCase):
    def test_bite_timeout_allows_slow_tsb_bites(self):
        self.assertGreaterEqual(fish.BITE_TIMEOUT, 50)

    def test_does_not_step_forward_when_no_catch_occurred(self):
        fisher = fish.Fisher()
        fisher.sets_camera = False
        fisher.say = lambda _m: None

        # Simulate: prompt seen -> cast succeeds -> wait_for_bite times out (False)
        # -> next look_round returns None (line still out) -> wait_for_lake stops test
        look_results = iter(["prompt", None])

        with mock.patch.object(prompt, "size", return_value=1.03), \
             mock.patch.object(fisher, "look_round", side_effect=lambda _s: next(look_results)), \
             mock.patch.object(fisher, "cast", return_value=True), \
             mock.patch.object(fisher, "wait_for_bite", return_value=False), \
             mock.patch.object(fisher, "step_forward", return_value=False) as step_mock, \
             mock.patch.object(fisher, "wait_for_lake", side_effect=fish.Stopped("done")) as wait_lake_mock:
            with self.assertRaises(fish.Stopped):
                fisher.fish_on()

        step_mock.assert_not_called()
        wait_lake_mock.assert_called_once_with(line_out=True)

    def test_steps_forward_once_after_completed_reel_pushback(self):
        fisher = fish.Fisher()
        fisher.sets_camera = False
        fisher.say = lambda _m: None

        # Simulate: prompt seen -> cast -> bite! -> reel returns True (played bar)
        # -> next look_round returns None (pushed back by catch) -> step_forward succeeds -> stop
        calls = []

        def fake_look(_s):
            calls.append("look")
            if len(calls) == 1:
                return "prompt"
            if len(calls) == 2:
                return None
            raise fish.Stopped("done")

        with mock.patch.object(prompt, "size", return_value=1.03), \
             mock.patch.object(fisher, "look_round", side_effect=fake_look), \
             mock.patch.object(fisher, "cast", return_value=True), \
             mock.patch.object(fisher, "wait_for_bite", return_value=True), \
             mock.patch.object(fisher, "reel", return_value=True), \
             mock.patch.object(fisher, "step_forward", return_value=True) as step_mock:
            with self.assertRaises(fish.Stopped):
                fisher.fish_on()

        step_mock.assert_called_once()

    def test_wait_for_lake_stays_passive_when_truly_away_from_lake(self):
        fisher = fish.Fisher()
        fisher.say = lambda _m: None
        prompts = iter([False, True, True, True])
        with mock.patch.object(fisher, "wait"), \
             mock.patch.object(fisher, "open_present", return_value=False), \
             mock.patch.object(fisher, "maybe_anti_afk", return_value=False), \
             mock.patch.object(fisher, "prompt", side_effect=lambda: next(prompts)), \
             mock.patch.object(fisher, "watch_area") as watch_area_mock:
            result = fisher.wait_for_lake(line_out=False)
        self.assertEqual(result, "prompt")
        watch_area_mock.assert_not_called()

    def test_wait_for_lake_catches_late_bite_only_when_line_out(self):
        fisher = fish.Fisher()
        messages = []
        fisher.say = messages.append
        with mock.patch.object(fisher, "wait"), \
             mock.patch.object(fisher, "open_present", return_value=False), \
             mock.patch.object(fisher, "maybe_anti_afk", return_value=False), \
             mock.patch.object(fisher, "prompt", return_value=False), \
             mock.patch.object(fisher, "watch_area", return_value=(None, 1080)), \
             mock.patch.object(fish.bite, "BiteWatch") as watch_cls:
            # Single-frame flash ignored, two consecutive frames accepted
            watch_cls.return_value.see.side_effect = [True, False, True, True]
            result = fisher.wait_for_lake(line_out=True)
        self.assertEqual(result, "bite")
        self.assertTrue(any("Line still out" in m for m in messages))

    def test_no_step_forward_when_reel_saw_no_fish_bar(self):
        fisher = fish.Fisher()
        fisher.sets_camera = False
        fisher.say = lambda _m: None
        look_results = iter(["prompt", None])
        with mock.patch.object(prompt, "size", return_value=1.03), \
             mock.patch.object(fisher, "look_round", side_effect=lambda _s: next(look_results)), \
             mock.patch.object(fisher, "cast", return_value=True), \
             mock.patch.object(fisher, "wait_for_bite", return_value=True), \
             mock.patch.object(fisher, "reel", return_value=False), \
             mock.patch.object(fisher, "step_forward") as step_mock, \
             mock.patch.object(fisher, "wait_for_lake", side_effect=fish.Stopped("done")):
            with self.assertRaises(fish.Stopped):
                fisher.fish_on()
        step_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
