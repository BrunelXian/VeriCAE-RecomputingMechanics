"""Static Euler–Bernoulli benchmark. Consistent units: N, mm, rad.

Positive transverse displacement is along the uniform load, positive rotation
is dw/dx. The reported force and moment are magnitudes. Their signed values
are available in residuals. No comparison target is used in solve().
"""
from collections.abc import Mapping
from fractions import Fraction
from math import isfinite, sqrt


_UNITS = {"I": "mm^4", "tip": "mm", "force": "N", "moment": "N*mm"}
# Element coordinates [w_i, ell*theta_i, w_j, ell*theta_j] all have unit mm.
# This scaling pulls EI/ell^3 out of the matrix and q*ell/12 out of the load.
_K = (
    (12, 6, -12, 6),
    (6, 4, -6, 2),
    (-12, -6, 12, -6),
    (6, 2, -6, 4),
)
_F = (6, 1, 6, -1)


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a positive number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is outside floating point range") from exc
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return number


def _parameters(params):
    if not isinstance(params, Mapping):
        raise ValueError("expected an object with L, b, h, E, q")
    return tuple(_positive(params.get(name), name) for name in ("L", "b", "h", "E", "q"))


def reference(params):
    """Closed-form values under full-span uniform loading, independent of FE."""
    length, b, h, E, q = _parameters(params)
    inertia = _positive(b * h * h * h / 12, "I")
    tip = q * length * length * length * length / _positive(8 * E * inertia, "8EI")
    return {
        "I": inertia,
        "tip": _positive(tip, "tip"),
        "force": _positive(q * length, "force"),
        "moment": _positive(q * length * length / 2, "moment"),
        "units": _UNITS.copy(),
    }


def _assemble(n):
    size = 2 * (n + 1)
    rows = [{} for _ in range(size)]
    rhs = [0] * size
    for e in range(n):
        for i in range(4):
            row = rows[2 * e + i]
            rhs[2 * e + i] += _F[i]
            for j in range(4):
                col = 2 * e + j
                row[col] = row.get(col, 0) + _K[i][j]
    return rows, rhs


def _clamped_ldlt(rows, rhs):
    """Solve the free block by exact banded LDLᵀ, preserving the assembled rows."""
    size = len(rhs)
    lower = [{} for _ in rows]  # Unit diagonal is implicit.
    diag = [Fraction(0)] * size
    u = [Fraction(0)] * size
    # Omit w_0 and theta_0. Symmetric elimination preserves half-bandwidth 3.
    for i in range(2, size):
        for j in range(max(2, i - 3), i):
            cross = sum(lik * diag[k] * lower[j].get(k, 0) for k, lik in lower[i].items())
            lower[i][j] = (rows[i].get(j, 0) - cross) / diag[j]
        diag[i] = Fraction(rows[i][i]) - sum(lik * lik * diag[k] for k, lik in lower[i].items())
        if diag[i] <= 0:
            raise ArithmeticError(f"non-positive pivot at DOF {i}")
        u[i] = Fraction(rhs[i]) - sum(lik * u[k] for k, lik in lower[i].items())
    for i in range(size - 1, 1, -1):
        u[i] = u[i] / diag[i] - sum(
            lower[j][i] * u[j] for j in range(i + 1, min(size, i + 4))
        )
    return u


def solve(params, n=8):
    """Assemble and solve an n-element cantilever. All outputs are JSON values."""
    length, b, h, E, q = _parameters(params)
    if type(n) is not int or not 1 <= n <= 2048:
        raise ValueError("n must be an integer from 1 to 2048")

    # Two-point Gauss integration of z² over the rectangular section.
    z = h / (2 * sqrt(3))
    inertia = _positive(b * h * z * z, "I")
    ell = _positive(length / n, "element length")
    k_scale = _positive(E * inertia / _positive(ell * ell * ell, "ell^3"), "EI/ell^3")
    f_scale = _positive(q * ell / 12, "q*ell/12")
    w_scale = _positive(f_scale / k_scale, "displacement scale")
    m_scale = _positive(f_scale * ell, "moment scale")
    rows, rhs = _assemble(n)
    u = _clamped_ldlt(rows, rhs)
    residual = [
        sum(kij * u[j] for j, kij in row.items()) - rhs[i]
        for i, row in enumerate(rows)
    ]
    # Convert the conjugate force of ell*theta to a physical moment.
    root_force = float(residual[0]) * f_scale
    root_moment = float(residual[1]) * m_scale
    forces = [float(r) * f_scale for r in residual[2::2]]
    moments = [float(r) * m_scale for r in residual[3::2]]
    nodal = [
        {"node": i, "w_mm": float(u[2*i]) * w_scale,
         "theta_rad": float(u[2*i+1]) * w_scale / ell}
        for i in range(n + 1)
    ]
    if not isfinite(nodal[-1]["theta_rad"]):
        raise ValueError("rotation outside floating point range")

    field = []
    for e in range(n):
        # Cubic Hermite shape functions at the element midpoint.
        wi, si, wj, sj = u[2*e:2*e+4]
        mid = (wi + wj) / 2 + (si - sj) / 8
        field.append({"element": e, "x_mm": (e + 0.5) * ell, "w_mm": float(mid) * w_scale})
    return {
        "I": inertia, "tip": _positive(abs(nodal[-1]["w_mm"]), "tip"),
        "force": _positive(abs(root_force), "force"),
        "moment": _positive(abs(root_moment), "moment"), "units": _UNITS.copy(),
        "mesh": {
            "n": n, "x_mm": [i * ell for i in range(n)] + [length],
            "elements": [[i, i + 1] for i in range(n)], "clamped_dofs": [0, 1],
        },
        "stiffness": {
            "basis": ["w_i", "ell*theta_i", "w_j", "ell*theta_j"],
            "scale_N_per_mm": k_scale, "element_matrix_scaled": [list(row) for row in _K],
        },
        "loads": [
            {"node": i, "force_N": rhs[2*i] * f_scale, "moment_Nmm": rhs[2*i+1] * m_scale}
            for i in range(n + 1)
        ],
        "displacements": nodal,
        "field": field,
        "residuals": {
            "signed_root_force_N": root_force, "signed_root_moment_Nmm": root_moment,
            "force_N": root_force + q * length, "moment_Nmm": root_moment + q * length * length / 2,
            "max_free_force_N": max(map(abs, forces)), "max_free_moment_Nmm": max(map(abs, moments)),
            "free_exact_zero": not any(residual[2:]),
        },
    }


def compare_field(params, result):
    """Compare FE midpoint values with the analytic shape on a common span."""
    length, _, _, E, q = _parameters(params)
    ref = reference(params)
    from .measurement import grid
    grid(result["mesh"],result["mesh"]["n"],length,'x_mm')
    samples = []
    for point in result["field"]:
        x = point["x_mm"]
        exact = q * x * x * (6 * length * length - 4 * length * x + x * x) / (24 * E * ref["I"])
        samples.append({**point, "exact_mm": exact, "error_mm": point["w_mm"] - exact})
    peak = max(abs(sample["error_mm"]) for sample in samples)
    return {"samples": samples, "max_abs_mm": peak, "max_rel_tip": peak / ref["tip"]}
