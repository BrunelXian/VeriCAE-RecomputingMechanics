"""Position-aware comparison against a separately supplied recovery or witness.

Reference rows always use canonical physical labels. Export rows can use the
explicit bijection in the plan. The coordinate convention belongs to the case.
"""
import math
from fractions import Fraction


class Unverified(ValueError):
    """Evidence is insufficient. Keep the delivery out of the scientific record."""


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def label(value):
    return type(value) is int and value > 0


def vector(values, size):
    return (type(values) is list and len(values) == size
            and all(number(x) for x in values))


def _indices(mapping):
    require(type(mapping) is dict and mapping, "empty point convention")
    require(all(type(k) is str and k.isascii() and k.isdecimal() and not k.startswith("0")
                for k in mapping), "positive decimal point labels required")
    return {int(k): v for k, v in mapping.items()}


def convention(plan):
    """Validate a homogeneous block. Use distinct blocks for different element families."""
    require(type(plan) is dict, "field plan")
    header = plan.get("header")
    tags = {"solver", "exporter", "element_type", "part", "step", "frame"}
    require(type(header) is dict and set(header) == tags | {"components", "units"},
            "missing or unexpected field metadata")
    require(all(type(header[t]) is str and header[t].strip() for t in tags), "field identity")
    components = header["components"]
    require(type(components) is list and components and
            all(type(s) is str and s.strip() for s in components)
            and len(set(components)) == len(components), "component declaration")
    units = header["units"]
    require(type(units) is dict and set(units) == set(components) and
            all(type(s) is str and s.strip() for s in units.values()), "component units")
    elements = plan.get("elements")
    require(type(elements) is list and elements and all(label(e) for e in elements)
            and len(elements) == len(set(elements)), "element labels")
    points = _indices(plan.get("points"))
    first = next(iter(points.values()))
    require(type(first) is list and first and all(vector(x, len(first)) for x in points.values())
            and len({tuple(x) for x in points.values()}) == len(points), "local coordinates")
    mapping = (_indices(plan["numbering"]) if "numbering" in plan else
               {i: i for i in points})
    require(len(mapping) == len(points) and all(label(x) for x in mapping.values())
            and set(mapping.values()) == set(points), "point map must be bijective")
    for key in ("atol", "rtol"):
        v = plan.get(key)
        require(number(v) and v >= 0, "need non-negative " + key)
    return header, set(elements), points, mapping


def _index(field, header, elements, points, mapping):
    require(type(field) is dict and set(field) == {"header", "rows"}
            and field["header"] == header, "frame, instance, units or component mismatch")
    rows = field["rows"]
    require(type(rows) is list and len(rows) == len(elements) * len(points), "point count")
    index = {}
    for row in rows:
        require(type(row) is list and len(row) == 4, "field row")
        e, i, x, values = row
        require(label(e) and e in elements and label(i) and i in mapping, "unexpected field key")
        key = (e, mapping[i])
        coord = points[key[1]]
        require(key not in index, "duplicate field key")
        require(vector(x, len(coord)) and x == coord, "local coordinate mismatch")
        require(vector(values, len(header["components"])), "invalid field values")
        index[key] = values
    return index


def compare_field(plan, reference, observed):
    """Return a diagnostic, including all bad rows, without granting receipt."""
    header, elements, points, mapping = convention(plan)
    if reference is None:
        raise Unverified("no independent point reference")
    truth = _index(reference, header, elements, points, {i: i for i in points})
    data = _index(observed, header, elements, points, mapping)

    def close(values, target):
        for a, b in zip(values, target, strict=True):
            delta = abs(a - b)
            limit = plan["atol"] + plan["rtol"] * abs(b)
            if not math.isfinite(delta) or not math.isfinite(limit):
                if abs(Fraction(a) - Fraction(b)) > (
                        Fraction(plan["atol"]) + Fraction(plan["rtol"]) * abs(Fraction(b))):
                    return False
            elif delta > limit:
                return False
        return True

    bad = ambiguous = 0
    example = None
    for (e, i), values in data.items():
        if not close(values, truth[e, i]):
            bad += 1
            if example is None:
                example = [e, i]
        elif any(close(values, truth[e, j]) for j in points if j != i):
            ambiguous += 1
    return {"compared": len(data), "mismatch": bad, "first_bad_key": example,
            "ambiguous": ambiguous, "numerically_consistent": bad == 0,
            "identity": "mismatch" if bad else "unresolved" if ambiguous else "corroborated"}


def enforce(plan, reference, observed):
    report = compare_field(plan, reference, observed)
    if report["mismatch"]:
        raise ValueError(f"wrong component values at {report['first_bad_key']}, "
                         f"{report['mismatch']} mismatched points")
    if report["ambiguous"]:
        raise Unverified("numerical agreement cannot distinguish point identities")
    return report
