"""Run with python -m unittest film.map.test_chart. No base frames are required."""

import argparse
from hashlib import sha256
import unittest

import numpy as np

from . import FIRST, LAST
from .__main__ import frame_list
from .camera import ALONG, ORIGIN, UP, to_pixel
from .composite import prop_samples
from .lettering import build_artwork


class ChartTest(unittest.TestCase):
    def test_edit(self):
        self.assertEqual((FIRST, LAST), (1773, 1883))
        self.assertEqual(frame_list("1773,1819,1819,1883"), [1773, 1819, 1883])
        for invalid in ("1772", "1884", "1773,", "", "K.S1"):
            with self.subTest(invalid=invalid), self.assertRaises(argparse.ArgumentTypeError):
                frame_list(invalid)

    def test_artwork(self):
        art = build_artwork()
        for layer, expected in (
            ("original", "90046d0ca0a1485b6405bb25d68ff01ae75f6a3ca9e285f61b29460e732be87a"),
            ("ink", "ce79ac6dd6f00c70b5664a4119f960f922e7ee567f02c49edc974b8080b3d90f"),
            ("arrows", "42ec7b8dace9070837a60266a6be321cb2175d9f29282ad3aa71172861f055b0"),
            ("scan", "e2a41cb192d0744be8fef70fafbb5e20962c194a7c33ab8fe46d379a51f7e64c"),
        ):
            with self.subTest(layer=layer):
                self.assertEqual(sha256(getattr(art, layer)).hexdigest(), expected)

    def test_arrow_track(self):
        ends = (
            np.array([[8, 49.1], [30, 49.1], [4, 1.4], [23, 1.4]]) @ np.array([ALONG, UP]) + ORIGIN
        )
        anchors = {
            1773: [
                [2126.01609525, 596.68178096],
                [2321.76683085, 531.12700239],
                [2566.94945986, 766.55787381],
                [2736.63275598, 718.81479989],
            ],
            1819: [
                [1568.58181543, 797.07352660],
                [1796.09805554, 720.47080808],
                [2002.02887988, 997.87647776],
                [2202.42967871, 939.36973809],
            ],
            1883: [
                [627.22639674, 1135.48087336],
                [913.62267534, 1038.33493615],
                [1032.48757298, 1394.87554194],
                [1291.36233792, 1315.51957620],
            ],
        }
        for frame in range(FIRST, LAST + 1):
            xy = to_pixel(frame, ends)
            if frame in anchors:
                np.testing.assert_allclose(xy, anchors[frame], atol=1e-7, rtol=0)
            directions = xy[1::2] - xy[::2]
            self.assertTrue(np.all(directions[:, 0] > 0))
            self.assertTrue(np.all(directions[:, 1] < 0))
            self.assertGreater(directions[0] @ directions[1], 0)
            props = {name for name, _ in prop_samples(frame)}
            self.assertTrue({"watch", "hinge", "point"}.issubset(props))
            self.assertEqual("pencil" in props, frame >= 1806)
