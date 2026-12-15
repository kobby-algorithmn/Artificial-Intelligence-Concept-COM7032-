"""Draws the free-body diagram or the sketch of a problem instance as SVG.

The ontology states what a diagram shows: the body, the surface, every force with its
direction, size and label, and the labelled dimensions (``DiagramSpec``).  This module
only turns that description into geometry and SVG markup; it holds no physics.  Angles
are in degrees, anticlockwise from the horizontal pointing right; drawing coordinates
have y pointing up and are flipped when the SVG is written.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from html import escape
from typing import Callable

FONT = "'Source Sans 3','Source Sans Pro',Arial,sans-serif"
INK, SOFT, GROUND, BODY_FILL, SLOPE_FILL = "#0F172A", "#334155", "#475569", "#F1F5F9", "#E2E8F0"
MOTION = "#6D28D9"  # speeds and paths in sketches
COLOURS = {  # force arrows; every colour has a contrast ratio above 4.5:1 on white
    "WeightArrow": "#B91C1C",
    "NormalReactionArrow": "#047857",
    "FrictionArrow": "#C2410C",
    "BrakingForceArrow": "#C2410C",
    "ResistiveForceArrow": "#C2410C",
    "TensionArrow": "#1D4ED8",
    "AppliedForceArrow": "#1D4ED8",
    "DrivingForceArrow": "#1D4ED8",
}
LONGEST, SHORTEST, UNIFORM = 108.0, 0.32, 82.0  # arrow lengths: scaled range, and the length when not to scale
SLOT_WORDS = {
    "displacement": "displacement",
    "length": "distance along the slope",
    "height": "vertical height",
    "angle": "angle of the slope",
    "speed": "speed",
    "speed_start": "at the start",
    "speed_end": "at the end",
    "height_start": "height of the starting point",
    "height_end": "height of the lower point",
}


@dataclass(frozen=True)
class Drawing:
    svg: str
    alt: str  # text alternative: everything the drawing shows, in words
    title: str
    kind: str  # FreeBodyDiagram | SituationSketch
    scaled: bool  # arrow lengths roughly proportional to the forces
    crowded: tuple[str, ...] = ()  # labels that could not be placed clear of the others (the tests expect none)


# ---------------------------------------------------------------------------- vector helpers
def _unit(deg: float) -> tuple[float, float]:
    r = math.radians(deg)
    return math.cos(r), math.sin(r)


def _add(p, v, k: float = 1.0):
    return p[0] + k * v[0], p[1] + k * v[1]


def _norm(deg: float) -> float:
    """An angle in (-180, 180]."""
    deg = math.fmod(deg, 360.0)
    if deg <= -180:
        deg += 360
    elif deg > 180:
        deg -= 360
    return deg


# ---------------------------------------------------------------------------- SVG canvas
class _Canvas:
    """Collects SVG elements in y-up coordinates and fits the viewBox around them."""

    def __init__(self) -> None:
        self.parts: list[str] = []
        self.boxes: list[tuple[float, float, float, float]] = []  # text areas, to keep labels apart
        self.crowded: list[str] = []  # labels left overlapping another one
        self.lo = [math.inf, math.inf]
        self.hi = [-math.inf, -math.inf]

    def _see(self, x: float, y: float) -> None:
        self.lo = [min(self.lo[0], x), min(self.lo[1], y)]
        self.hi = [max(self.hi[0], x), max(self.hi[1], y)]

    @staticmethod
    def _pt(p) -> str:
        return f"{p[0]:.1f},{-p[1]:.1f}"

    def line(self, p, q, colour=GROUND, width=2.0, dash: str | None = None) -> None:
        for x, y in (p, q):
            self._see(x, y)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{p[0]:.1f}" y1="{-p[1]:.1f}" x2="{q[0]:.1f}" y2="{-q[1]:.1f}" '
            f'stroke="{colour}" stroke-width="{width}" stroke-linecap="round"{extra}/>'
        )

    def polygon(self, pts, stroke=GROUND, fill="none", width=2.0, dash: str | None = None) -> None:
        for x, y in pts:
            self._see(x, y)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<polygon points="{" ".join(self._pt(p) for p in pts)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}" stroke-linejoin="round"{extra}/>'
        )

    def polyline(self, pts, colour=GROUND, width=2.0) -> None:
        for x, y in pts:
            self._see(x, y)
        self.parts.append(
            f'<polyline points="{" ".join(self._pt(p) for p in pts)}" fill="none" stroke="{colour}" '
            f'stroke-width="{width}" stroke-linejoin="round"/>'
        )

    def path(self, d: str, points, colour=GROUND, width=2.5) -> None:
        for x, y in points:
            self._see(x, y)
        self.parts.append(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}"/>')

    def circle(self, c, r, stroke=GROUND, fill=BODY_FILL, dash: str | None = None) -> None:
        self._see(c[0] - r, c[1] - r)
        self._see(c[0] + r, c[1] + r)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<circle cx="{c[0]:.1f}" cy="{-c[1]:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="2"{extra}/>'
        )

    def arrow(self, p, q, colour, width=3.0, dash: str | None = None, head=11.0) -> None:
        """A straight arrow from p to q with a filled head at q."""
        dx, dy = q[0] - p[0], q[1] - p[1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        base = (q[0] - head * ux, q[1] - head * uy)
        self.line(p, base, colour, width, dash)
        half = head * 0.48
        left = (base[0] - half * uy, base[1] + half * ux)
        right = (base[0] + half * uy, base[1] - half * ux)
        self.polygon([q, left, right], stroke=colour, fill=colour, width=1.0)

    def arc(self, c, r, a0: float, a1: float, colour=SOFT, width=1.6) -> None:
        """A circular arc about c from angle a0 to a1 (degrees), the short way round."""
        sweep = _norm(a1 - a0)
        p, q = _add(c, _unit(a0), r), _add(c, _unit(a0 + sweep), r)
        flag = 0 if sweep > 0 else 1  # y is flipped, so anticlockwise in drawing space is sweep 0 in SVG
        self._see(*p)
        self._see(*q)
        self.parts.append(
            f'<path d="M {p[0]:.1f} {-p[1]:.1f} A {r:.1f} {r:.1f} 0 0 {flag} {q[0]:.1f} {-q[1]:.1f}" '
            f'fill="none" stroke="{colour}" stroke-width="{width}"/>'
        )

    def keep_clear(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """An area (a dimension line, say) that labels placed later must not cover."""
        self.boxes.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def text(self, p, s: str, colour=INK, size=15.0, anchor="middle", italic=False, bold=False,
             avoid: bool = False, nudge=(0.0, 0.0), rotate: float = 0.0) -> None:
        """Text centred vertically on p.  With avoid=True it moves along ``nudge`` until it clears the other
        labels; if eight steps are not enough, it tries the two directions at right angles to ``nudge``
        and then the opposite one.  A label that still overlaps is recorded in ``crowded``."""
        width = 0.55 * size * len(re.sub(r"_", "", s))

        def box_at(x: float, y: float) -> tuple[float, float, float, float]:
            x0 = x - (width if anchor == "end" else width / 2 if anchor == "middle" else 0)
            return x0 - 2, y - size * 0.62, x0 + width + 2, y + size * 0.62

        def clear(x: float, y: float) -> bool:
            return not any(_overlap(box_at(x, y), b) for b in self.boxes)

        x, y = p
        if avoid and not clear(x, y):
            dx, dy = nudge
            tries = [(x + k * dx, y + k * dy) for k in range(1, 8)]  # the original direction first
            for ux, uy in ((dy, -dx), (-dy, dx), (-dx, -dy)):
                tries += [(x + k * ux, y + k * uy) for k in range(1, 9)]
            spot = next((q for q in tries if clear(*q)), None)
            if spot is None:
                self.crowded.append(s)
                spot = tries[6]
            x, y = spot
        box = box_at(x, y)
        self.boxes.append(box)
        self._see(box[0], box[1])
        self._see(box[2], box[3])
        style = (' font-style="italic"' if italic else "") + (' font-weight="600"' if bold else "")
        if rotate:
            style += f' transform="rotate({-rotate:.1f} {x:.1f} {-y:.1f})"'
        self.parts.append(
            f'<text x="{x:.1f}" y="{-y:.1f}" fill="{colour}" font-size="{size:.0f}" text-anchor="{anchor}" '
            f'dominant-baseline="central"{style}>{_rich(s, size)}</text>'
        )

    def box(self, c, w: float, h: float, angle: float, name: str, ghost: bool = False) -> None:
        """The body: a rectangle centred on c and turned through angle (degrees), named in the middle."""
        u, n = _unit(angle), _unit(angle + 90)
        pts = [_add(_add(c, u, sx * w / 2), n, sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.polygon(pts, stroke=GROUND if not ghost else "#94A3B8", fill=BODY_FILL if not ghost else "none",
                     width=2.0, dash="6 4" if ghost else None)
        self.text(c, name, SOFT if not ghost else "#64748B", size=14 if len(name) < 9 else 12.5)

    def svg(self, title: str, desc: str, uid: str) -> str:
        m = 14
        x0, y0 = self.lo[0] - m, -self.hi[1] - m
        w, h = self.hi[0] - self.lo[0] + 2 * m, self.hi[1] - self.lo[1] + 2 * m
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" width="{w:.0f}" '
            f'height="{h:.0f}" style="max-width:100%;height:auto;display:block;margin:0 auto" role="img" '
            f'aria-labelledby="{uid}-t {uid}-d" font-family="{FONT}">'
            f'<title id="{uid}-t">{escape(title)}</title><desc id="{uid}-d">{escape(desc)}</desc>'
            + "".join(self.parts)
            + "</svg>"
        )


def _overlap(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _rich(s: str, size: float) -> str:
    """Escape a label and write F_f as F with a subscript f (dy offsets work in every browser)."""
    out, pos = [], 0
    for m in re.finditer(r"_([A-Za-z0-9]+)", s):
        out.append(escape(s[pos : m.start()]))
        out.append(
            f'<tspan dy="{size * 0.3:.1f}" font-size="{size * 0.72:.1f}">{escape(m.group(1))}</tspan>'
            f'<tspan dy="{-size * 0.3:.1f}"></tspan>'
        )
        pos = m.end()
    out.append(escape(s[pos:]))
    return "".join(out)


def _plain(s: str) -> str:
    return s.replace("_", "")


def _box_reach(direction: float, w: float, h: float, angle: float) -> float:
    """Distance from the centre of a w x h box (turned through angle) to its edge, along direction."""
    ux, uy = _unit(direction - angle)
    reach_x = (w / 2) / abs(ux) if abs(ux) > 1e-9 else math.inf
    reach_y = (h / 2) / abs(uy) if abs(uy) > 1e-9 else math.inf
    return min(reach_x, reach_y)


def _hatch(c: _Canvas, x0: float, x1: float, y: float = 0.0) -> None:
    c.line((x0, y), (x1, y), GROUND, 2.5)
    x = x0 + 6
    while x < x1:
        c.line((x, y), (x - 9, y - 9), "#94A3B8", 1.2)
        x += 16


def _dimension(c: _Canvas, p, q, label: str, offset: float, side: str = "middle") -> None:
    """A dimension line between p and q, displaced sideways by offset, with end ticks and a label."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    a, b = _add(p, (nx, ny), offset), _add(q, (nx, ny), offset)
    c.line(_add(p, (nx, ny), offset * 0.25), _add(a, (nx, ny), 5 if offset > 0 else -5), "#94A3B8", 1.0)
    c.line(_add(q, (nx, ny), offset * 0.25), _add(b, (nx, ny), 5 if offset > 0 else -5), "#94A3B8", 1.0)
    c.arrow(_mid(a, b), a, SOFT, 1.4, head=8)
    c.arrow(_mid(a, b), b, SOFT, 1.4, head=8)
    mid = _mid(a, b)
    away = 15 if offset > 0 else -15
    anchor = side
    if side == "middle" and abs(nx) > 0.7:  # a vertical dimension: label beside it
        anchor = "start" if nx * away > 0 else "end"
    c.text(_add(mid, (nx, ny), away), label, SOFT, 14, anchor, avoid=True, nudge=(nx * 6, ny * 6))


