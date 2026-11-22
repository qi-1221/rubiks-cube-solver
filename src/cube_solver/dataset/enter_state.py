"""Record one planned cube state, then close it with two physical checks.

    # 1. before shooting: paste the scramble and record the label
    uv run python -m cube_solver.dataset.enter_state s007 --scramble "R U R' U2 F"
    uv run python -m cube_solver.dataset.enter_state s007 --moves 20   # generated

    # 2. after the photos are uploaded: record what the physical checks found
    uv run python -m cube_solver.dataset.enter_state s007 --undo --undo-check ok

The two invocations are deliberately separate. The cube must stay scrambled
until its photos are safely off the phone: a blurred batch is only recoverable
while the cube is still in the recorded state. The second invocation therefore
warns if ``data/raw/<state_id>/`` does not hold ``PHOTOS_PER_STATE`` photos.

``undo_check`` applies the inverse scramble. ``solveback`` executes the answer
from Kociemba's solver. Both are recorded as metadata for validation outside
this toolchain; this module never marks a state ``verified``.

The state string is never typed by hand and never read off a photo. It is
always ``cube.apply_moves(cube.SOLVED, scramble)``. Capture rules live in
README §Conventions and are not repeated here.
"""

from __future__ import annotations

import argparse
import re
from datetime import date
from pathlib import Path
from typing import Sequence

from .. import config, cube, dataio
from ..config import (
    LABELS_CSV,
    LABEL_COLUMNS,
    PHOTOS_PER_STATE,
    CheckResult,
    ScrambleSource,
    Status,
    is_state_id,
)
from . import plan_dataset

#: One move: a face letter with an optional prime or double-turn suffix.
MOVE_RE = re.compile(r"[URFDLB]['2]?")


def parse_scramble(text: str) -> str:
    """Normalise a pasted scramble into single-space-separated moves.

    Accepts the newlines and runs of spaces that csTimer's copy button emits,
    and accepts ``U/U'/U2`` with or without spaces between them. Raises
    ``ValueError`` naming the first invalid token, because a typo here becomes
    a wrong label for 54 stickers.

    Does not reorder or simplify the moves: the string is recorded verbatim
    so it can be inverted exactly.
    """
    compact = re.sub(r"\s+", "", text)
    tokens: list[str] = []
    position = 0
    while position < len(compact):
        match = MOVE_RE.match(compact, position)
        if match is None:
            raise ValueError(f"invalid scramble token near {compact[position : position + 4]!r}")
        tokens.append(match.group())
        position = match.end()
    if not tokens:
        raise ValueError("scramble is empty")
    return " ".join(tokens)


def state_from_scramble(scramble: str) -> str:
    """The 54-character ground truth: ``cube.apply_moves(cube.SOLVED, scramble)``.

    Raises ``ValueError`` if the scramble is empty, which would silently record
    a solved cube as a sample.
    """
    scramble = parse_scramble(scramble)
    return cube.apply_moves(cube.SOLVED, scramble)


def summary(state_id: str, scramble: str, state: str) -> str:
    """Text shown before shooting: the id, scramble and recorded facelets."""
    return (
        f"State: {state_id}\n"
        f"Scramble: {scramble}\n"
        f"Facelets: {state}\n"
        "Check the scramble against the physical cube before shooting. "
        "See README §Conventions for capture."
    )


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
    lighting: str = "",
    split: str = "",
    plan: bool = True,
) -> str:
    """Insert or update the ``pending_photos`` row and return ``"inserted"``/``"updated"``.

    With *plan* true, ``lighting`` and ``split`` come from ``plan.csv`` and an
    id outside the plan is refused. With *plan* false, both are declared by the
    caller, the plan is not read, and an existing label row is refused.

    Called before the photos are taken, so the id exists first and there is no
    manual photo-to-label matching afterwards.
    """
    scramble = parse_scramble(scramble)
    if state != cube.apply_moves(cube.SOLVED, scramble):
        raise ValueError(f"{state_id}: state is not cube.apply_moves(SOLVED, scramble)")

    if plan:
        plan_row = next(
            (row for row in plan_dataset.read_plan() if row["state_id"] == state_id), None
        )
        if plan_row is None:
            raise ValueError(f"{state_id} is not in the frozen plan")
        lighting = plan_row["lighting"]
        split = plan_row["split"]
    else:
        if not is_state_id(state_id):
            raise ValueError(f"{state_id} is not a valid state id")
        if labels_path.exists():
            existing = dataio.read_rows(labels_path, LABEL_COLUMNS)
            if any(row["state_id"] == state_id for row in existing):
                raise ValueError(
                    f"{state_id} already has a label in {labels_path}; refusing to overwrite"
                )

    row = {column: "" for column in LABEL_COLUMNS}
    row.update(
        state_id=state_id,
        facelet_string=state,
        scramble=scramble,
        scramble_source=source.value,
        cube_id=cube_id,
        lighting=lighting,
        split=split,
        session_id=session_id,
        camera=camera,
        background=background,
        notes=notes,
        status=Status.PENDING_PHOTOS.value,
    )
    return dataio.upsert_row(labels_path, LABEL_COLUMNS, state_id, row)


