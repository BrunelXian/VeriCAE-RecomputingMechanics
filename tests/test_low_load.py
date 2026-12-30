"""Solver-free controls for two inverse cantilever fits."""
from math import inf, nan, nextafter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from tools import low_load as low


class LowLoadTest(unittest.TestCase):
    def test_same_five_degree_state(self):
        readings = low.replay()
        self.assertEqual(len(readings), 19)
        point = low.witness(readings)
        self.assertEqual(point.angle, low.ANGLE)
        self.assertAlmostEqual(point.q, .1750214708173277, places=14)
        # Archived independent evaluation, tolerance in percentage points.
        self.assertAlmostEqual(point.horizontal, .40503353087778386, delta=1e-10)
        self.assertAlmostEqual(point.vertical, .4321912359672446, delta=1e-10)
        self.assertLess(point.q, .353003)
        self.assertTrue(all(low.exceeds(e) for e in point[2:]))
        self.assertTrue(all(not low.exceeds(e) for e in readings[-1][2:]))

    def test_bound_uses_unrounded_magnitude(self):
        for sign in (1, -1):
            self.assertFalse(low.exceeds(sign * .4))
            self.assertTrue(low.exceeds(sign * nextafter(.4, inf)))
        for invalid in (inf, -inf, nan):
            with self.assertRaises(ValueError):
                low.exceeds(invalid)

    def test_undefined_and_out_of_range(self):
        for state in ((0, 1, 0), (-1, .9, .1), (inf, .9, .1),
                      (.1, .05, .99), (.1, .99, .85), (.1, nan, .1)):
            with self.subTest(state=state), self.assertRaises(ValueError):
                low.errors(*state)

    def test_wrong_or_missing_witness(self):
        point = low.witness(low.replay())
        for readings in ([], [point, point], [point._replace(horizontal=.4)],
                         [point._replace(q=low.FIRST_ROW)]):
            with self.assertRaises(ValueError):
                low.witness(readings)

    def test_single_byte_input_change(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "other.csv"
            data = low.DATA.read_bytes()
            altered = data.replace(b"0.17502147", b"0.17502148", 1)
            self.assertEqual(sum(a != b for a, b in zip(data, altered, strict=True)), 1)
            path.write_bytes(altered)
            with self.assertRaisesRegex(ValueError, "changed low-load input"):
                low.replay(path)

    def test_bilingual_figure_geometry_and_bytes(self):
        readings = low.replay()
        low.figures(readings, low.ROOT / "docs/figures")
        geometry = []
        for lang in ("en", "zh-CN"):
            root = ET.fromstring(low.chart(readings, lang))
            self.assertEqual(root.attrib["lang"], lang)
            self.assertEqual(root.attrib["viewBox"], "0 0 960 400")
            for value in ("0.405034%", "0.432191%", "0.40", "q = 0.353003"):
                self.assertIn(value, "".join(root.itertext()))
            paths = [element.attrib["points"].split() for element in root.findall(".//{*}polyline")]
            self.assertEqual([len(p) for p in paths], [19, 19])
            geometry.append(paths)
            for curve in paths:
                x, y = map(float, curve[8].split(","))
                self.assertLess(x, 96 + 2050 * low.FIRST_ROW)
                self.assertLess(y, 171)  # Above the 0.4% line in the SVG coordinate system.
        self.assertEqual(geometry[0], geometry[1])

    def test_write_check_and_detect_stale_figure(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            readings = low.replay()
            low.figures(readings, root, write=True)
            low.figures(readings, root)
            path = root / "low-load.zh-CN.svg"
            path.write_bytes(path.read_bytes().replace(b"0.432191", b"0.432190"))
            with self.assertRaisesRegex(ValueError, "low-load.zh-CN.svg"):
                low.figures(readings, root)


if __name__ == "__main__":
    unittest.main()