def _mid(p, q):
    return (p[0] + q[0]) / 2, (p[1] + q[1]) / 2


# ---------------------------------------------------------------------------- free-body diagrams
def _forces(c: _Canvas, forces, centre, w, h, angle, slope, value, text) -> tuple[bool, list[str]]:
    """Draw every force from the body's edge; returns (drawn to scale?, phrases for the text alternative)."""
    magnitudes = []
    for f in forces:
        try:
            m = value(f.magnitude) if f.magnitude else None
        except (ArithmeticError, ValueError):
            m = None
        magnitudes.append(m if m is not None and math.isfinite(m) and m >= 0 else None)
    scaled = bool(forces) and all(m is not None for m in magnitudes) and max(magnitudes) > 0
    biggest = max(magnitudes) if scaled else 1.0
    phrases = []
    for f, m in zip(forces, magnitudes):
        rel = value(f.direction)
        direction = rel + (slope if f.from_surface else 0.0)
        u = _unit(direction)
        colour = COLOURS.get(f.kind, INK)
        length = LONGEST * max(SHORTEST, m / biggest) if scaled else UNIFORM
        reach = _box_reach(direction, w, h, angle)
        label = text(f.label)
        if f.towards_body:  # a push: the head touches the body on the far side
            head = _add(centre, u, -reach - 2)
            tail = _add(head, u, -length)
            c.arrow(tail, head, colour)
            anchor_point, line_angle, label_at = head, direction + 180, _add(tail, u, -14)
            away = (-u[0], -u[1])
        else:
            start = _add(centre, u, reach + 2)
            end = _add(start, u, length)
            c.arrow(start, end, colour)
            anchor_point, line_angle, label_at = start, direction, _add(end, u, 15)
            away = u
        if f.angle_text:  # the angle is labelled first: if the force's own label meets it, that label moves outwards
            frame = slope if f.from_surface else 0.0
            ref = min((frame, frame + 180), key=lambda a: abs(_norm(line_angle - a)))
            c.line(anchor_point, _add(anchor_point, _unit(ref), 58), "#94A3B8", 1.4, "5 4")
            c.arc(anchor_point, 34, ref, line_angle)
            mid_angle = ref + _norm(line_angle - ref) / 2
            radius = 50 + max(0.0, 30 - abs(_norm(line_angle - ref))) * 1.6  # a narrow angle: write it further out
            c.text(_add(anchor_point, _unit(mid_angle), radius), text(f.angle_text), SOFT, 13.5, avoid=True,
                   nudge=(_unit(mid_angle)[0] * 6, _unit(mid_angle)[1] * 6))
        anchor = "start" if away[0] > 0.35 else "end" if away[0] < -0.35 else "middle"
        if f.from_surface and abs(math.sin(math.radians(rel))) < 0.35:  # along a slope: label above the arrow
            label_at = _add(_add(label_at, u if not f.towards_body else (-u[0], -u[1]), -8), _unit(slope + 90), 17)
            anchor = "middle"
        c.text(label_at, label, colour, 15, anchor, bold=True, avoid=True, nudge=(away[0] * 9, away[1] * 9))
        phrase = f"{f.name} {_plain(label)}, {_direction_words(rel, f.from_surface)}"
        phrases.append(phrase + (" (a push)" if f.towards_body else ""))
    return scaled, phrases