def existing_photo_count(state_id: str) -> int:
    """How many of the six expected photos are present under ``data/raw/<state_id>/``."""
    return sum(path.is_file() for path in config.photo_paths(state_id))


def record_undo(
    state_id: str,
    *,
    undo_check: CheckResult,
    solveback: CheckResult,
    notes: str = "",
    labels_path: Path = LABELS_CSV,
) -> None:
    """Store the two physical check results.

    A failed check sets ``status=needs_review``; a failed undo also adds a
    reshoot reminder, because the scramble itself is in doubt. Otherwise the
    status is left alone. This function never sets ``verified``: validation of
    the uploaded photos happens outside this toolchain.
    """
    rows = dataio.read_rows(labels_path, LABEL_COLUMNS)
    row = next((candidate for candidate in rows if candidate["state_id"] == state_id), None)
    if row is None:
        raise ValueError(f"{state_id} has no label in {labels_path}")

    status = row["status"]
    accumulated = row["notes"]
    if notes:
        accumulated = f"{accumulated}; {notes}" if accumulated else notes

    if undo_check == CheckResult.FAILED:
        status = Status.NEEDS_REVIEW.value
        reminder = "reshoot: the scramble itself is in doubt"
        accumulated = f"{accumulated}; {reminder}" if accumulated else reminder
    elif solveback == CheckResult.FAILED:
        status = Status.NEEDS_REVIEW.value

    row.update(
        undo_check=undo_check.value,
        solveback=solveback.value,
        notes=accumulated,
        status=status,
    )
    dataio.upsert_row(labels_path, LABEL_COLUMNS, state_id, row)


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
        "--no-plan",
        action="store_true",
        help="declare lighting and split here instead of copying them from plan.csv",
    )
    parser.add_argument("--lighting", default="", help="free-text lighting; required with --no-plan")
    parser.add_argument("--split", default="", help="optional split label; blank by default")
    parser.add_argument("--no-split", action="store_true", help="write an empty split label")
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
        "--dry-run",
        action="store_true",
        help="print the label that would be written, change nothing",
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
    try:
        if args.no_plan and not args.lighting:
            raise ValueError("--lighting is required with --no-plan")
        split = "" if args.no_split else args.split
        if args.undo:
            count = existing_photo_count(args.state_id)
            if count < PHOTOS_PER_STATE:
                print(f"warning: {args.state_id} has {count}/{PHOTOS_PER_STATE} photos")
            record_undo(
                args.state_id,
                undo_check=args.undo_check,
                solveback=args.solveback,
                notes=args.notes,
                labels_path=args.labels_path,
            )
            print(f"{args.state_id}: undo={args.undo_check} solveback={args.solveback}")
            return 0

        if args.scramble is not None:
            if args.source is None:
                raise ValueError("--source is required with --scramble")
            scramble = args.scramble
            source = args.source
        else:
            scramble = cube.random_scramble(args.moves)
            source = ScrambleSource.GENERATED

        normalized = parse_scramble(scramble)
        state = state_from_scramble(normalized)
        print(summary(args.state_id, normalized, state))
        if args.dry_run:
            print(f"would write {args.state_id} as pending_photos to {args.labels_path}")
            return 0

        result = record_pending(
            args.state_id,
            scramble=normalized,
            state=state,
            source=source,
            session_id=args.session or date.today().isoformat(),
            cube_id=args.cube_id,
            camera=args.camera,
            background=args.background,
            notes=args.notes,
            labels_path=args.labels_path,
            lighting=args.lighting,
            split=split,
            plan=not args.no_plan,
        )
        print(f"{result}: {args.state_id} pending_photos")
        return 0
    except (ValueError, dataio.DataIOError, OSError) as error:
        print(f"error: {error}")
        return 1


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: parse arguments and dispatch."""
    return run(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
