"""Render a cube state as an unfolded cross-net in the terminal.

This is the human check that runs *before* any photo is taken: paste the
scramble, see the net the software believes it produced, compare it to the
cube in your hands. It uses the same ``URFDLB`` facelet order and the same
row-major sticker numbering as ``cube.py`` and the README layout, so a
character in the net is a sticker index you can point at.

Layout drawn (middle row is ``L F R B``, ``U`` above ``F``, ``D`` below it):

    ┌───────────┐
    │ U1  U2  U3│
    │ U4  U5  U6│
    │ U7  U8  U9│
┌───────────┬───────────┬───────────┬───────────┐
│ L1  L2  L3│ F1  F2  F3│ R1  R2  R3│ B1  B2  B3│
│ ...
    ┌───────────┐
    │ D1  D2  D3│
    │ ...

Nothing here renders images; the PNG net for ``data/raw/<state_id>/`` is built
by ``render_state.py`` from the same primitive.
"""

from __future__ import annotations

from typing import Final, Sequence

from .cube import STATE_LENGTH
from .config import COLOUR_NAME

#: Faces on the middle row of the unfolded net, left to right.
UNFOLD_ROW: Final[tuple[str, ...]] = ("L", "F", "R", "B")

#: Faces stacked above and below ``F``.
UNFOLD_ABOVE: Final[str] = "U"
UNFOLD_BELOW: Final[str] = "D"

#: Characters per sticker cell, including the gap that follows it.
CELL_WIDTH: Final = 4

#: ANSI background colours per colour name, used when output is not plain.
ANSI_BACKGROUND: Final[dict[str, str]] = {}


def face_stickers(state: str, face: str) -> str:
    """The nine stickers of *face*, row-major, as they appear in *state*.

    Raises ``ValueError`` for an unknown face or a state that is not 54 chars.
    """
    raise NotImplementedError


def render_face(state: str, face: str, *, colour: bool = True) -> list[str]:
    """Three lines of text for one face, each three cells wide.

    With ``colour=False`` each cell is the sticker letter plus a space, e.g.
    ``"U  U  U  "``. With ``colour=True`` the letter is drawn on an ANSI
    background of :data:`cube_solver.config.COLOUR_RGB`, which makes a wrong
    face obvious at a glance in a terminal that supports it.
    """
    raise NotImplementedError


def render_row(state: str, faces: Sequence[str], *, colour: bool = True) -> list[str]:
    """Three lines for a horizontally adjacent run of faces, joined in order."""
    raise NotImplementedError


def render_net(state: str, *, colour: bool = True) -> str:
    """The full unfolded net, indented so ``U`` and ``D`` sit above and below ``F``.

    The returned string ends with a newline and contains no trailing spaces.
    Raises ``ValueError`` if *state* is not exactly ``STATE_LENGTH`` characters
    or contains a letter outside ``URFDLB``.
    """
    raise NotImplementedError


def supports_colour(stream: object | None = None) -> bool:
    """True if colour output should be used.

    Honours ``NO_COLOR`` and ``FORCE_COLOR`` and otherwise asks *stream* (or
    ``sys.stdout``) whether it is a TTY, so redirected output stays plain text
    and diffable.
    """
    raise NotImplementedError


__all__ = [
    "ANSI_BACKGROUND",
    "CELL_WIDTH",
    "UNFOLD_ABOVE",
    "UNFOLD_BELOW",
    "UNFOLD_ROW",
    "face_stickers",
    "render_face",
    "render_net",
    "render_row",
    "supports_colour",
]
