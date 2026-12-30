"""Replay two load fits on frozen cantilever states and draw the bilingual figure."""
import argparse
import csv
from hashlib import sha256
from math import isfinite, pi, radians, sin, sqrt, tan
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "inputs/low-load.csv"
DIGEST = "964efa9126a6c33b0a6d78c6b0bf57d5d9761f69895aab7b22cac923b0db4c30"
FIRST_ROW = 0.353003  # Published dimensionless load, used only as a position marker.
LIMIT = 0.4  # Percentage points.
ANGLE = radians(5)


class Reading(NamedTuple):
    angle: float
    q: float
    horizontal: float
    vertical: float


def errors(q, x, y):
    """Return signed percent errors in (5) and (6) on one nonzero state."""
    if not (isfinite(q) and q > 0 and .38 <= x < 1 and 0 < y <= .84):
        raise ValueError("expected a positive load and projections inside both fit ranges")
    d = 1 - x
    t = tan(pi * d / 2)
    q5 = sqrt(d) * (3.88932 + t * (3.33095 + t * (3.48405 + t * .378005)))
    t = tan(pi * y / 2)
    u = y * t
    q6 = t * (1.91833 + u * (.210764 + u * .0841147))
    return 100 * (q5 / q - 1), 100 * (q6 / q - 1)


def exceeds(value):
    """The proposed upper bound includes equality, before rounding."""
    if not isfinite(value):
        raise ValueError("non-finite error")
    return abs(value) > LIMIT


def replay(path=DATA):
    """Replay the archived sample. No equilibrium problem is solved here."""
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("changed low-load input")
    rows = csv.DictReader(raw.decode("ascii").splitlines())
    result = []
    for row in rows:
        angle, q, x, y = (float(row[key]) for key in ("angle_rad", "q", "X", "Y"))
        if not (0 < angle < pi / 2 and 0 < q <= .4 and
                abs(q * x * x - 2 * sin(angle)) < 1e-14):
            raise ValueError("inconsistent angle, load or projection")
        if result and q <= result[-1].q:
            raise ValueError("expected increasing loads")
        result.append(Reading(angle, q, *errors(q, x, y)))
    return result


def witness(readings):
    point, = (v for v in readings if v.angle == ANGLE)
    if not (0 < point.q < FIRST_ROW and exceeds(point.horizontal) and exceeds(point.vertical)):
        raise ValueError("both fits must exceed the proposed bound before the first positive row")
    return point


INK = "#16344e"
BLUE = "#315f91"
TEAL = "#006b69"
RUST = "#b4441d"
PAPER = "#f7fafc"


def marker(x, y, horizontal, size):
    stroke = 'stroke="white" stroke-width="1.6"'
    if horizontal:
        return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{size}" fill="{TEAL}" {stroke}/>'
    return (f'<path d="M{x:.2f} {y-size:.2f}l{size} {size} -{size} {size} '
            f'-{size} -{size}Z" fill="{RUST}" {stroke}/>')


