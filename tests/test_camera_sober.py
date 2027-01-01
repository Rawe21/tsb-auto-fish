import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import camera


class TestCameraSoberCalibration(unittest.TestCase):
    def test_lower_by_rejects_bogus_large_plank_aliasing_angle(self):
        # 32.5 deg for a 40px drag produced 56px in screenshot 1, leaving camera 70 deg overhead
        px = camera.lower_by(32.5)
        self.assertGreaterEqual(px, 150)

    def test_lower_by_rejects_tiny_noisy_angle_instead_of_dragging_1000px(self):
        # 2.0 deg for a 40px drag (0.05 deg/px) is noise and must fall back to USUAL (~210px), not >1000px
        px = camera.lower_by(2.0)
        self.assertLessEqual(px, 370)
        self.assertGreaterEqual(px, 150)

    def test_lower_by_honors_valid_1x_and_2x_hidpi_angles(self):
        # 10 deg / 40px = 0.25 deg/px (Sober 1x); 24 deg / 40px = 0.60 deg/px (2x HiDPI)
        self.assertEqual(camera.lower_by(10.0), round(camera.LOWER / (0.25 * camera.HEIGHT_SHARE)))
        self.assertEqual(camera.lower_by(24.0), round(camera.LOWER / (0.60 * camera.HEIGHT_SHARE)))

    def test_default_lower_by_lowers_enough_for_1x_sober_display(self):
        px = camera.lower_by(None)
        self.assertGreaterEqual(px, 150)


if __name__ == "__main__":
    unittest.main()
