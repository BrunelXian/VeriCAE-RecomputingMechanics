"""Steady 1-D conduction per unit area, Dirichlet left and Robin right.

SI units. Both boundary flux densities are positive outwards. The numerical
worker has no access to the comparison protocol or the analytic solution.
"""
from math import isfinite


_INPUTS = ("L", "k", "h", "q", "T_left", "T_inf")
_UNITS = {
    "T_right": "K", "flux_left": "W/m²", "flux_right": "W/m²",
    "balance": "W/m²", "max_free_residual": "W/m²",
    "max_node_error": "K", "max_mid_error": "K",
}


def _number(value, name):
    if type(value) not in (float, int):
        raise ValueError(f"{name} must be numeric")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} outside float range") from exc
    if not isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _params(params):
    if not isinstance(params, dict) or params.keys() != set(_INPUTS):
        raise ValueError(f"expected parameters {_INPUTS}")
    values = [_number(params[key], key) for key in _INPUTS]
    for key, value in zip(_INPUTS, values):
        if value < 0 or (value == 0 and key != "q"):
            raise ValueError(f"{key} must be positive (q may be zero)")
    return values


def _size(n):
    if type(n) is not int or not 1 <= n <= 4096:
        raise ValueError("n must be an integer from 1 to 4096")
    return n


def reference(params):
    """Integrate -k T'' = q and use the mixed boundary conditions."""
    length, k, h, q, left, ambient = _params(params)
    biot = _number(h * length / k, "Bi")
    flux_left = (h * (ambient - left) + q * length * (1 + biot / 2)) / (1 + biot)
    # Polynomial in the normalized coordinate x/L, independent of mesh.
    linear = _number(flux_left * length / k, "linear coefficient")
    quadratic = _number(-0.5 * q * length * length / k, "quadratic coefficient")
    return {
        "params": params.copy(), "units": _UNITS.copy(),
        "profile_K": [left, linear, quadratic],
        "T_right": _number(left + linear + quadratic, "right temperature"),
        "flux_left": _number(flux_left, "left flux"),
        "flux_right": _number(q * length - flux_left, "right flux"),
        "balance": 0.0, "max_free_residual": 0.0,
        "max_node_error": 0.0, "max_mid_error": 0.0,
    }


def _temperatures(n, conductance, source, h, ambient_shift):
    """Assemble and eliminate the free rows for T - T_left (node 0 fixed)."""
    # Each element contributes G [[1,-1],[-1,1]] and source/2 at both ends.
    diag = [2 * conductance] * (n - 1) + [conductance + h]
    rhs = [source] * (n - 1) + [source / 2 + h * ambient_shift]
    # Constant symmetric off-diagonal -G. Thomas elimination and backsolve.
    for i in range(1, n):
        factor = conductance / diag[i - 1]
        diag[i] -= factor * conductance
        rhs[i] += factor * rhs[i - 1]
    shift = [0.0] * (n + 1)
    for i in range(n, 0, -1):
        if not isfinite(diag[i - 1]) or diag[i - 1] <= 0:
            raise ValueError("invalid thermal conductance pivot")
        value = rhs[i - 1] + (conductance * shift[i + 1] if i < n else 0)
        shift[i] = _number(value / diag[i - 1], "temperature shift")
    return shift


def solve(params, n=16):
    """Solve n equal linear heat elements and recover signed fluxes and residuals."""
    length, k, h, q, left, ambient = _params(params)
    dx = length / _size(n)
    if dx == 0:
        raise ValueError("element length underflow")
    g = _number(k / dx, "conductance")
    source = _number(q * dx, "element heat generation")
    if g == 0 or (q and source == 0):
        raise ValueError("element coefficient underflow")
    u = _temperatures(n, g, source, h, ambient - left)
    temp = [_number(left + value, "temperature") for value in u]
    # Positive conductive flux is along +x. Include half the first element's
    # heat generation in the left boundary reaction. The right flux comes
    # directly from convection, *not* from a total heat balance.
    flux = [_number(g * (u[i] - u[i + 1]), "element flux") for i in range(n)]
    out_left = _number(source / 2 - flux[0], "left flux")
    out_right = _number(h * (u[-1] + (left - ambient)), "right flux")
    residuals = [_number(flux[i] - flux[i - 1] - source, "node residual")
                 for i in range(1, n)]
    residuals.append(_number(out_right - flux[-1] - source / 2, "Robin residual"))
    return {
        "units": _UNITS.copy(),
        "mesh": {"n": n, "x_m": [i * dx for i in range(n)] + [length]},
        "temperature_K": temp, "element_flux_W_m2": flux,
        "free_residual_W_m2": residuals,
        "T_right": temp[-1], "flux_left": out_left, "flux_right": out_right,
        "balance": _number(out_left + out_right - q * length, "heat balance"),
        "max_free_residual": max(map(abs, residuals)),
    }


def compare(actual, ref, case):
    """Contrast the node and midpoint fields and boundary data in frozen units."""
    from .units import validate,validate_units
    validate('heat',case)
    for item in (actual,ref):
        validate_units('heat',item['units'],outputs=True)
    length, k, _, q, _, _ = _params(case["params"])
    if ref["params"] != case["params"]:
        raise ValueError("stale thermal reference")
    n = _size(case["n"])
    mesh = actual["mesh"]
    temp = [_number(t, "node temperature") for t in actual["temperature_K"]]
    from .measurement import grid
    if _size(mesh["n"]) != n or len(temp) != n + 1:
        raise ValueError("incompatible thermal grid")
    grid(mesh,n,length,'x_m')
    atol, rtol = (_number(case[key], key) for key in ("atol", "rtol"))
    if min(atol, rtol) < 0:
        raise ValueError("negative tolerance")
    a, b, c = (_number(x, "profile") for x in ref["profile_K"])

    def exact(z):
        return _number(a + z * (b + z * c), "analytic temperature")

    observed = dict(actual)
    observed["max_node_error"] = max(abs(t - exact(i / n)) for i, t in enumerate(temp))
    observed["max_mid_error"] = max(
        abs((temp[i] + temp[i + 1]) / 2 - exact((i + 0.5) / n)) for i in range(n)
    )
    checks = {}
    for key in _UNITS:
        value, target = _number(observed[key], key), _number(ref[key], key)
        error = _number(abs(value - target), "absolute error")
        limit = atol + rtol * abs(target)
        if key == "max_mid_error":
            # Exact maximum linear interpolation error for this quadratic.
            dx = length / n
            limit += q * dx * dx / (8 * k)
        limit = _number(limit, "error limit")
        checks[key] = dict(observed=value, reference=target, abs_error=error,
                           limit=limit, ok=error <= limit)
    return checks
