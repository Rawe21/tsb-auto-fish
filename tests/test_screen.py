import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import screen


class TestToRgb(unittest.TestCase):
    def test_common_masks_turn_bgra_into_rgb(self):
        raw = bytes([10, 20, 30, 0, 40, 50, 60, 0])       # B, G, R, pad for two pixels
        img = screen.to_rgb(raw, 2, 1, 8, (0xff0000, 0xff00, 0xff))
        self.assertEqual(img.tolist(), [[[30, 20, 10], [60, 50, 40]]])

    def test_ten_bit_masks_keep_the_top_eight_bits(self):
        masks = (0x3ff00000, 0x000ffc00, 0x000003ff)
        pixels = np.array([(0x3ff << 20) | (0x200 << 10) | 0x100,
                           (0x000 << 20) | (0x3ff << 10) | 0x000], dtype=np.uint32)
        img = screen.to_rgb(pixels.tobytes(), 2, 1, 8, masks)
        self.assertEqual(img.tolist(), [[[255, 128, 64], [0, 255, 0]]])


if __name__ == "__main__":
    unittest.main()
