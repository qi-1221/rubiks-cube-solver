"""Acceptance criteria for ``cube_solver.terminal_net``.

The net is the human check before a state is shot, so the tests are about the
layout being readable and unambiguous rather than about pretty output: the
right nine characters on the right face, ``U`` above ``F``, ``D`` below it, and
no ANSI escape codes when the output is redirected.

    uv run pytest -q tests/test_terminal_net.py
"""

import pytest

pytestmark = pytest.mark.skip(reason="terminal_net not implemented yet")


def test_face_stickers_returns_nine_in_row_major_order():
    """For the solved cube every face is nine identical letters, so use a
    scrambled state and compare against ``config``/``cube`` slicing."""


def test_render_face_has_three_lines_of_three_cells():
    """Three rows, each containing three letters in order, whatever the
    colour setting."""


def test_render_net_puts_u_above_f_and_d_below():
    """F's first line index is between U's and D's, and U and D are indented by
    exactly one face width, so the cross shape is preserved."""


def test_render_net_has_no_trailing_whitespace():
    """Trailing spaces break copy-paste into an issue and diff badly."""


def test_render_net_rejects_a_short_state():
    """ValueError naming the length, not a partially drawn net."""


def test_render_net_rejects_an_unknown_letter():
    """A 54-character string with an X in it is a bug upstream; refuse to draw
    it as if it were a sticker."""


def test_plain_output_contains_no_ansi():
    """colour=False must be pure ASCII, so it survives redirection and diffing."""


def test_supports_colour_honours_no_color():
    """NO_COLOR=1 disables colour, FORCE_COLOR=1 enables it, and a non-TTY
    stream gets plain text."""