def _direction_words(deg: float, from_surface: bool) -> str:
    d = _norm(deg)
    if from_surface:
        named = {0: "up the slope", 180: "down the slope", 90: "perpendicular to the slope, away from it",
                 -90: "perpendicular to the slope, into it"}
        for k, words in named.items():
            if abs(_norm(d - k)) < 0.5:
                return words
        return f"at {abs(d):.0f}° to the slope"
    for k, words in {90: "vertically upwards", -90: "vertically downwards", 0: "horizontally forwards",
                     180: "horizontally backwards"}.items():
        if abs(_norm(d - k)) < 0.5:
            return words
    if 0 < d < 90:
        return f"at {d:.0f}° above the horizontal, forwards"
    if 90 < d < 180:
        return f"at {180 - d:.0f}° above the horizontal, backwards"
    if -90 < d < 0:
        return f"at {-d:.0f}° below the horizontal, forwards"
    return f"at {180 + d:.0f}° below the horizontal, backwards"


def _incline(c: _Canvas, alpha: float, fill: bool = True) -> tuple[tuple, tuple, float]:
    """A slope rising to the right from the origin; returns (foot, top, length along the slope)."""
    ca, sa = math.cos(math.radians(alpha)), math.sin(math.radians(alpha))
    run, rise = 360.0, 230.0
    length = min(run / ca if ca > 1e-6 else math.inf, rise / sa if sa > 1e-6 else math.inf)
    foot, top = (0.0, 0.0), (length * ca, length * sa)
    c.polygon([foot, top, (top[0], 0.0)], stroke="none", fill=SLOPE_FILL if fill else "none", width=0)
    c.line((-50, 0), (top[0] + 50, 0), GROUND, 2.5)
    c.line(foot, top, GROUND, 2.5)
    return foot, top, length


