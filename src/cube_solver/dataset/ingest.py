"""Move a batch of phone photos into ``data/raw/<state_id>/`` and score them.

    # 1. see the proposed mapping, change nothing
    uv run python -m cube_solver.dataset.ingest 2026-11-16-a --dry-run
    # 2. do it
    uv run python -m cube_solver.dataset.ingest 2026-11-16-a --confirm

Two input layouts are accepted, and the first is preferred when it exists:

``data/inbox/<state_id>/``
    One folder per state. The folder name *is* the join key, so mis-assignment
    is impossible in principle.

``data/inbox/<session_id>/``
    One bulk dump, grouped by capture time. This is what a phone actually makes
    easy, so it is supported — but it is only safe because of the ground-truth
    score below. A single missing photo shifts every state after it, and every
    shifted state is still internally consistent: nothing about the photos
    themselves reveals the error.

Why the score is the point of this script
-----------------------------------------
Each state's expected 54 stickers are already known from ``labels.csv``, so
this script can compare the six photos against that expectation and report an
agreement percentage. A correctly ordered batch scores ~100%; a shifted batch
scores ~15%. That turns the one silent failure mode into a loud one, and it
needs no face detection or perspective transform — just a bounding box and a
3x3 grid.

The score is a QA gate, never a result. It is computed from ground truth, so it
must not be reported as classifier accuracy and its output must never reach the
feature table.

Order of operations per state, all or nothing:

1. exactly ``PHOTOS_PER_STATE`` photos, or refuse the whole batch;
2. refuse to touch a state directory that already exists;
3. ``dataio.copy_photo`` under the canonical ``1_U.jpg`` .. ``6_B.jpg`` names;
4. render ``net.png`` from ``labels.csv``'s ``facelet_string``;
5. record ``n_photos``, ``photo_sha``, ``rotation_ok``, ``status=ingested``.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from ..config import INBOX_DIR, LABELS_CSV


@dataclass(frozen=True, slots=True)
class PhotoGroup:
    """One state's photos, with the evidence needed to accept or reject them."""

    state_id: str
    photos: tuple[Path, ...]
    #: ``"exif"``, ``"mtime"`` or ``"name"`` — which clock ordered these.
    time_source: str
    #: Fraction of the 54 cells that match the expected state, or ``None``.
    agreement: float | None = None
    #: Per-face best 90-degree offset; all zeros is the expectation.
    rotations: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class IngestPlan:
    """A proposed batch: what would move where, plus everything suspicious."""

    session_id: str
    groups: tuple[PhotoGroup, ...]
    warnings: tuple[str, ...]

    @property
    def acceptable(self) -> bool:
        """True if no warning is severe enough to block the batch."""
        raise NotImplementedError


def pending_states(session_id: str, labels_path: Path = LABELS_CSV) -> list[str]:
    """State ids for *session_id* still at ``pending_photos``, in plan shoot order.

    Raises ``ValueError`` if a state in the session is missing from the plan.
    """
    raise NotImplementedError


def build_plan(
    session_id: str,
    *,
    inbox: Path = INBOX_DIR,
    labels_path: Path = LABELS_CSV,
    order: str = "auto",
    max_gap_s: float | None = None,
    state_ids: Sequence[str] | None = None,
) -> IngestPlan:
    """Work out the photo-to-state mapping without touching any file.

    * If ``inbox/<state_id>/`` folders exist, use them and ignore the clock.
    * Otherwise group ``inbox/<session_id>/`` by capture time and zip the groups
      with *state_ids* (or :func:`pending_states`, in shoot order).
    * Refuse — as a warning, not an exception — when the group count does not
      equal the number of expected states, when any group is not exactly
      ``PHOTOS_PER_STATE`` long, or when a group's agreement is below the
      accepted threshold. Reporting rather than raising lets ``--dry-run`` show
      a whole broken batch at once.
    """
    raise NotImplementedError


def format_plan(plan: IngestPlan) -> str:
    """The mapping table printed to the user before anything is copied.

    One line per state: id, lighting, then each expected filename with the
    source photo above it, its capture time and which clock supplied it, and
    finally the agreement score and rotation offsets.
    """
    raise NotImplementedError


def execute(plan: IngestPlan, *, dry_run: bool = True) -> list[str]:
    """Apply *plan*. Returns one human-readable line per action taken.

    With ``dry_run`` nothing is written least of all to ``labels.csv``. On any
    failure mid-batch the already-copied states keep ``status=ingested``, so a
    rerun skips them instead of redoing work.
    """
    raise NotImplementedError


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.ingest",
        description="Move a photo batch into data/raw/<state_id>/ and score it against the labels.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("session_id", help="shooting session, e.g. 2026-11-16-a")
    parser.add_argument(
        "--order",
        choices=("auto", "exif", "mtime", "name"),
        default="auto",
        help="how to order photos inside the session dump",
    )
    parser.add_argument(
        "--time-gap",
        type=float,
        default=None,
        help="seconds of silence that separate two states (default: dataio.INTRA_STATE_MAX_GAP_S)",
    )
    parser.add_argument(
        "--state-ids",
        default=None,
        help="explicit comma-separated state ids for the groups, in capture order",
    )
    parser.add_argument(
        "--min-agreement",
        type=float,
        default=0.9,
        help="reject a state whose ground-truth agreement is below this",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="actually copy files and update labels.csv",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the mapping and change nothing (the default when --confirm is absent)",
    )
    parser.add_argument("--inbox", type=Path, default=INBOX_DIR, help="inbox root")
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
