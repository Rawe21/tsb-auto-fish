import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import bite


class TestBiteOverRedHairAndFog(unittest.TestCase):
    def _base_frame(self, h=583, w=384):
        # Grey-blue winter ice background + dark crimson hair block matching user's F8 screenshot
        img = np.full((h, w, 3), (138, 145, 152), dtype=np.uint8)
        img[360:490, 130:236] = (140, 30, 28)
        return img

    def test_detects_fog_tinted_exclamation_requiring_dot_bridge_at_1080p_and_4k(self):
        for view_h, scale in ((1080, 1), (2160, 2)):
            watch = bite.BiteWatch(ease=0)
            base = self._base_frame(h=583 * scale, w=384 * scale)
            for _ in range(5):
                self.assertFalse(watch.see(base, view_h))

            # Bar alone (30*scale x 12*scale -> 90*scale^2 half-res px) is BELOW smallest (~101*scale^2),
            # so bridging across the 6*scale px gap to the dot (12*scale x 12*scale) is required!
            frame = base.copy()
            y0, x0 = 352 * scale, 177 * scale
            frame[y0:y0 + 30 * scale, x0:x0 + 12 * scale] = (232, 63, 66)
            frame[y0 + 36 * scale:y0 + 48 * scale, x0:x0 + 12 * scale] = (232, 63, 66)

            first = watch.see(frame, view_h)
            second = watch.see(frame, view_h)
            self.assertTrue(first or second, f"Missed bridged '!' at {view_h}p")

    def test_bridge_vertical_leaves_zero_orphan_pixels_on_wider_gaps(self):
        mask = np.zeros((20, 5), dtype=bool)
        mask[2:4, 2] = True
        mask[9:11, 2] = True   # gap of 5 rows (rows 4..8) > gap=3
        closed = bite._bridge_vertical(mask, gap=3)
        np.testing.assert_array_equal(closed, mask)

    def test_does_not_false_trigger_on_static_red_hair_and_small_sparks(self):
        watch = bite.BiteWatch(ease=2)
        base = self._base_frame()
        for _ in range(5):
            self.assertFalse(watch.see(base, 1080))

        # Small round orange-red spark next to hair (8x8 square)
        spark = base.copy()
        spark[380:388, 245:253] = (240, 70, 50)
        self.assertFalse(watch.see(spark, 1080))
        self.assertFalse(watch.see(spark, 1080))


if __name__ == "__main__":
    unittest.main()
