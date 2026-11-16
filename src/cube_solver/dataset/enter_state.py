"""Start a state and, later, close it with two independent physical checks.

    # 1. before shooting: paste the scramble, confirm the net, record the label
    uv run python -m cube_solver.dataset.enter_state s007 --scramble "R U R' U2 F"
    uv run python -m cube_solver.dataset.enter_state s007 --moves 20   # generated

    # 2. after ingest passes: unscramble and record what happened
    uv run python -m cube_solver.dataset.enter_state s007 --undo --undo-check ok

The two invocations are deliberately separate. **The cube must stay scrambled
until its photos are off the phone and ``check_dataset`` has passed**, because
a blurred or mis-ordered batch is only recoverable while the cube is still in
the recorded state. The second invocation therefore warns if
``data/raw/<state_id>/`` does not hold ``PHOTOS_PER_STATE`` photos.

Why two checks rather than one (``cube.py`` raises nothing, it just computes):

``undo_check``
    Apply ``cube.invert_moves(scramble)``: exactly the moves that were made,
    in reverse. Proves the scramble was applied faithfully, and costs ~20
    mechanical turns you have already made once.

``solveback``
    Run ``kociemba.solve(facelet_string)`` and execute the answer. Proves the
    *physical cube* matches the *recorded label*, which is what actually gets
    trained on. Costs ~20 turns you have never made before, so it is the more
    error-prone of the two.

Decision rule when one fails:

===========================  ==================  ==============================
``undo_check``               ``solveback``       conclusion
===========================  ==================  ==============================
ok                           ok                  record and move on
ok                           failed              the *label* is wrong, or the
                                                 solution was mis-executed:
                                                 ``status=needs_review``
failed                       either              the scramble was misapplied:
                                                 reshoot the state
===========================  ==================  ==============================

The state string is never typed by hand and never read off a photo. It is
always ``cube.apply_moves(cube.SOLVED, scramble)``.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from ..config import LABELS_CSV, CheckResult, ScrambleSource


def parse_scramble(text: str) -> str:
    """Normalise a pasted scramble into single-space-separated moves.

    Accepts the newlines and runs of spaces that csTimer's copy button emits,
    and accepts ``U/U'/U2`` with or without spaces between them. Raises
    ``ValueError`` naming the first invalid token, because a typo here becomes
    a wrong label for 54 stickers.

    Does **not** reorder or simplify the moves: the string is recorded verbatim
    so it can be inverted exactly.
    """
    raise NotImplementedError


def state_from_scramble(scramble: str) -> str:
    """The 54-character ground truth: ``cube.apply_moves(cube.SOLVED, scramble)``.

    Raises ``ValueError`` if the scramble is empty, which would silently record
    a solved cube as a sample.
    """
    raise NotImplementedError


def briefing(state_id: str, scramble: str, state: str) -> str:
    """Text shown before shooting: id, scramble, state, and the coloured net.

    Ends with the capture reminder — rotate the cube, never peel or rotate
    stickers, one face per photo, in ``URFDLB`` order.
    """
    raise NotImplementedError


def confirm(question: str = "Does the net match the cube?") -> bool:
    """Ask a yes/no question on stdin. Non-interactive stdin counts as ``no``."""
    raise NotImplementedError


def record_pending(
    state_id: str,
    *,
    scramble: str,
    state: str,
    source: ScrambleSource,
    session_id: str,
    cube_id: str,
    camera: str = "",
    background: str = "",
    notes: str = "",
    labels_path: Path = LABELS_CSV,
) -> str:
    """Insert or update the ``pending_photos`` row and return ``"inserted"``/``"updated"``.

    ``lighting`` and ``split`` are copied from ``plan.csv`` rather than passed
    in, so a state can never disagree with the frozen plan. Raises
    ``ValueError`` if *state_id* is not in the plan.

    Called *before* the photos are taken, so the id exists first and there is
    no manual photo-to-label matching afterwards.
    """
    raise NotImplementedError


def existing_photo_count(state_id: str) -> int:
    """How many of the six expected photos are present under ``data/raw/<state_id>/``."""
    raise NotImplementedError


def record_undo(
    state_id: str,
    *,
    undo_check: CheckResult,
    solveback: CheckResult,
    notes: str = "",
    labels_path: Path = LABELS_CSV,
) -> None:
    """Store the two check results and apply the decision rule from the docstring.

    * ``undo_check=failed`` → ``status=needs_review`` and the notes say to
      reshoot, because the scramble itself is in doubt.
    * ``solveback=failed`` with ``undo_check=ok`` → ``status=needs_review``.
    * both ``ok`` → the status is left for ``check_dataset`` to raise to
      ``verified``; this function never sets ``verified``, because the photo
      check is what verifies the photos.
    """
    raise NotImplementedError


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.enter_state",
        description="Record the ground-truth state for one planned state, then close it with checks.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("state_id", help="planned state id, e.g. s007")
    parser.add_argument(
        "--scramble",
        default=None,
        help="scramble pasted from csTimer; omit to generate one locally",
    )
    parser.add_argument(
        "--source",
        type=ScrambleSource,
        choices=list(ScrambleSource),
        default=None,
        help="where the scramble came from (required with --scramble)",
    )
    parser.add_argument(
        "--moves",
        type=int,
        default=20,
        help="length of a locally generated scramble, used when --scramble is omitted",
    )
    parser.add_argument(
        "--session",
        default=None,
        help="shooting session id; defaults to today's date",
    )
    parser.add_argument("--cube-id", default="", help="which physical cube")
    parser.add_argument("--camera", default="", help="phone or webcam model")
    parser.add_argument("--background", default="", help="mat or surface used")
    parser.add_argument("--notes", default="", help="free-text note for this state")
    parser.add_argument(
        "--undo",
        action="store_true",
        help="second invocation: record the physical checks instead of creating the state",
    )
    parser.add_argument(
        "--undo-check",
        type=CheckResult,
        choices=list(CheckResult),
        default=CheckResult.SKIPPED,
        help="result of applying the inverse scramble",
    )
    parser.add_argument(
        "--solveback",
        type=CheckResult,
        choices=list(CheckResult),
        default=CheckResult.SKIPPED,
        help="result of executing kociemba.solve(recorded state)",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="skip the net confirmation prompt",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the briefing and the row that would be written, change nothing",
    )
    parser.add_argument(
        "--labels-path",
        type=Path,
        default=LABELS_CSV,
        help="labels file to update",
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
