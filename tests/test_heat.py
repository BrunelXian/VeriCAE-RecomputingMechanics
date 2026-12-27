"""B02 regression tests using only local files and the standard library."""
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

from src.heat import solve, reference, compare


CASE = json.loads((Path(__file__).resolve().parents[1] / "inputs" / "B02.json").read_text("utf8"))
BASE = CASE["params"]


class HeatTests(unittest.TestCase):
    def test_frozen_observables_and_json(self):
        actual, ref = solve(BASE, CASE["n"]), reference(BASE)
        checks = compare(actual, ref, CASE)
        self.assertEqual(len(checks), 7)
        for key, check in checks.items():
            self.assertEqual(set(check), {"observed", "reference", "abs_error", "limit", "ok"})
            self.assertEqual(actual["units"][key], CASE["units"][key])
            self.assertTrue(check["ok"], check)
        for k, expected in dict(T_right=330, flux_left=4000, flux_right=2000, balance=0).items():
            self.assertAlmostEqual(ref[k], expected)
            self.assertAlmostEqual(actual[k], expected)
        self.assertAlmostEqual(checks["max_mid_error"]["observed"], 0.05859375)
        self.assertEqual(checks["balance"]["limit"], CASE["atol"])
        for data in (actual, ref, checks):
            self.assertEqual(json.loads(json.dumps(data, allow_nan=False)), data)

    def test_paths_do_not_call_each_other_or_share_output(self):
        with patch("src.heat.reference", side_effect=AssertionError):
            actual = solve(BASE, 1)
        with patch("src.heat.solve", side_effect=AssertionError), \
             patch("src.heat._temperatures", side_effect=AssertionError):
            ref = reference(BASE)
        self.assertEqual(actual["T_right"], ref["T_right"])
        ref["units"]["balance"] = "W"
        ref["params"]["k"] = 123
        self.assertEqual(actual["units"]["balance"], "W/m²")
        self.assertEqual(BASE["k"], 10)

    def test_quadratic_midpoint_convergence(self):
        params = dict(BASE, L=0.173, k=11.42, h=26.3, q=8911.2, T_inf=349.37)
        ref = reference(params)
        previous = None
        for n in (1, 2, 4, 8, 16, 32, 64):
            raw = solve(params, n)
            checks = compare(raw, ref, dict(CASE, params=params, n=n))
            self.assertTrue(all(c["ok"] for c in checks.values()), checks)
            measured = checks["max_mid_error"]["observed"]
            predicted = params["q"] * (params["L"] / n)**2 / (8 * params["k"])
            self.assertAlmostEqual(measured, predicted, delta=2e-11)
            if previous is not None:
                self.assertAlmostEqual(previous / measured, 4.0, delta=1e-7)
            previous = measured

    def test_zero_generation_and_signed_heat_transport(self):
        for ambient in (290, 310, 372.75):
            p = dict(BASE, T_inf=ambient, q=0)
            transfer = (p["T_left"] - ambient) / (p["L"] / p["k"] + 1 / p["h"])
            numerical = solve(p, 11)
            for data in (numerical, reference(p)):
                self.assertAlmostEqual(data["flux_left"], -transfer)
                self.assertAlmostEqual(data["flux_right"], transfer)
                self.assertAlmostEqual(data["T_right"], ambient + transfer / p["h"])
            for x, temp in zip(numerical["mesh"]["x_m"], numerical["temperature_K"], strict=True):
                self.assertAlmostEqual(temp, p["T_left"] - transfer * x / p["k"])
            checks = compare(numerical, reference(p), dict(CASE, params=p, n=11))
            self.assertTrue(all(c["ok"] for c in checks.values()), checks)
            self.assertEqual(checks["max_mid_error"]["limit"], CASE["atol"])

    def test_reconstruct_local_and_global_balance_from_export(self):
        for n in (1, 7, 31):
            data = json.loads(json.dumps(solve(BASE, n), allow_nan=False))
            dx = BASE["L"] / n
            t = data["temperature_K"]
            self.assertEqual(len(t), n + 1)
            self.assertEqual(t[0], BASE["T_left"])
            g = BASE["k"] / dx
            load = BASE["q"] * dx
            flux = [g * (t[i] - t[i + 1]) for i in range(n)]
            for f, exported in zip(flux, data["element_flux_W_m2"], strict=True):
                self.assertAlmostEqual(f, exported, delta=1e-9)
            right = BASE["h"] * (t[-1] - BASE["T_inf"])
            self.assertAlmostEqual(data["flux_left"], -flux[0] + load / 2, delta=1e-9)
            self.assertAlmostEqual(data["flux_right"], right, delta=1e-9)
            self.assertAlmostEqual(data["flux_left"] + right, load * n, delta=1e-9)
            residual = [flux[i] - flux[i - 1] - load for i in range(1, n)]
            residual.append(right - flux[-1] - load / 2)
            for r, exported in zip(residual, data["free_residual_W_m2"], strict=True):
                self.assertAlmostEqual(r, exported, delta=1e-9)
                self.assertAlmostEqual(r, 0, delta=1e-9)

    def test_balanced_but_wrong_conductivity_fails(self):
        altered = solve(dict(BASE, k=20), CASE["n"])
        checks = compare(altered, reference(BASE), CASE)
        failed = {k for k, c in checks.items() if not c["ok"]}
        self.assertEqual(failed, {"T_right", "flux_left", "flux_right", "max_node_error", "max_mid_error"})

    def test_interior_change_does_not_hide_behind_exact_boundary_data(self):
        altered = solve(BASE, CASE["n"])
        altered["temperature_K"][6] -= 1
        checks = compare(altered, reference(BASE), CASE)
        self.assertTrue(checks["T_right"]["ok"])
        self.assertFalse(checks["max_node_error"]["ok"])
        self.assertFalse(checks["max_mid_error"]["ok"])

    def test_invalid_inputs(self):
        for fn in (solve, reference):
            for key in BASE:
                for value in (False, "2", None, -0.1, math.inf, math.nan, 10**400):
                    with self.assertRaises(ValueError):
                        fn({**BASE, key: value})
                if key != "q":
                    with self.assertRaises(ValueError):
                        fn({**BASE, key: 0})
                missing = BASE.copy()
                missing.pop(key)
                with self.assertRaises(ValueError):
                    fn(missing)
            for params in (None, [], dict(BASE, kappa=16), dict(BASE, q=1e308, L=1e100)):
                with self.assertRaises(ValueError):
                    fn(params)
        for n in (0, -1, False, 16.0, 4097):
            with self.assertRaises(ValueError):
                solve(BASE, n)

    def test_reject_mismatched_reference_mesh_units_and_tolerance(self):
        raw, ref = solve(BASE, CASE["n"]), reference(BASE)
        for case in (dict(CASE, n=4), dict(CASE, params=dict(BASE, h=27)),
                     dict(CASE, atol=-1), dict(CASE, rtol=math.nan),
                     dict(CASE, units=dict(CASE["units"], T_right="°C"))):
            with self.assertRaises(ValueError):
                compare(raw, ref, case)
        raw["temperature_K"][2] = math.nan
        with self.assertRaises(ValueError):
            compare(raw, ref, CASE)


if __name__ == "__main__":
    unittest.main()
