"""Extract one row per sticker into ``data/patches.csv`` — the training table.

    uv run python -m cube_solver.dataset.extract_patches
    uv run python -m cube_solver.dataset.extract_patches --state-id s001 --state-id s002
    uv run python -m cube_solver.dataset.extract_patches --overwrite

Requires the ``dataset`` extra (Pillow, NumPy, OpenCV)::

    uv sync --extra dataset

One row per sticker: 54 rows per state, so 54 usable states give 2916 rows.
Rows are keyed by ``state_id``, and **``state_id`` is the only unit of
independence**. The 54 stickers of one state share a lighting, a white
balance and a physical cube, so any split or cross-validation group must be by
state. Splitting by sticker inflates every score you report.

Leakage rule
------------
``expected_colour`` is written for analysis only. It is never a feature, and
neither is anything derived from it. If you want to see how a model fails, join
on it after training; if a model is fed it, the numbers mean nothing. The
centre-relative features (``rel_l/a/b``) use the *measured* centre of that face,
not the expected one, which is why they are legitimate.

Column meanings, for the ones whose name is not enough:

``rel_l``, ``rel_a``, ``rel_b``
    The sticker's L*a*b* minus the L*a*b* of its own face's centre. This is the
    per-image white balance in feature form, and it is the single feature that
    should beat raw RGB under a lighting shift.

``lab_l``, ``lab_a``, ``lab_b``
    Raw CIE L*a*b*, computed with D65. Kept alongside the relative version so
    the ablation in the README can separate the two effects.

``glare``
    Fraction of the sampled disc above the 99th percentile brightness or below
    near-zero saturation. High values mark specular highlights, which is the
    failure mode the stress set exists to measure.

``facelet_index``
    0-53 in Kociemba order, i.e. ``config``/``cube`` numbering, so this table
    joins to ``facelet_string`` without any ordering assumptions.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from ..config import LABELS_CSV, PATCHES_CSV, RAW_DIR


@dataclass(frozen=True, slots=True)
class Patch:
    """One sampled sticker. Field order matches ``config.PATCH_COLUMNS``."""

    state_id: str
    face: str
    row: int
    col: int
    facelet_index: int
    expected_colour: str
    r: float
    g: float
    b: float
    lab_l: float
    lab_a: float
    lab_b: float
    rel_l: float
    rel_a: float
    rel_b: float
    glare: float
    image_path: str

    def as_row(self) -> dict[str, str]:
        """Render as CSV-ready strings, ``PATCH_COLUMNS`` order. Floats to 4 dp."""
        raise NotImplementedError


def sample_patch(
    image_path: Path,
    *,
    row: int,
    col: int,
    sample_fraction: float = 0.5,
) -> tuple[tuple[float, float, float], tuple[float, float, float], float]:
    """Median colour, Lab colour and glare fraction for one cell of one photo.

    Returns ``((r, g, b), (L, a, b), glare)``, all medians over the same
    centred disc that ``check_dataset.sample_face`` uses, so the QA score and
    the training table cannot disagree about what a sticker looks like.
    """
    raise NotImplementedError


def extract_state(
    state_id: str,
    *,
    labels_path: Path = LABELS_CSV,
    raw_root: Path = RAW_DIR,
    sample_fraction: float = 0.5,
) -> list[Patch]:
    """All 54 patches of *state_id*, in ``URFDLB`` and row-major order.

    Raises ``ValueError`` unless the state is ``verified`` and has six photos:
    extracting from an unverified state is how a bad label gets baked into a
    training set.
    """
    raise NotImplementedError


def extract_all(
    *,
    labels_path: Path = LABELS_CSV,
    raw_root: Path = RAW_DIR,
    state_ids: Sequence[str] | None = None,
    splits: Sequence[str] | None = None,
) -> list[Patch]:
    """Extract every selected state. Defaults to ``train``, ``test`` and ``stress``.

    Prints a per-split count and refuses to return anything if a state yields a
    number of patches other than 54.
    """
    raise NotImplementedError


def write_patches(
    patches: Sequence[Patch],
    path: Path = PATCHES_CSV,
    *,
    overwrite: bool = False,
) -> int:
    """Write the table atomically and return the row count.

    Refuses to overwrite unless *overwrite*, and prints the state count, the
    row count and the ground-truth colour balance, so a class gap is visible
    before anything is trained on it.
    """
    raise NotImplementedError


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.extract_patches",
        description="Build the per-sticker training table from verified states.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--state-id",
        action="append",
        default=None,
        help="extract only these state ids (repeatable)",
    )
    parser.add_argument(
        "--split",
        action="append",
        choices=("train", "test", "stress", "spare"),
        default=None,
        help="restrict to these splits (repeatable); default is train, test and stress",
    )
    parser.add_argument(
        "--sample-fraction",
        type=float,
        default=0.5,
        help="side of the sampled disc as a fraction of a cell",
    )
    parser.add_argument("--overwrite", action="store_true", help="replace an existing table")
    parser.add_argument("--out", type=Path, default=PATCHES_CSV, help="output table")
    parser.add_argument("--labels-path", type=Path, default=LABELS_CSV, help="labels file")
    parser.add_argument("--raw-root", type=Path, default=RAW_DIR, help="photos root")
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    """Execute one invocation. Returns a process exit code."""
    raise NotImplementedError


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: parse arguments and dispatch."""
    return run(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
