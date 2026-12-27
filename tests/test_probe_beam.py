"""Independent static checks for the B01 polynomial beam probe."""

import json
import unittest
from decimal import Decimal
from fractions import Fraction as F

from src.probe_beam import solve


B01 = {"L": 1000, "b": 20, "h": 40, "E": 210000, "q": 1}
DEGREE_8 = ("0.35", -2, "4.3", -1, ".005", 0, 1, -3, "1.52")


def analytical(params, factors, translation, rotation):
    """Integrate EI w'''' = q(x) from the free end, then from the root.

    For a monomial s^k, the dimensionless curvature at s=x/L is
    1/(k+2) - s/(k+1) + s^(k+2)/[(k+1)(k+2)].
    No shape functions, assembled loads or finite-element matrices enter.
    """
    length, b, h, modulus, q = (F(str(params[key])) for key in ("L", "b", "h", "E", "q"))
    coefficients = [F(str(value)) for value in factors]
    inertia = b * h**3 / 12
    force = q * length * sum(c / (k+1) for k, c in enumerate(coefficients))
    moment = q * length**2 * sum(c / (k+2) for k, c in enumerate(coefficients))
    root_w = F(0) if translation is None else force / F(str(translation))
    root_theta = F(0) if rotation is None else moment / F(str(rotation))

    def at(s):
        w = root_w + s * length * root_theta
        theta = root_theta
        for k, c in enumerate(coefficients):
            t = q * length**3 * c / (modulus * inertia)
            d = (k+1) * (k+2) * (k+3)
            theta += t * (s / (k+2) - s**2 / (2*(k+1)) + s**(k+3) / d)
            w += length * t * (s**2 / (2*(k+2)) - s**3 / (6*(k+1))
                               + s**(k+4) / (d*(k+4)))
        return w, theta

    return inertia, force, moment, at


