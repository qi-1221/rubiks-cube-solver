"""Drawings for the app: the cube net, the capture guide and the turning cube.

Everything here is a pure function from cube data to an SVG or HTML string.
"""

from __future__ import annotations

import base64
import math
import re
from collections.abc import Mapping, Sequence
from html import escape
from typing import Final

from cube_solver.config import COLOUR_NAME
from cube_solver.cube import FACE_OFFSET, FACES, MOVES
from vision.config import COLOUR_ANCHOR_RGB, FACE_GUIDE

Vector = tuple[float, float, float]

PLASTIC: Final = "#17191b"
PAPER: Final = "#f0f1f1"
EMPTY: Final = "#8f9598"

#: How far the turning layer is drawn into its move, in degrees.
TURN_ANGLE: Final = 32.0

#: Name of the side each face letter stands for when green faces the viewer.
SIDE_NAME: Final[Mapping[str, str]] = {
    "U": "top", "R": "right", "F": "front", "D": "bottom", "L": "left", "B": "back",
}

#: Grid position (column, row) of each face in the unfolded net.
NET_POSITION: Final[Mapping[str, tuple[int, int]]] = {
    "U": (1, 0), "L": (0, 1), "F": (1, 1), "R": (2, 1), "B": (3, 1), "D": (1, 2),
}

#: (normal, right, down) of each face as seen straight on, with x toward R,
#: y toward U and z toward F.
FACE_AXES: Final[Mapping[str, tuple[Vector, Vector, Vector]]] = {
    "U": ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "R": ((1, 0, 0), (0, 0, -1), (0, -1, 0)),
    "F": ((0, 0, 1), (1, 0, 0), (0, -1, 0)),
    "D": ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
    "L": ((-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "B": ((0, 0, -1), (-1, 0, 0), (0, -1, 0)),
}


def face_hex(face: str) -> str:
    """Return the display colour of one face letter."""
    return "#{:02x}{:02x}{:02x}".format(*COLOUR_ANCHOR_RGB[COLOUR_NAME[face]])


def describe_move(move: str) -> str:
    """Return one move as a plain instruction."""
    if move not in MOVES:
        raise ValueError(f"invalid move: {move!r}")
    side = f"Turn the {SIDE_NAME[move[0]]} side"
    if move.endswith("2"):
        return f"{side} halfway round"
    return f"{side} {'counterclockwise' if move.endswith(chr(39)) else 'clockwise'}"


def _svg(width: float, height: float, body: str, label: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
        f'role="img" aria-label="{escape(label, quote=True)}">{body}</svg>'
    )


def picture(svg: str, max_width: int) -> str:
    """Wrap an SVG in an image tag, because ``st.html`` strips inline SVG."""
    label = re.search(r'aria-label="([^"]*)"', svg)
    data = base64.b64encode(svg.encode()).decode()
    return (
        f'<img src="data:image/svg+xml;base64,{data}" alt="{label.group(1) if label else ""}" '
        f'style="display:block;width:100%;max-width:{max_width}px;height:auto">'
    )


def _face(x: float, y: float, cell: float, colours: Sequence[str]) -> str:
    """Draw one face: a plastic body with nine rounded stickers."""
    gap = cell * 0.05
    parts = [
        f'<rect x="{x:g}" y="{y:g}" width="{3 * cell:g}" height="{3 * cell:g}" '
        f'rx="{cell * 0.2:g}" fill="{PLASTIC}"/>'
    ]
    for index, colour in enumerate(colours):
        row, column = divmod(index, 3)
        parts.append(
            f'<rect x="{x + column * cell + gap:g}" y="{y + row * cell + gap:g}" '
            f'width="{cell - 2 * gap:g}" height="{cell - 2 * gap:g}" '
            f'rx="{cell * 0.16:g}" fill="{colour}"/>'
        )
    return "".join(parts)


def net_svg(
    stickers: Mapping[str, Sequence[str] | None],
    *,
    label: str,
    active: str | None = None,
) -> str:
    """Draw the unfolded cube.

    ``stickers`` maps a face to nine CSS colours, or to None while it is unread.
    An unread face shows only its centre. ``active`` gets a thick outline.
    """
    cell, gutter, margin = 30.0, 10.0, 8.0
    pitch = 3 * cell + gutter
    parts: list[str] = []
    for face, (column, row) in NET_POSITION.items():
        x, y = margin + column * pitch, margin + row * pitch
        colours = stickers.get(face)
        if colours is None:
            colours = [EMPTY] * 4 + [face_hex(face)] + [EMPTY] * 4
        if face == active:
            parts.append(
                f'<rect x="{x - 5:g}" y="{y - 5:g}" width="{3 * cell + 10:g}" '
                f'height="{3 * cell + 10:g}" rx="10" fill="{PAPER}" '
                f'stroke="{PLASTIC}" stroke-width="3"/>'
            )
        parts.append(_face(x, y, cell, colours))
    width = 2 * margin + 4 * pitch - gutter
    height = 2 * margin + 3 * pitch - gutter
    return _svg(width, height, "".join(parts), label)


def state_stickers(state: str) -> dict[str, list[str]]:
    """Return the display colours of a 54-character state, keyed by face."""
    return {
        face: [face_hex(letter) for letter in state[FACE_OFFSET[face] : FACE_OFFSET[face] + 9]]
        for face in FACES
    }


def guide_svg(face: str) -> str:
    """Draw the face to show, with the colour that belongs on each side of it."""
    guide = FACE_GUIDE[face]
    cell, strip, gap, margin = 44.0, 16.0, 7.0, 2.0
    side = 3 * cell
    start = margin + strip + gap
    end = start + side + gap
    bars = {
        "above": (start, margin, side, strip),
        "below": (start, end, side, strip),
        "left": (margin, start, strip, side),
        "right": (end, start, strip, side),
    }
    parts = [_face(start, start, cell, [EMPTY] * 4 + [face_hex(face)] + [EMPTY] * 4)]
    for place, (x, y, width, height) in bars.items():
        parts.append(
            f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" rx="6" '
            f'fill="{face_hex(guide[place])}" stroke="{PLASTIC}" stroke-width="3"/>'
        )
    sides = ", ".join(f"{COLOUR_NAME[guide[place]]} {place}" for place in bars)
    size = end + strip + margin
    return _svg(size, size, "".join(parts), f"{COLOUR_NAME[face]} center, with {sides}")


def guide_html(face: str) -> str:
    """Return the guide drawing with the neighbouring colours named around it."""
    cells = {"above": "1/2", "left": "2/1", "right": "2/3", "below": "3/2"}
    names = "".join(
        f'<span style="grid-area:{cells[place]};font-weight:500;'
        f'text-align:{"right" if place == "left" else "left" if place == "right" else "center"}">'
        f"{COLOUR_NAME[neighbour]}</span>"
        for place, neighbour in FACE_GUIDE[face].items()
    )
    return (
        '<div style="display:inline-grid;grid-template-columns:3.5rem 11rem 3.5rem;'
        'gap:0.35rem 0.6rem;align-items:center">'
        f'{names}<div style="grid-area:2/2">{picture(guide_svg(face), 176)}</div></div>'
    )


def _add(*vectors: Vector) -> Vector:
    return tuple(sum(values) for values in zip(*vectors, strict=True))  # type: ignore[return-value]


def _scale(vector: Vector, factor: float) -> Vector:
    return tuple(value * factor for value in vector)  # type: ignore[return-value]


def _dot(first: Vector, second: Vector) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))


