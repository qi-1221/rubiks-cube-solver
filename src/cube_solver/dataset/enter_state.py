"""Record one cube state.

    uv run python -m cube_solver.dataset.enter_state s007 --scramble "R U R' U2 F"
    uv run python -m cube_solver.dataset.enter_state s007 --moves 20   # generated

Leave the cube scrambled until the photos are off the phone. You can recover a
blurred batch only while the cube stays in the recorded state.

Do not type the state string by hand and do not read it off a photo.
Use ``cube.apply_moves(cube.SOLVED, scramble)``. Capture rules live in
the README section "Photographing a cube".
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
    ScrambleSource,
    Status,
    is_state_id,
)

#: One move: a face letter with an optional prime or double-turn suffix.
MOVE_RE = re.compile(r"[URFDLB]['2]?")


def parse_scramble(text: str) -> str:
    """Normalise a pasted scramble into single-space-separated moves.

    Accepts the newlines and runs of spaces that csTimer's copy button emits.
    Accepts ``U/U'/U2`` with or without spaces between them. Raises
    ``ValueError`` naming the first invalid token. A typo here creates a wrong
    label for 54 stickers.

    Does not reorder or simplify the moves. The caller records the string so the
    inverse scramble stays exact.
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

    Raises ``ValueError`` if the scramble is empty. An empty scramble would record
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
        "See 'Photographing a cube' in the README."
    )


def record_pending(
    state_id: str,
    *,
    scramble: str,
    state: str,
    source: ScrambleSource,
    session_id: str,
    cube_id: str = "",
    camera: str = "",
    background: str = "",
    lighting: str = "",
    notes: str = "",
    labels_path: Path = LABELS_CSV,
) -> str:
    """Insert or update the label row and return ``"inserted"`` or ``"updated"``.

    If the state already exists, preserve photo and check metadata. Update
    scramble/state metadata only when they match the recorded scramble and state.
    """
    if not is_state_id(state_id):
        raise ValueError(f"{state_id} is not a valid state id")

    scramble = parse_scramble(scramble)
    if state != cube.apply_moves(cube.SOLVED, scramble):
        raise ValueError(f"{state_id}: state is not cube.apply_moves(SOLVED, scramble)")

    rows = dataio.read_rows(labels_path, LABEL_COLUMNS) if labels_path.exists() else []
    existing = next((candidate for candidate in rows if candidate["state_id"] == state_id), None)

    if existing is None:
        row = {column: "" for column in LABEL_COLUMNS}
        status = Status.PENDING_PHOTOS.value
    else:
        row = dict(existing)
        if row.get("facelet_string") and row["facelet_string"] != state:
            raise ValueError(
                f"{state_id} already has a different facelet_string; refusing to overwrite"
            )
        if row.get("scramble") and parse_scramble(row["scramble"]) != scramble:
            raise ValueError(f"{state_id} already has a different scramble; refusing to overwrite")
        status = row.get("status") or Status.PENDING_PHOTOS.value

    row.update(
        state_id=state_id,
        facelet_string=state,
        scramble=scramble,
        scramble_source=source.value,
        cube_id=cube_id,
        lighting=lighting,
        session_id=session_id,
        camera=camera,
        background=background,
        notes=notes,
        status=status,
    )
    return dataio.upsert_row(labels_path, LABEL_COLUMNS, state_id, row)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.enter_state",
        description="Record the ground-truth state for one state.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("state_id", help="state id, e.g. s007")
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
    parser.add_argument("--lighting", default="", help="lighting condition for this state")
    parser.add_argument("--notes", default="", help="free-text note for this state")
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
            lighting=args.lighting,
            notes=args.notes,
            labels_path=args.labels_path,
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
