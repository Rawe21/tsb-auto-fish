import sys
import os
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

if sys.platform == "win32":
    raise unittest.SkipTest("X11 input tests are Linux-only")

import inputs
import x11


class TestInputs(unittest.TestCase):
    def setUp(self):
        if hasattr(inputs, "_keycodes"):
            inputs._keycodes.clear()

    def test_keycode_for_resolves_via_x11_and_caches(self):
        with mock.patch.object(x11, "display", return_value=123), \
             mock.patch.object(x11.X, "XKeysymToKeycode", return_value=42) as lookup:
            self.assertEqual(inputs.keycode_for(inputs.XK_E, inputs.KEY_E), 42)
            self.assertEqual(inputs.keycode_for(inputs.XK_E, inputs.KEY_E), 42)
            lookup.assert_called_once_with(123, inputs.XK_E)

    def test_keycode_for_falls_back_when_x11_returns_zero_and_does_not_cache(self):
        with mock.patch.object(x11, "display", return_value=123), \
             mock.patch.object(x11.X, "XKeysymToKeycode", side_effect=[0, 38]):
            self.assertEqual(inputs.keycode_for(inputs.XK_W, inputs.KEY_W), inputs.KEY_W)
            self.assertEqual(inputs.keycode_for(inputs.XK_W, inputs.KEY_W), 38)

    def test_keycode_for_falls_back_on_no_display(self):
        with mock.patch.object(x11, "display", side_effect=x11.NoDisplay("no x11")):
            self.assertEqual(inputs.keycode_for(inputs.XK_SPACE, inputs.KEY_SPACE), inputs.KEY_SPACE)

    def test_e_and_w_helpers_route_through_keycode_for(self):
        events = []
        with mock.patch.object(inputs, "_key", side_effect=lambda code, down: events.append((code, down))), \
             mock.patch.object(inputs, "keycode_for", side_effect=[51, 51, 52, 52]):
            inputs.e_down()
            inputs.e_up()
            inputs.w_down()
            inputs.w_up()
        self.assertEqual(events, [(51, 1), (51, 0), (52, 1), (52, 0)])

    def test_tap_space_presses_and_releases_space(self):
        events = []
        with mock.patch.object(inputs, "_key", side_effect=lambda code, down: events.append((code, down))), \
             mock.patch.object(inputs, "keycode_for", return_value=65), \
             mock.patch.object(inputs.time, "sleep") as sleep_mock:
            inputs.tap_space(hold=0.05)
        self.assertEqual(events, [(65, 1), (65, 0)])
        sleep_mock.assert_called_once_with(0.05)

    def test_tap_space_releases_space_even_if_sleep_raises(self):
        events = []
        with mock.patch.object(inputs, "_key", side_effect=lambda code, down: events.append((code, down))), \
             mock.patch.object(inputs, "keycode_for", return_value=65), \
             mock.patch.object(inputs.time, "sleep", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                inputs.tap_space(hold=0.05)
        self.assertEqual(events, [(65, 1), (65, 0)])


if __name__ == "__main__":
    unittest.main()
