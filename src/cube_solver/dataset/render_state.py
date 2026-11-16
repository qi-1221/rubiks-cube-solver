"""Render a state's net, and a contact sheet of its photos next to that net.

    # the reference image that goes into data/raw/<state_id>/net.png
    uv run python -m cube_solver.dataset.render_state s007 --net-only
    # six photos above the net, for a human to check alignment and rotation
    uv run python -m cube_solver.dataset.render_state s007
    # every verified state at once
    uv run python -m cube_solver.dataset.render_state --all

Requires the ``dataset`` extra (Pillow)::

    uv sync --extra dataset

Two separate jobs, and the split matters:

``render_net_image(state)``
    Pure function of a 54-character string. Called by ``ingest`` to write
    ``net.png``, by the contact sheet here, and later by synthetic-data
    generation. It must never read a photo or a CSV — the net is the label
    made visible, so its only input is the label.

``build_contact_sheet(state_id)``
    The human check. Six photos in ``URFDLB`` order on top, the rendered net
    underneath. This is the only photo-side check that does not depend on
    ground truth, so it is the one that can catch a mistake the automated
    score shares.

The contact sheet is not a substitute for ``check_dataset``: 54 sheets is more
than anyone reviews properly, which is why the automated score exists. It is
there for the three-state pilot and for diagnosing a state the score rejects.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from ..config import LABELS_CSV, QA_DIR, RAW_DIR, Split


def render_net_image(
    state: str,
    *,
    cell: int = 96,
    labels: bool = True,
    border: int = 3,
) -> "object":
    """Render *state* as an unfolded net image (a ``PIL.Image.Image``).

    Same layout as ``terminal_net``: middle row ``L F R B``, ``U`` above ``F``,
    ``D`` below it. Each sticker is filled with ``config.COLOUR_RGB`` and, when
    *labels* is true, captioned with its facelet name (``U1``..``B9``) so the
    image can be compared against the README numbering.

    Raises ``ValueError`` if *state* is not 54 characters from ``URFDLB``.
    """
    raise NotImplementedError


def build_contact_sheet(
    state_id: str,
    *,
    raw_root: Path = RAW_DIR,
    labels_path: Path = LABELS_CSV,
    out: Path | None = None,
    cell: int = 96,
) -> Path:
    """Write ``data/qa/<state_id>.png`` and return its path.

    Layout, top to bottom:

    * the six photos in ``1_U``..``6_B`` order, each captioned with its file
      name and its best rotation offset;
    * the rendered net from ``labels.csv``, captioned with the state id, the
      scramble and the lighting/split.

    A missing photo is drawn as a grey placeholder with the expected name
    rather than skipped, so a 5-photo state stays visibly 5-photo.
    """
    raise NotImplementedError


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.render_state",
        description="Render a state's net and a photo-versus-net contact sheet.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "state_id",
        nargs="?",
        default=None,
        help="state to render; omit with --all",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="render every state that has six photos",
    )
    parser.add_argument(
        "--split",
        type=Split,
        choices=list(Split),
        default=None,
        help="with --all, restrict to one split",
    )
    parser.add_argument(
        "--net-only",
        action="store_true",
        help="write data/raw/<state_id>/net.png only, no contact sheet",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="output path (default: net.png in the raw folder, or data/qa/<state_id>.png)",
    )
    parser.add_argument("--cell", type=int, default=96, help="sticker size in pixels")
    parser.add_argument("--raw-root", type=Path, default=RAW_DIR, help="photos root")
    parser.add_argument("--qa-root", type=Path, default=QA_DIR, help="contact sheet root")
    parser.add_argument("--labels-path", type=Path, default=LABELS_CSV, help="labels file")
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    """Execute one invocation. Returns a process exit code."""
    raise NotImplementedError


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: parse arguments and dispatch."""
    return run(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
