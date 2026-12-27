"""Regression and mechanical invariants for the controlled engineering beam."""
import json
import math
import unittest
from unittest.mock import patch

from src.beam import compare_field, reference, solve


BASE = {"L": 1000, "b": 20, "h": 40, "E": 210000, "q": 1}


class BeamTests(unittest.TestCase):
    def close(self, actual, expected, tol=1e-12):
        self.assertTrue(math.isclose(actual, expected, rel_tol=tol), (actual, expected))

    def test_closed_form_values_and_units(self):
        expected = {
            "I": 320000 / 3, "tip": 625 / 112, "force": 1000, "moment": 500000,
        }
        for run in (reference(BASE), solve(BASE)):
            self.assertEqual(run["units"], {"I": "mm^4", "tip": "mm", "force": "N", "moment": "N*mm"})
            for key, value in expected.items():
                self.close(run[key], value)

    def test_paths_do_not_call_each_other(self):
        with patch("src.beam.reference", side_effect=AssertionError):
            calculated = solve(BASE)
        with patch("src.beam.solve", side_effect=AssertionError), \
             patch("src.beam._assemble", side_effect=AssertionError):
            target = reference(BASE)
            self.assertGreater(compare_field(BASE, calculated)["max_abs_mm"], 0)
        self.close(calculated["tip"], target["tip"])

    def test_irregular_parameters(self):
        params = dict(L=787.17, b=11.2, h=31.9, q=0.161, E=68900.1)
        target = reference(params)
        for n in (1, 3, 7, 37):
            with self.subTest(n=n):
                run = solve(params, n)
                for key in ("I", "tip", "force", "moment"):
                    self.close(run[key], target[key])
                for x, node in zip(run["mesh"]["x_mm"], run["displacements"]):
                    r = x / params["L"]
                    self.close(node["w_mm"], target["tip"] * r**2 * (6 - 4*r + r*r) / 3)
                    self.close(node["theta_rad"], 4*target["tip"] * (1 - (1-r)**3) / (3*params["L"]))
                self.assertTrue(run["residuals"]["free_exact_zero"])

    def test_equivalent_loads_and_support(self):
        n = 7
        run = solve(BASE, n)
        ell = BASE["L"] / n
        self.assertEqual(run["mesh"]["elements"], [[i, i + 1] for i in range(n)])
        self.assertEqual(run["mesh"]["clamped_dofs"], [0, 1])
        self.assertEqual(run["displacements"][0], {"node": 0, "w_mm": 0, "theta_rad": 0})
        for i, load in enumerate(run["loads"]):
            self.close(load["force_N"], ell / 2 if i in (0, n) else ell)
            self.close(load["moment_Nmm"], {0: 1, n: -1}.get(i, 0) * ell**2 / 12)
        total_force = sum(load["force_N"] for load in run["loads"])
        total_moment = sum(
            x * load["force_N"] + load["moment_Nmm"]
            for x, load in zip(run["mesh"]["x_mm"], run["loads"])
        )
        residual = run["residuals"]
        self.close(total_force, -residual["signed_root_force_N"])
        self.close(total_moment, -residual["signed_root_moment_Nmm"])
        self.assertLess(abs(residual["force_N"]), 1e-9)
        self.assertLess(abs(residual["moment_Nmm"]), 5e-7)
        self.assertEqual(residual["max_free_force_N"], 0)
        self.assertEqual(residual["max_free_moment_Nmm"], 0)

    def test_reassemble_from_json(self):
        # Reconstruct equilibrium directly from exported, rounded physical data.
        result = json.loads(json.dumps(solve(BASE), allow_nan=False))
        k = result["stiffness"]["element_matrix_scaled"]
        scale = result["stiffness"]["scale_N_per_mm"]
        for i in range(4):
            for j in range(4):
                self.assertEqual(k[i][j], k[j][i])
            for mode in ([1, 0, 1, 0], [0, 1, 1, 1]):
                self.assertEqual(sum(a * b for a, b in zip(k[i], mode)), 0)
        nodes = result["displacements"]
        x = result["mesh"]["x_mm"]
        forces = [-p["force_N"] for p in result["loads"]]
        moments = [-p["moment_Nmm"] for p in result["loads"]]
        for i, j in result["mesh"]["elements"]:
            ell = x[j] - x[i]
            d = [nodes[i]["w_mm"], ell*nodes[i]["theta_rad"],
                 nodes[j]["w_mm"], ell*nodes[j]["theta_rad"]]
            ef = [scale * math.fsum(a*b for a, b in zip(row, d)) for row in k]
            forces[i] += ef[0]
            forces[j] += ef[2]
            moments[i] += ell * ef[1]
            moments[j] += ell * ef[3]
        self.close(forces[0], -result["force"])
        self.close(moments[0], -result["moment"])
        self.assertLess(max(map(abs, forces[1:])), 1e-9)
        self.assertLess(max(map(abs, moments[1:])), 5e-7)

    def test_midpoint_converges_even_for_exact_nodal_solution(self):
        previous = None
        for n in (1, 2, 4, 8, 16):
            run = solve(BASE, n)
            observed = compare_field(BASE, run)
            self.assertEqual(len(observed["samples"]), n)
            self.close(observed["max_rel_tip"], 1 / (48 * n**4), 1e-7)
            for i, sample in enumerate(observed["samples"]):
                self.close(sample["x_mm"], (i + 0.5) * BASE["L"] / n)
                self.close(sample["error_mm"], -observed["max_abs_mm"], 1e-7)
            if previous is not None:
                self.close(previous / observed["max_abs_mm"], 16, 1e-7)
            previous = observed["max_abs_mm"]
        with self.assertRaises(ValueError):
            compare_field(dict(BASE, L=999), run)

    def test_parameter_scalings_and_small_load_limit(self):
        baseline = solve(BASE)
        for q in (1e-12, 0.125, 1.28):
            loaded = solve(dict(BASE, q=q))
            for key in ("tip", "force", "moment"):
                self.close(loaded[key], baseline[key] * q)
        taller = solve(dict(BASE, h=BASE["h"] * 1.2))
        self.close(taller["tip"], baseline["tip"] / 1.2**3)
        self.close(taller["I"], baseline["I"] * 1.2**3)
        self.close(taller["force"], baseline["force"])
        self.close(taller["moment"], baseline["moment"])
        self.close(solve(dict(BASE, E=2*BASE["E"]))["tip"], baseline["tip"] / 2)

    def test_dimension_scaling(self):
        # Equivalent geometric scaling in mm, adjusting E and q consistently.
        baseline = solve(BASE)
        s = 0.01
        scaled = solve(dict(L=BASE["L"] * s, b=BASE["b"] * s, h=BASE["h"] * s,
                            E=BASE["E"] / s**2, q=BASE["q"] / s))
        for key, power in {"I": 4, "tip": 1, "force": 0, "moment": 1}.items():
            self.close(scaled[key], baseline[key] * s**power)
        self.close(scaled["displacements"][-1]["theta_rad"], baseline["displacements"][-1]["theta_rad"])

    def test_invalid_inputs(self):
        for fn in (solve, reference):
            for key in BASE:
                missing = BASE.copy()
                missing.pop(key)
                with self.assertRaises(ValueError):
                    fn(missing)
                for value in (True, "2", None, -1, 0, math.nan, math.inf, 10**600):
                    with self.assertRaises(ValueError):
                        fn({**BASE, key: value})
        for n in (0, -1, 2049, True, 8.0):
            with self.assertRaises(ValueError):
                solve(BASE, n)


if __name__ == "__main__":
    unittest.main()
