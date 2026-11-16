"""Freeze ``data/plan.csv``: which state is shot under which lighting, in what order.

    uv run python -m cube_solver.dataset.plan_dataset [--seed N] [--force] [--dry-run]

The plan deliberately carries **no scrambles**. Scrambles are pasted from
csTimer at entry time and recorded in ``labels.csv``, because the 54-character
state must be computed by ``cube.py`` from the scramble rather than known in
advance.

Allocation, taken from ``config.py``:

* 4 standard lightings x 12 states = 48 states, split 9 train / 3 test per
  lighting, so 36 train and 12 test;
* 6 ``stress_glare`` states, held out of training and used only as the
  lighting-generalisation stress set;
* 6 ``spare`` rows, so a ruined state is replaced by editing that row instead
  of regenerating a file whose split is already published.

The plan is frozen once written and committed. Re-running it without
``--force`` fails on purpose: changing the split after any result has been
reported makes that result unreproducible.

Editing rules for the spare rows: change ``notes`` (and ``lighting`` if the
replacement is shot under a different condition) and keep ``split``, so the
allocation never drifts.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from ..config import PLAN_COLUMNS, PLAN_CSV


def build_plan(*, seed: int | None = None) -> list[dict[str, str]]:
    """Build the frozen plan rows in ``PLAN_COLUMNS`` order.

    * State ids are ``s001``..``s060`` in allocation order, not shooting order,
      so a state keeps its id whatever sequence the sessions happen in.
    * ``shoot_order`` is the index within its lighting block, 1-based. The order
      of states inside a block is shuffled with *seed*; ``seed=None`` means a
      fresh shuffle.
    * Rows are grouped by lighting, because lighting is effectively fixed per
      shooting session: the rig and the lamp stay put for a whole block. This
      confound (session == lighting) is recorded rather than hidden, so the
      analysis can check for a session effect within a lighting.
    * Spare rows get ``split=spare`` and an empty ``lighting``; they inherit
      whichever condition they replace.
    """
    raise NotImplementedError


def read_plan(path: Path = PLAN_CSV) -> list[dict[str, str]]:
    """Read the plan and validate it against :data:`PLAN_COLUMNS`.

    Raises ``dataio.DataIOError`` if the file is missing, the header is wrong,
    or the ids are not ``s001``..``sNNN`` in ascending order with no gaps.
    """
    raise NotImplementedError


def write_plan(rows: Sequence[dict[str, str]], path: Path = PLAN_CSV, *, force: bool = False) -> None:
    """Write *rows* to *path* atomically, refusing to overwrite unless *force*.

    Prints a one-line summary per lighting: how many train, test, stress and
    spare rows it contains, so a wrong allocation is visible before commit.
    """
    raise NotImplementedError


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.plan_dataset",
        description="Write data/plan.csv once. The split is frozen and committed.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="seed for shuffling states within a lighting block; omit for a fresh shuffle",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite an existing plan (invalidates any result already reported)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the plan instead of writing it",
    )
    parser.add_argument(
        "--plan-path",
        type=Path,
        default=PLAN_CSV,
        help="where to write the plan",
    )
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    """Execute one invocation. Returns a process exit code."""
    raise NotImplementedError


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: parse arguments and dispatch."""
    return run(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