def _rotate(point: Vector, axis: Vector, degrees: float) -> Vector:
    """Rotate *point* about a unit *axis* by the right-hand rule."""
    angle = math.radians(degrees)
    cross = (
        axis[1] * point[2] - axis[2] * point[1],
        axis[2] * point[0] - axis[0] * point[2],
        axis[0] * point[1] - axis[1] * point[0],
    )
    return _add(
        _scale(point, math.cos(angle)),
        _scale(cross, math.sin(angle)),
        _scale(axis, _dot(axis, point) * (1 - math.cos(angle))),
    )


def sticker_centre(index: int) -> tuple[Vector, Vector]:
    """Return (centre, outward normal) of one facelet on a cube of side 3."""
    face = FACES[index // 9]
    row, column = divmod(index % 9, 3)
    normal, right, down = FACE_AXES[face]
    return _add(_scale(normal, 1.5), _scale(right, column - 1), _scale(down, row - 1)), normal


def turn_direction(move: str) -> int:
    """Return the right-hand-rule sign of a move about its face's normal."""
    return 1 if move.endswith("'") else -1


def cube_svg(state: str, move: str | None = None) -> str:
    """Draw the cube from its top, front and right, part-way through *move*.

    The turning layer and the rest are convex boxes, so painting them far to
    near and skipping faces that point away gives correct overlaps.
    """
    camera: Vector = (1, 1, 1)
    scale, centre_x, centre_y = 58.0, 190.0, 190.0

    def project(point: Vector) -> str:
        x, y, z = point
        return (
            f"{centre_x + (x - z) * 0.866 * scale:.1f},"
            f"{centre_y + ((x + z) * 0.5 - y) * scale:.1f}"
        )

    def polygon(points: Sequence[Vector], fill: str, stroke: float) -> str:
        return (
            f'<polygon points="{" ".join(map(project, points))}" fill="{fill}" '
            f'stroke="{fill}" stroke-width="{stroke:g}" stroke-linejoin="round"/>'
        )

    axis = FACE_AXES[move[0] if move else "U"][0]
    angle = TURN_ANGLE * turn_direction(move) if move else 0.0
    # Each slab spans low..high along the axis: the turning layer, then the rest.
    slabs = [(0.5, 1.5, angle), (-1.5, 0.5, 0.0)] if move else [(-1.5, 1.5, 0.0)]
    if _dot(axis, camera) > 0:
        slabs.reverse()

    parts: list[str] = []
    for low, high, degrees in slabs:
        stickers: list[str] = []
        for face in FACES:
            normal, right, down = FACE_AXES[face]
            turned = _rotate(normal, axis, degrees)
            if _dot(turned, camera) <= 1e-6:
                continue

            def clamp(point: Vector) -> Vector:
                depth = _dot(point, axis)
                return _add(point, _scale(axis, min(max(depth, low), high) - depth))

            corners = [
                _rotate(
                    clamp(_add(_scale(normal, 1.5), _scale(right, a), _scale(down, b))),
                    axis,
                    degrees,
                )
                for a, b in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5))
            ]
            parts.append(polygon(corners, PLASTIC, 5))

            for index in range(FACE_OFFSET[face], FACE_OFFSET[face] + 9):
                centre, _ = sticker_centre(index)
                if not low < _dot(centre, axis) <= high:
                    continue
                half = 0.37
                points = [
                    _rotate(
                        _add(centre, _scale(right, a * half), _scale(down, b * half)),
                        axis,
                        degrees,
                    )
                    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
                stickers.append(polygon(points, face_hex(state[index]), 7))
        parts.extend(stickers)

    label = describe_move(move) if move else "The cube with white on top and green in front"
    return _svg(2 * centre_x, 2 * centre_y, "".join(parts), label)