def _slope_labels(c: _Canvas, foot, top, length: float, alpha: float, labels: dict) -> None:
    """Angle at the foot, distance along the slope and vertical height of an incline."""
    if "angle" in labels:
        c.arc(foot, 46, 0, alpha, SOFT, 1.6)
        if alpha >= 15:
            c.text(_add(foot, _unit(alpha / 2), 66), labels["angle"], SOFT, 14)
        else:  # a thin wedge: write the angle just above the slope
            c.text(_add(foot, _unit(alpha + 10), 72), labels["angle"], SOFT, 14, "start")
    if "length" in labels:
        if alpha >= 15:  # along the slope, inside the wedge
            at = _add(_add(foot, _unit(alpha), 0.74 * length), _unit(alpha - 90), 15)
            c.text(at, labels["length"], SOFT, 14, rotate=alpha)
        else:
            c.text((0.45 * top[0], -18), labels["length"], SOFT, 14)
    if "height" in labels:
        x = top[0] + 26
        c.keep_clear(x - 4, 0, x + 4, top[1])
        _dimension(c, (top[0], 0.0), top, labels["height"], -26)


def _free_body(spec, value, text, labels) -> tuple[_Canvas, bool, list[str], str]:
    c = _Canvas()
    alpha = value(spec.slope) if spec.slope else 0.0
    if spec.layout == "InclinedSurface":
        foot, top, length = _incline(c, alpha)
        _slope_labels(c, foot, top, length, alpha, labels)
        w, h = 96.0, 50.0
        centre = _add(_add(foot, _unit(alpha), 0.42 * length), _unit(alpha + 90), h / 2)
        where = f" on a slope at {alpha:.0f}° to the horizontal"
    elif spec.layout == "NoSurface":
        w, h, centre, where = 110.0, 56.0, (0.0, 0.0), ""
    else:  # LevelSurface
        _hatch(c, -230, 250)
        w, h, centre, where = 110.0, 56.0, (0.0, 28.0), " on a level surface"
    c.box(centre, w, h, alpha if spec.layout == "InclinedSurface" else 0.0, spec.body)
    scaled, phrases = _forces(c, spec.forces, centre, w, h, alpha if spec.layout == "InclinedSurface" else 0.0,
                              alpha, value, text)
    if "displacement" in labels:
        y = -34.0
        c.arrow((70, y), (215, y), SOFT, 2.0)
        c.text((142, y - 16), labels["displacement"], SOFT, 14)
    return c, scaled, phrases, where