class ProbeBeamTests(unittest.TestCase):
    def check_case(self, params, n, factors=(1,), translation=None, rotation=None):
        result = solve(params, n, factors, translation, rotation)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        exact = result["exact"]
        inertia, force, moment, at = analytical(params, factors, translation, rotation)
        for field, expected in (("I", inertia), ("force", abs(force)), ("moment", abs(moment)),
                                ("tip", abs(at(F(1))[0]))):
            self.assertEqual(F(exact[field]), expected)
            self.assertEqual(result[field], float(expected))
        self.assertEqual(F(exact["reactions"]["force_N"]), -force)
        self.assertEqual(F(exact["reactions"]["moment_N_mm"]), -moment)
        self.assertEqual(F(exact["loads"]["total_force_N"]), force)
        self.assertEqual(F(exact["loads"]["moment_about_root_N_mm"]), moment)
        self.assertEqual(result["mesh"]["n"], n)
        self.assertEqual(len(exact["displacements"]), n + 1)
        for i, row in enumerate(exact["displacements"]):
            self.assertEqual(row["node"], i)
            self.assertEqual(F(exact["mesh"]["x_mm"][i]), F(str(params["L"])) * i / n)
            w, theta = at(F(i, n))
            self.assertEqual((F(row["w_mm"]), F(row["theta_rad"])), (w, theta))
            self.assertEqual(result["displacements"][i],
                             {"node": i, "w_mm": float(w), "theta_rad": float(theta)})
        self.assertEqual(exact["residuals"], {
            "free_force_max_N": "0", "free_moment_max_N_mm": "0",
            "force_balance_N": "0", "moment_balance_N_mm": "0",
        })
        return exact

    def test_uniform_closed_form_and_single_element_loads(self):
        baseline = solve(B01)
        self.assertEqual(baseline["mesh"]["n"], 8)
        self.assertEqual(baseline["exact"]["tip"], "625/112")
        self.assertEqual(baseline["exact"]["I"], "320000/3")
        self.assertEqual((baseline["force"], baseline["moment"]), (1000, 500000))
        self.assertEqual(self.check_case(B01, 8), baseline["exact"])
        one = self.check_case(B01, 1)
        self.assertEqual(one["loads"]["nodal"], [
            {"node": 0, "force_N": "500", "moment_N_mm": "250000/3"},
            {"node": 1, "force_N": "500", "moment_N_mm": "-250000/3"},
        ])

    def test_every_supported_mesh_with_degree_eight(self):
        params = dict(B01, L="123.45", b=Decimal("3.876"), h=0.7, q="2.28e-2", E="9300.1")
        for n in range(1, 33):
            with self.subTest(n=n):
                self.check_case(params, n, DEGREE_8, "1025.125", Decimal("6320.025"))

    def test_all_four_root_conditions_and_monomials(self):
        for translation in (None, "0.001"):
            for rotation in (None, "1.25e29"):
                for k in range(9):
                    with self.subTest(translation=translation, rotation=rotation, k=k):
                        self.check_case(B01, 5, [0]*k + [1], translation, rotation)

    def test_consistent_loads_by_virtual_work(self):
        # Cubic global virtual displacements v=(x/L)^r are represented exactly.
        # Integrate q*v analytically and compare to nodal forces AND couples.
        for n in (1, 7, 32):
            loads = solve(B01, n, DEGREE_8)["exact"]["loads"]["nodal"]
            self.assertEqual(len(loads), n + 1)
            for r in range(4):
                work = F(0)
                for i, row in enumerate(loads):
                    s = F(i, n)
                    derivative = r * s**(r - 1) / B01["L"] if r else 0
                    work += F(row["force_N"]) * s**r + F(row["moment_N_mm"]) * derivative
                integral = B01["L"] * sum(F(str(c)) / (k + r + 1)
                                           for k, c in enumerate(DEGREE_8))
                self.assertEqual(work, integral)

    def test_signed_and_zero_resultants(self):
        for factors in ((0,), (-1,), (-0.5, 1), (1, "-1.5")):
            self.check_case(B01, 3, factors, 1000, 20000)
        self.check_case(dict(B01, q=-1), 11, DEGREE_8)
        self.check_case(dict(B01, q=0), 2, DEGREE_8)

    def test_decimal_difference_below_float_precision(self):
        perturbation = "1.000000000000000000000000000001"
        a = self.check_case(B01, 2)
        b = self.check_case(dict(B01, q=perturbation), 2)
        self.assertEqual(F(b["tip"]) - F(a["tip"]), F(a["tip"]) / 10**30)
        self.assertEqual(float(F(b["tip"])), float(F(a["tip"])))
        self.assertEqual(solve(dict(B01, q=0.1))["exact"]["force"], "100")

    def test_identical_end_data_can_hide_load_variation(self):
        # 1 + P4(2s-1)/2 has unchanged moments through order three.
        factors = ("1.5", -10, 45, -70, 35)
        a = self.check_case(B01, 8)
        b = self.check_case(B01, 8, factors)
        for key in ("force", "moment", "tip"):
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["displacements"][-1], b["displacements"][-1])
        self.assertNotEqual(a["displacements"][4]["w_mm"], b["displacements"][4]["w_mm"])
        self.assertEqual(solve(B01, 1)["exact"]["loads"]["nodal"],
                         solve(B01, 1, factors)["exact"]["loads"]["nodal"])

    def test_distinct_springs_can_give_the_same_tip(self):
        a = self.check_case(B01, 8, translation=10**6)
        b = self.check_case(B01, 8, rotation=5 * 10**11)
        for key in ("force", "moment", "tip"):
            self.assertEqual(a[key], b[key])
        self.assertNotEqual(a["displacements"][0], b["displacements"][0])

    def test_invalid_inputs(self):
        for n in (0, 33, 1.5, True):
            with self.assertRaises(ValueError):
                solve(B01, n)
        for f in ((), [1]*10, "1", [True], ["nan"], [float("inf")], ["1/0"]):
            with self.assertRaises(ValueError):
                solve(B01, factors=f)
        for key in ("translation", "rotation"):
            for k in (0, -1, "NaN", False):
                with self.assertRaises(ValueError):
                    solve(B01, **{key: k})
        for params in ({}, dict(B01, E=0), dict(B01, L=-1), dict(B01, b=None),
                       dict(B01, h="0"), dict(B01, q=Decimal("NaN"))):
            with self.assertRaises(ValueError):
                solve(params)


if __name__ == "__main__":
    unittest.main()
