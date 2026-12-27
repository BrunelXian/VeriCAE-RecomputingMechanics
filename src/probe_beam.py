"""Static Euler–Bernoulli beam with polynomial loading and root springs.

The local DOF order is (w1, theta1, w2, theta2), with theta = dw/dx.
Positive w points along the positive distributed load. Nodes start at zero.
All assembly and solution arithmetic is rational. The returned 'exact'
subtree has the same fields as the numeric result, with rational quantities
encoded as strings accepted by fractions.Fraction.
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal
from fractions import Fraction as F
from math import comb


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, F, str)):
        raise ValueError(f"{name} must be a finite real number")
    try:
        # Interpret floats by their shortest round-tripping decimal text.
        return F(str(value)) if isinstance(value, float) else F(value)
    except (ValueError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError(f"{name} must be a finite real number") from exc


def _positive(value, name):
    number = _number(value, name)
    if number <= 0:
        raise ValueError(f"{name} must be positive")
    return number


def _assemble(n, length, rigidity, q, factors):
    """Assemble the full beam matrix and consistent load, before supports."""
    size = 2 * (n + 1)
    matrix = [[F(0)] * size for _ in range(size)]
    rhs = [F(0)] * size
    a = length / n
    scale = rigidity / a**3
    element_k = [[scale * entry for entry in row] for row in (
        (12, 6*a, -12, 6*a),
        (6*a, 4*a*a, -6*a, 2*a*a),
        (-12, -6*a, 12, -6*a),
        (6*a, 2*a*a, -6*a, 4*a*a),
    )]

    # Shape polynomials in t = (x - x_e)/a, lowest degree first.
    shapes = ((1, 0, -3, 2), (0, a, -2*a, a),
              (0, 0, 3, -2), (0, 0, -a, a))
    powers = range(len(factors))
    # Integral of H_i(t) t^p dx. The factor a is the Jacobian.
    weights = [[a * sum(F(c) / (p + j + 1) for j, c in enumerate(h))
                for p in powers] for h in shapes]
    scaled_q = [q * factors[k] / n**k for k in powers]
    for e in range(n):
        # (x/L)^k = ((e+t)/n)^k; expand in local powers before integration.
        local = [sum(scaled_q[k] * comb(k, p) * e**(k-p)
                     for k in range(p, len(factors))) for p in powers]
        start = 2 * e
        for i in range(4):
            rhs[start+i] += sum(weights[i][p] * local[p] for p in powers)
            for j in range(4):
                matrix[start+i][start+j] += element_k[i][j]
    return matrix, rhs


def _solve_supported(matrix, rhs, springs):
    """Eliminate within the upper half-band of the supported SPD system."""
    k = [row.copy() for row in matrix]
    u = rhs.copy()
    size = len(u)
    for i, stiffness in enumerate(springs):
        if stiffness is None:
            for j in range(size):
                k[i][j] = k[j][i] = F(0)
            k[i][i] = F(1)
            u[i] = F(0)
        else:
            k[i][i] += stiffness

    # Adjacent two-node elements couple DOFs at most three places apart.
    for i in range(size):
        pivot = k[i][i]
        if pivot <= 0:
            raise ArithmeticError("nonpositive pivot in supported beam stiffness")
        end = min(i + 4, size)
        for j in range(i + 1, end):
            if k[i][j]:
                factor = k[i][j] / pivot
                u[j] -= factor * u[i]
                for m in range(j, end):
                    k[j][m] -= factor * k[i][m]
    for i in reversed(range(size)):
        u[i] -= sum(k[i][j] * u[j] for j in range(i + 1, min(i + 4, size)))
        u[i] /= k[i][i]
    return u


def _encode(value, convert):
    if isinstance(value, F):
        return convert(value)
    if isinstance(value, dict):
        return {key: _encode(item, convert) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode(item, convert) for item in value]
    return value


def solve(params, n=8, factors=(1,), translation=None, rotation=None):
    """Solve for B01's L, b, h (mm), E (N/mm²) and signed q (N/mm).

    Load is q * sum(factors[k]*(x/L)**k). The left end has independent
    positive spring stiffnesses in N/mm and N·mm/rad, respectively, or
    exact zero displacement/rotation for None. A zero stiffness would
    leave a rigid-body mode. The right end is free. Use decimal strings
    or Decimal to preserve precision beyond the input float representation.

    I, tip, force, moment are magnitudes in mm⁴, mm, N, N·mm. Signed
    displacements and support actions on the beam are also returned.
    """
    if not isinstance(params, Mapping) or not {"L", "b", "h", "E", "q"} <= params.keys():
        raise ValueError("params must contain L, b, h, E, q")
    if type(n) is not int or not 1 <= n <= 32:
        raise ValueError("n must be an integer from 1 to 32")
    if (not isinstance(factors, Sequence) or isinstance(factors, (str, bytes, bytearray))
            or not 1 <= len(factors) <= 9):
        raise ValueError("factors must be a sequence of 1 to 9 coefficients")
    factors = [_number(c, f"factors[{i}]") for i, c in enumerate(factors)]
    length, b, h, modulus = (_positive(params[key], key) for key in ("L", "b", "h", "E"))
    q = _number(params["q"], "q")
    springs = (None if translation is None else _positive(translation, "translation"),
               None if rotation is None else _positive(rotation, "rotation"))
    inertia = b * h**3 / 12
    matrix, rhs = _assemble(n, length, modulus * inertia, q, factors)
    u = _solve_supported(matrix, rhs, springs)
    x = [length * i / n for i in range(n + 1)]

    # Evaluate Ku-f on the original, unmodified beam system. For a spring,
    # use its constitutive law as the reaction and test the root DOF too.
    residual = [sum(row[j] * u[j] for j in range(max(0, i-3), min(len(u), i+4)))
                - rhs[i] for i, row in enumerate(matrix)]
    reactions = [residual[i] if s is None else -s * u[i] for i, s in enumerate(springs)]
    for i in range(2):
        residual[i] -= reactions[i]
    total = sum(rhs[::2])
    first = sum(x[i] * rhs[2*i] + rhs[2*i+1] for i in range(n + 1))
    result = {
        "I": inertia, "tip": abs(u[-2]),
        "force": abs(reactions[0]), "moment": abs(reactions[1]),
        "displacements": [{"node": i, "w_mm": u[2*i], "theta_rad": u[2*i+1]}
                          for i in range(n + 1)],
        "mesh": {"n": n, "element_length_mm": length / n, "x_mm": x},
        "loads": {
            "q_N_per_mm": q, "factors": factors,
            "total_force_N": total, "moment_about_root_N_mm": first,
            "nodal": [{"node": i, "force_N": rhs[2*i], "moment_N_mm": rhs[2*i+1]}
                      for i in range(n + 1)],
        },
        "supports": {"translation_N_per_mm": springs[0], "rotation_N_mm_per_rad": springs[1]},
        "reactions": {"force_N": reactions[0], "moment_N_mm": reactions[1]},
        "residuals": {
            "free_force_max_N": max(map(abs, residual[::2])),
            "free_moment_max_N_mm": max(map(abs, residual[1::2])),
            "force_balance_N": total + reactions[0],
            "moment_balance_N_mm": first + reactions[1],
        },
    }
    numeric = _encode(result, float)
    numeric["exact"] = _encode(result, str)
    return numeric