# ---------------------------------------------------------------------------- sketches of the situation
def _sketch(spec, value, labels) -> _Canvas:
    c, body, lay = _Canvas(), spec.body, spec.layout
    lab = labels.get
    if lay == "VerticalRise":
        _hatch(c, -170, 200)
        c.box((0, 25), 90, 50, 0, body, ghost=True)
        c.line((-80, 230), (80, 230), "#94A3B8", 1.6, "6 4")
        c.box((0, 255), 90, 50, 0, body)
        c.arrow((0, 58), (0, 222), MOTION, 2.0, "6 5")
        if lab("height"):
            _dimension(c, (130, 0), (130, 230), lab("height"), -12, "start")
    elif lay == "FreeFall":
        _hatch(c, -170, 200)
        c.circle((0, 246), 16)
        c.text((-26, 246), body, SOFT, 14, "end")
        c.line((0, 224), (0, 40), MOTION, 2.0, "6 5")
        c.circle((0, 16), 16, stroke="#94A3B8", fill="none", dash="5 4")
        if lab("speed_start"):
            c.text((26, 246), lab("speed_start"), MOTION, 14.5, "start", bold=True)
        if lab("speed_end"):
            c.arrow((-48, 84), (-48, 22), MOTION, 2.5)
            c.text((-60, 52), lab("speed_end"), MOTION, 14.5, "end", bold=True)
        if lab("height"):
            _dimension(c, (130, 0), (130, 230), lab("height"), -12, "start")
    elif lay == "VerticalThrow":
        c.line((-70, 0), (70, 0), "#94A3B8", 1.6, "6 4")
        c.text((-76, 0), "release", "#64748B", 12.5, "end", italic=True)
        c.circle((0, 16), 16)
        c.text((-26, 16), body, SOFT, 14, "end")
        c.line((0, 38), (0, 226), MOTION, 2.0, "6 5")
        c.circle((0, 246), 16, stroke="#94A3B8", fill="none", dash="5 4")
        if lab("speed_start"):
            c.arrow((44, 14), (44, 96), MOTION, 2.5)
            c.text((56, 58), lab("speed_start"), MOTION, 14.5, "start", bold=True)
        if lab("speed_end"):
            c.text((26, 246), lab("speed_end"), MOTION, 14, "start", italic=True)
        if lab("height"):
            _dimension(c, (215, 16), (215, 246), lab("height"), -12, "start")
    elif lay == "LevelMotion":
        _hatch(c, -200, 240)
        for y in (14, 28, 42):
            c.line((-96, y), (-70, y), "#94A3B8", 1.6)
        c.box((0, 28), 110, 56, 0, body)
        if lab("speed"):
            c.arrow((66, 28), (170, 28), MOTION, 3.0)
            c.text((118, 46), lab("speed"), MOTION, 15, bold=True)
    elif lay == "SpeedChange":
        _hatch(c, -250, 270)
        c.box((-150, 28), 100, 52, 0, body, ghost=True)
        c.box((150, 28), 100, 52, 0, body)
        c.arrow((-88, 28), (88, 28), MOTION, 2.0, "6 5")
        if lab("speed_start"):
            c.text((-150, 74), lab("speed_start"), MOTION, 15, bold=True)
        if lab("speed_end"):
            c.text((150, 74), lab("speed_end"), MOTION, 15, bold=True)
    elif lay == "TrackDescent":
        _hatch(c, -30, 420)
        start, low = (30.0, 230.0), (290.0, 60.0)
        c.path("M 30 -230 C 120 -230 180 -60 290 -60 L 390 -60", [start, (120, 230), (180, 60), low, (390, 60)],
               GROUND, 3.0)
        c.box((52, 247), 64, 34, 0, body)
        c.box((330, 77), 64, 34, 0, body, ghost=True)
        if lab("speed_start"):
            c.text((52, 284), lab("speed_start"), MOTION, 14.5, bold=True)
        if lab("speed_end"):
            c.text((330, 114), lab("speed_end"), MOTION, 14.5, bold=True)
        if lab("height_start"):
            _dimension(c, (-10, 0), (-10, 230), lab("height_start"), 12, "end")
        if lab("height_end"):
            _dimension(c, (408, 0), (408, 60), lab("height_end"), -12, "start")
    elif lay == "SlopeClimb":
        alpha = value(spec.slope) if spec.slope else 20.0
        foot, top, length = _incline(c, alpha)
        bw, bh = 72.0, 40.0
        for frac, ghost in ((0.17, True), (0.86, False)):
            centre = _add(_add(foot, _unit(alpha), frac * length), _unit(alpha + 90), bh / 2)
            c.box(centre, bw, bh, alpha, body, ghost=ghost)
        lift = _unit(alpha + 90)
        c.arrow(_add(_add(foot, _unit(alpha), 0.28 * length), lift, 62),
                _add(_add(foot, _unit(alpha), 0.72 * length), lift, 62), MOTION, 2.0, "6 5")
        _slope_labels(c, foot, top, length, alpha, labels)
    elif lay == "Staircase":
        steps, run, rise = 6, 44.0, 36.0
        pts = [(-60.0, 0.0), (0.0, 0.0)]
        for i in range(steps):
            pts += [(i * run, (i + 1) * rise), ((i + 1) * run, (i + 1) * rise)]
        pts.append((steps * run + 70, steps * rise))
        c.polygon(pts + [(steps * run + 70, 0.0)], stroke="none", fill=SLOPE_FILL, width=0)
        c.polyline(pts, GROUND, 2.5)
        c.line((-120, 0), (steps * run + 70, 0), GROUND, 2.5)
        c.box((-80, 24), 66, 48, 0, body, ghost=True)
        c.box((steps * run + 30, steps * rise + 24), 66, 48, 0, body)
        c.arrow((-40, 80), (steps * run - 20, steps * rise + 72), MOTION, 2.0, "6 5")
        if lab("height"):
            _dimension(c, (steps * run + 90, 0), (steps * run + 90, steps * rise), lab("height"), -12, "start")
    return c


