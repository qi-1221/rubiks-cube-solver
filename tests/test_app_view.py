"""Tests for the app's SVG drawings."""

from __future__ import annotations

from xml.etree import ElementTree

import pytest

import app_view
from cube_solver.cube import FACES, MOVES, SOLVED, apply_moves


@pytest.mark.parametrize("move", [f"{face}{suffix}" for face in FACES for suffix in ("", "'")])
def test_drawn_turn_matches_the_move_table(move: str):
    """Finishing the drawn quarter turn must land every sticker where the move does."""
    axis = app_view.FACE_AXES[move[0]][0]
    places = {
        tuple(round(value, 3) for value in (*centre, *normal)): index
        for index in range(54)
        for centre, normal in [app_view.sticker_centre(index)]
    }
    assert len(places) == 54

    for target, source in enumerate(MOVES[move]):
        centre, normal = app_view.sticker_centre(source)
        if sum(a * b for a, b in zip(axis, centre)) > 0.5:
            degrees = 90 * app_view.turn_direction(move)
            centre = app_view._rotate(centre, axis, degrees)
            normal = app_view._rotate(normal, axis, degrees)
        key = tuple(round(value, 3) + 0.0 for value in (*centre, *normal))
        assert places[key] == target


@pytest.mark.parametrize("move", [None, *MOVES])
def test_cube_svg_is_valid_xml_inside_its_frame(move: str | None):
    root = ElementTree.fromstring(app_view.cube_svg(apply_moves(SOLVED, "R U F2"), move))
    size = float(root.attrib["viewBox"].split()[2])
    for polygon in root.iter("{http://www.w3.org/2000/svg}polygon"):
        values = [float(v) for pair in polygon.attrib["points"].split() for v in pair.split(",")]
        assert 0 <= min(values) and max(values) <= size


def test_net_shows_only_the_centre_of_an_unread_face():
    svg = app_view.net_svg({face: None for face in FACES}, label="net")
    assert svg.count(app_view.EMPTY) == 48
    ElementTree.fromstring(svg)


@pytest.mark.parametrize("face", FACES)
def test_guide_names_the_four_neighbours(face: str):
    ElementTree.fromstring(app_view.guide_svg(face))
    html = app_view.guide_html(face)
    for neighbour in app_view.FACE_GUIDE[face].values():
        assert f">{app_view.COLOUR_NAME[neighbour]}</span>" in html


def test_picture_is_an_image_with_alt_text():
    """``st.html`` drops inline SVG without an error, so it must never get any."""
    html = app_view.picture(app_view.cube_svg(SOLVED, "R"), 360)
    assert "<svg" not in html
    assert 'alt="Turn the right side clockwise"' in html


@pytest.mark.parametrize(
    ("move", "text"),
    [
        ("R", "Turn the right side clockwise"),
        ("U'", "Turn the top side counterclockwise"),
        ("B2", "Turn the back side halfway round"),
    ],
)
def test_describe_move(move: str, text: str):
    assert app_view.describe_move(move) == text