def chart(readings, lang):
    point = witness(readings)
    zh = lang == "zh-CN"

    def px(load):
        return 96 + load * 2050

    def py(value):
        if not .33 <= abs(value) <= .45:
            raise ValueError("error outside figure")
        return 76 + (.45 - abs(value)) * 1900

    title = "低载下的悬臂梁反算误差" if zh else "Cantilever load estimates at low loads"
    desc = ("端角 5° 时两式均超过 0.4%，该点在首个正载表点之前。" if zh else
            "At 5 degrees both errors exceed 0.4% before the first positive tabulated load.")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="400" viewBox="0 0 960 400" '
        f'lang="{lang}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{title}</title><desc id="desc">{desc}</desc>',
        '<g font-family="Segoe UI, Arial, Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif">',
        f'<rect width="960" height="400" rx="14" fill="{PAPER}"/>',
    ]

    def label(x, y, text, size=23, weight=600, color=INK, anchor="start"):
        svg.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(text)}</text>')

    def line(x1, y1, x2, y2, color, width=2, dash="none"):
        svg.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                   f'stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>')

    label(32, 45, "载荷相对误差绝对值 (%)" if zh else "Absolute relative error (%)", 26, 700)
    for x, horizontal, en, cn, color in (
        (441, True, "Horizontal (5)", "水平投影式 (5)", TEAL),
        (698, False, "Vertical (6)", "竖向挠度式 (6)", RUST),
    ):
        svg.append(marker(x, 36, horizontal, 10 if horizontal else 12))
        label(x + 21, 44, cn if zh else en, 24, 650, color)
    edge = py(LIMIT)
    svg.append('<rect x="96" y="76" width="820" height="228" fill="#e7f0f7"/>')
    svg.append(f'<rect x="96" y="76" width="820" height="{edge - 76:.2f}" fill="#fff0df"/>')
    for i in range(5):
        x = px(i / 10)
        line(x, 76, x, 304, "#d4dee6", 1.2)
        label(x, 338, "0" if i == 0 else f"{i / 10:.1f}", anchor="middle")
    for tick in (.45, LIMIT, .35):
        y = py(tick)
        if tick == LIMIT:
            line(96, y, 916, y, BLUE, 3, "11 7")
        else:
            line(96, y, 916, y, "#cad6e1", 1.4)
        label(81, y + 8, f"{tick:.2f}", color=BLUE if tick == LIMIT else INK, anchor="end")
    line(96, 304, 916, 304, "#8299ad")
    label(506, 381, "无量纲载荷 q" if zh else "Dimensionless load q", 25, 650, anchor="middle")

    first = px(FIRST_ROW)
    line(first, 138, first, 304, BLUE, 2.5, "5 5")
    label(first - 11, 102, "首个正载表点" if zh else "First positive row", 22, 650, BLUE, "middle")
    label(first - 11, 130, f"q = {FIRST_ROW}", 21, 600, BLUE, "middle")
    xp = px(point.q)
    line(xp, py(point.vertical), xp, 213, INK, 2.5)
    for horizontal, color in ((True, TEAL), (False, RUST)):
        values = [(px(r.q), py(r.horizontal if horizontal else r.vertical)) for r in readings]
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in values)
        svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="4"/>')
        for (x, y), v in zip(values, readings, strict=True):
            radius = 6 if horizontal else 7
            svg.append(marker(x, y, horizontal, radius + (4 if v == point else 0)))

    svg.append(f'<rect x="130" y="213" width="456" height="68" rx="11" fill="{INK}"/>')
    label(146, 257, "5°", 30, 700, "white")
    for x, val, horizontal in ((213, point.horizontal, True), (401, point.vertical, False)):
        svg.append(marker(x, 247, horizontal, 10 if horizontal else 12))
        label(x + 18, 255, f"{abs(val):.6f}%", 24, 650, "white")
    svg.append("</g></svg>")
    return "\n".join(svg) + "\n"


def figures(readings, folder, write=False):
    for lang, name in (("en", "low-load.svg"), ("zh-CN", "low-load.zh-CN.svg")):
        path = folder / name
        data = chart(readings, lang).encode("utf-8")
        if write:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise ValueError(f"figure differs from replay: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate both SVG files")
    args = parser.parse_args()
    try:
        readings = replay()
        point = witness(readings)
        figures(readings, ROOT / "docs/figures", args.write)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"FAIL {exc}\n")
    print(f"5 deg, q={point.q:.9f} < {FIRST_ROW}, (5) {point.horizontal:+.6f}%, "
          f"(6) {point.vertical:+.6f}%")
    print(f"Both exceed {LIMIT}% in absolute value. Checked {len(readings)} frozen states.")
    print("Wrote both SVGs." if args.write else "Both SVGs match.")


if __name__ == "__main__":
    main()