# ---------------------------------------------------------------------------- entry point
def draw(spec, value: Callable[[str], float], text: Callable[[str], str], uid: str = "jt-diagram") -> Drawing:
    """Draw ``spec`` for one problem instance.

    ``value`` evaluates an expression with the instance's parameters (SI units); ``text`` fills a label
    template with the values as stated in the question.
    """
    labels = {slot: text(t) for slot, t in spec.labels}
    notes = [labels.pop(k) for k in [k for k in labels if k == "note"]]
    if spec.kind == "FreeBodyDiagram":
        c, scaled, phrases, where = _free_body(spec, value, text, labels)
        title = f"Free-body diagram of the {spec.body}"
        alt = f"{title}{where}. Forces on the {spec.body}: " + "; ".join(phrases) + "."
    else:
        c, scaled = _sketch(spec, value, labels), False
        title = f"Sketch of the situation: the {spec.body}"
        alt = f"Sketch of the situation. {spec.layout_text}"
    marked = [f"{_plain(t)} ({SLOT_WORDS.get(s, s)})" for s, t in labels.items()]
    if marked:
        alt += " Marked: " + ", ".join(marked) + "."
    if notes:
        y = c.lo[1] - 22
        for note in notes:
            c.text((c.lo[0] + 4, y), note, SOFT, 13.5, "start", italic=True)
            y -= 20
        alt += " " + " ".join(_plain(n) if n.endswith(".") else _plain(n) + "." for n in notes)
    return Drawing(c.svg(title, alt, uid), alt, title, spec.kind, scaled, tuple(c.crowded))
