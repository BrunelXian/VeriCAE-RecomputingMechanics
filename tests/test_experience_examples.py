"""Dimensionless counterexamples. No paper inputs, host calls or numerical solvers."""
from fractions import Fraction as F
import unittest


class Examples(unittest.TestCase):
    def test_rounding_can_reverse_rank(self):
        def gap(reference):
            return abs(8 - reference) - abs(12 - reference)
        self.assertLess(gap(9), 0)
        self.assertGreater(gap(11), 0)
        self.assertEqual(gap(10), 0)
        self.assertLess(gap(F(19, 2)), 0)

    def test_between_samples(self):
        # f has its exact maximum at 1/2, above either sampled endpoint.
        f = lambda x: 4 * x * (1 - x)
        self.assertEqual([f(x) for x in (0, 1)], [0, 0])
        self.assertEqual(f(F(1, 2)), 1)
        # g is defined only on (0,1]. Its supremum 1 is not attained.
        g = lambda x: x * (1 - x) / x
        with self.assertRaises(ZeroDivisionError):
            g(F(0))
        self.assertLess(g(F(1, 2)), F(3, 4))
        self.assertGreater(g(F(1, 8)), F(3, 4))

    def test_inverse_and_common_fit(self):
        # y=1+x. A small measurement change can be large relative to x.
        x, shift = F(1, 100), F(1, 1000)
        self.assertLess(shift / (1 + x), F(1, 1000))
        self.assertEqual(shift / x, F(1, 10))
        self.assertLess(shift / 2, shift / x)
        # Each interval admits a correction. Their intersection can be empty.
        self.assertGreater(max(0, 2), min(1, 3))
        self.assertLessEqual(max(0, 1), min(2, 3))

    def test_shared_history(self):
        # s=a sqrt(t) on the same time scale implies s=2tv for positive t.
        def compatible(s, v, t, half):
            return abs(s - 2*t*v) <= half * (1 + 2*t)
        self.assertTrue(compatible(4, F(1, 2), 4, F(1, 100)))
        self.assertFalse(compatible(4, F(3, 4), 4, F(1, 100)))
        # Errors of two numerical schemes, on two specific grids.
        self.assertEqual([a < b for a, b in [(3, 4), (2, 1)]], [True, False])

    def test_postprocessing_is_not_replication(self):
        field = (2, 5)
        swapped = field[::-1]
        self.assertEqual(sum(field), sum(swapped))
        self.assertNotEqual(list(enumerate(field)), list(enumerate(swapped)))
        self.assertEqual(max(field), max(swapped))
        self.assertEqual((2, 2), (2, 2)[::-1])

    def test_roles_of_digests(self):
        from hashlib import sha256
        ticket = b"input-A"
        job = ticket + b"/program"
        receipt = job + b"/completed"
        def h(data):
            return sha256(data).hexdigest()
        self.assertEqual(len({h(ticket), h(job), h(receipt)}), 3)
        self.assertEqual(h(ticket), h(bytes(ticket)))
        self.assertNotEqual(h(ticket), h(b"input-B"))

    def test_rounded_interval_on_a_limit(self):
        # Exact unitless readings on opposite sides of an exactly representable threshold.
        limit = F("0.125")
        low, high = F("0.12499999999999999999"), F("0.12500000000000000001")
        self.assertEqual([float(x) for x in (low, high)], [float(limit)] * 2)
        self.assertLess(low, limit)
        self.assertGreater(high, limit)
        self.assertFalse(high <= limit)
        self.assertTrue(float(high) <= float(limit))
        self.assertTrue(limit <= limit)
        self.assertFalse(limit < limit)
        self.assertTrue(max(F("0.10"), F("0.11")) < limit)
