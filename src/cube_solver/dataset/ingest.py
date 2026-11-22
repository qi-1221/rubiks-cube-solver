"""Copy a batch of phone photos into ``data/raw/<state_id>/`` and record it.

    # 1. see the proposed mapping, change nothing
    uv run python -m cube_solver.dataset.ingest 2026-11-16-a --dry-run
    # 2. do it
    uv run python -m cube_solver.dataset.ingest 2026-11-16-a --confirm

Two input layouts are accepted, and the first is preferred when it exists:

``data/inbox/<state_id>/``
    One folder per state. The folder name is the join key, so a photo cannot be
    assigned to the wrong state by this script.

``data/inbox/<session_id>/``
    One bulk dump, grouped by capture time. This is what a phone makes easy.
    A missing photo shifts every later group, and the photos themselves cannot
    reveal that: check the dry-run mapping against the phone before confirming.

The script reads no pixels and renders no images. It checks counts, refuses to
overwrite an existing state directory, copies photos under canonical names,
hashes them, and advances the label to ``ingested``. Scramble and sticker
labels are owned by ``enter_state`` and are never changed here.

Order of operations per state, all or nothing:

1. exactly ``PHOTOS_PER_STATE`` photos, or refuse the whole batch;
2. refuse to touch a state directory that already exists;
3. ``dataio.copy_photo`` under the canonical ``1_U.jpg`` .. ``6_B.jpg`` names;
4. record ``n_photos``, ``photo_sha``, ``captured_at`` and ``status=ingested``.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .. import config, dataio
from ..config import INBOX_DIR, LABELS_CSV, PHOTOS_PER_STATE
from . import plan_dataset

#: Photo extensions accepted by the inbox. Convert HEIC/PNG before ingest.
PHOTO_SUFFIXES: frozenset[str] = frozenset({".jpg", ".jpeg"})


@dataclass(frozen=True, slots=True)
class PhotoGroup:
    """One state's photos, with the evidence needed to accept or reject them."""

    state_id: str
    photos: tuple[Path, ...]
    #: ``"exif"``, ``"mtime"`` or ``"name"`` — which clock ordered these.
    time_source: str
    #: Copied from the label so :func:`format_plan` needs no second CSV read.
    lighting: str = ""


@dataclass(frozen=True, slots=True)
class IngestPlan:
    """A proposed batch: what would be copied where, plus everything suspicious."""

    session_id: str
    groups: tuple[PhotoGroup, ...]
    warnings: tuple[str, ...] = ()
    #: Problems that stop the batch: wrong counts, missing labels, existing output.
    blockers: tuple[str, ...] = ()

    @property
    def acceptable(self) -> bool:
        """True if no blocker was found.

        Warnings make an ordering choice visible; only blockers stop the batch.
        """
        return not self.blockers


def _photo_files(directory: Path) -> list[Path]:
    """JPEGs directly inside *directory*, sorted by path for stable errors."""
    if not directory.is_dir():
        return []
    return sorted(
        path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in PHOTO_SUFFIXES
    )


def _order_photos(paths: Sequence[Path], order: str) -> list[Path]:
    """Order photos inside one group, without reading their pixels."""
    if order == "name":
        return sorted(paths, key=lambda path: (path.name, str(path)))
    if order == "mtime":
        return sorted(paths, key=lambda path: (dataio.file_mtime(path), path.name))
    return dataio.sort_photos(paths)


def _time_source(path: Path, order: str) -> str:
    """Which clock supplied the ordering for one photo."""
    if order == "name":
        return "name"
    if order == "mtime":
        return "mtime"
    return dataio.capture_time_source(path)


def _time_text(path: Path, order: str) -> str:
    """Human-readable capture time for :func:`format_plan`."""
    if order == "name":
        return path.name
    moment = dataio.photo_capture_time(path)
    return "unknown" if moment is None else moment.strftime("%Y-%m-%d %H:%M:%S")


def _group_bulk_photos(
    photos: Sequence[Path], *, order: str, max_gap_s: float | None
) -> list[list[Path]]:
    """Chunk one bulk dump into candidate six-photo states."""
    if order == "name":
        ordered = _order_photos(photos, order)
        return [ordered[i : i + PHOTOS_PER_STATE] for i in range(0, len(ordered), PHOTOS_PER_STATE)]
    if order == "mtime":
        ordered = _order_photos(photos, order)
        gap = dataio.INTRA_STATE_MAX_GAP_S if max_gap_s is None else max_gap_s
        groups: list[list[Path]] = []
        current: list[Path] = []
        previous: datetime | None = None
        for path in ordered:
            moment = dataio.file_mtime(path)
            if current and (moment - previous).total_seconds() > gap:  # type: ignore[operator]
                groups.append(current)
                current = []
            current.append(path)
            previous = moment
        if current:
            groups.append(current)
        return groups
    return dataio.group_photos(photos, dataio.INTRA_STATE_MAX_GAP_S if max_gap_s is None else max_gap_s)


def _earliest_capture(photos: Sequence[Path]) -> str:
    """Earliest EXIF time in the group, with mtime as the visible fallback."""
    moments = [dataio.exif_datetime(path) for path in photos]
    if all(moment is not None for moment in moments):
        earliest = min(moment for moment in moments if moment is not None)
    else:
        fallback = [dataio.photo_capture_time(path) for path in photos]
        available = [moment for moment in fallback if moment is not None]
        earliest = min(available) if available else datetime.now(tz=timezone.utc)
    return earliest.isoformat()


def pending_states(
    session_id: str, labels_path: Path = LABELS_CSV, *, plan: bool = True
) -> list[str]:
    """State ids for *session_id* still at ``pending_photos``.

    With *plan* true, ids are checked against the frozen plan and sorted by
    shoot order. With *plan* false, the plan is not read and ids sort naturally.
    """
    rows = dataio.read_rows(labels_path, config.LABEL_COLUMNS)
    pending = [
        row
        for row in rows
        if row["session_id"] == session_id and row["status"] == config.Status.PENDING_PHOTOS
    ]
    if plan:
        plan_rows = {row["state_id"]: row for row in plan_dataset.read_plan()}
        unknown = [row["state_id"] for row in pending if row["state_id"] not in plan_rows]
        if unknown:
            raise ValueError(f"not in the frozen plan: {', '.join(sorted(unknown))}")
        return [
            row["state_id"]
            for row in sorted(pending, key=lambda row: int(plan_rows[row["state_id"]]["shoot_order"]))
        ]
    return [
        row["state_id"] for row in sorted(pending, key=lambda row: config.parse_state_id(row["state_id"]))
    ]


def build_plan(
    session_id: str,
    *,
    inbox: Path = INBOX_DIR,
    labels_path: Path = LABELS_CSV,
    order: str = "auto",
    max_gap_s: float | None = None,
    state_ids: Sequence[str] | None = None,
    plan: bool = True,
) -> IngestPlan:
    """Work out the photo-to-state mapping without touching any file.

    * If ``inbox/<state_id>/`` folders exist, use them and ignore the clock.
    * Otherwise group ``inbox/<session_id>/`` by capture time and zip the groups
      with *state_ids* (or :func:`pending_states`, in shoot order).
    * Report — as a blocker, not an exception — when the group count does not
      equal the number of expected states, when any group is not exactly
      ``PHOTOS_PER_STATE`` long, or when its output directory already exists.
      Reporting rather than raising lets ``--dry-run`` show a whole broken
      batch at once.
    """
    if order not in ("auto", "exif", "mtime", "name"):
        raise ValueError(f"unknown photo order: {order!r}")
    ids = (
        list(state_ids)
        if state_ids is not None
        else pending_states(session_id, labels_path, plan=plan)
    )
    labels = {
        row["state_id"]: row
        for row in dataio.read_rows(labels_path, config.LABEL_COLUMNS)
    }
    blockers: list[str] = []
    warnings: list[str] = []
    for state_id in ids:
        if state_id not in labels:
            blockers.append(f"{state_id}: no label in {labels_path}")
        if config.raw_dir(state_id).exists():
            blockers.append(f"{state_id}: {config.raw_dir(state_id)} already exists")

    inbox_root = Path(inbox)
    per_state = [inbox_root / state_id for state_id in ids]
    groups: list[PhotoGroup] = []

    if any(directory.is_dir() for directory in per_state):
        for state_id, directory in zip(ids, per_state):
            if not directory.is_dir():
                blockers.append(f"{state_id}: missing {directory}")
                continue
            photos = _order_photos(_photo_files(directory), order)
            if len(photos) != PHOTOS_PER_STATE:
                blockers.append(
                    f"{state_id}: {directory} has {len(photos)} photos, expected {PHOTOS_PER_STATE}"
                )
                continue
            groups.append(
                PhotoGroup(
                    state_id=state_id,
                    photos=tuple(photos),
                    time_source=_time_source(photos[0], order),
                    lighting=labels.get(state_id, {}).get("lighting", ""),
                )
            )
    else:
        bulk_dir = inbox_root / session_id
        photos = _photo_files(bulk_dir)
        candidate_groups = _group_bulk_photos(photos, order=order, max_gap_s=max_gap_s)
        expected_photos = len(ids) * PHOTOS_PER_STATE
        if len(candidate_groups) != len(ids) or len(photos) != expected_photos:
            blockers.append(
                f"{bulk_dir}: expected {expected_photos} photos in {len(ids)} groups, "
                f"found {len(photos)} photos in {len(candidate_groups)} groups"
            )
        for index, candidate in enumerate(candidate_groups):
            state_id = ids[index] if index < len(ids) else f"extra-{index + 1}"
            if len(candidate) != PHOTOS_PER_STATE:
                blockers.append(
                    f"group {index + 1} ({state_id}) has {len(candidate)} photos, "
                    f"expected {PHOTOS_PER_STATE}"
                )
                continue
            groups.append(
                PhotoGroup(
                    state_id=state_id,
                    photos=tuple(candidate),
                    time_source=_time_source(candidate[0], order),
                    lighting=labels.get(state_id, {}).get("lighting", ""),
                )
            )

    for group in groups:
        if group.time_source != "exif":
            warnings.append(
                f"{group.state_id}: {len(group.photos)} photos ordered by "
                f"{group.time_source}; check the mapping before confirming"
            )

    return IngestPlan(
        session_id=session_id,
        groups=tuple(groups),
        warnings=tuple(warnings),
        blockers=tuple(blockers),
    )


def format_plan(plan: IngestPlan) -> str:
    """The mapping table printed to the user before anything is copied.

    One line per state: id, lighting, then each expected filename with the
    source photo above it, its capture time and which clock supplied it.
    """
    if not plan.groups:
        return f"{plan.session_id}: no photo groups"
    lines: list[str] = []
    for group in plan.groups:
        lines.append(f"{group.state_id}  lighting={group.lighting}")
        for name, source in zip(config.PHOTO_FILENAMES, group.photos):
            lines.append(
                f"  {name} <- {source.name}  {_time_text(source, group.time_source)} "
                f"[{group.time_source}]"
            )
    if plan.warnings:
        lines.append("warnings:")
        lines.extend(f"  {warning}" for warning in plan.warnings)
    if plan.blockers:
        lines.append("blockers:")
        lines.extend(f"  {blocker}" for blocker in plan.blockers)
    return "\n".join(lines)


def execute(
    plan: IngestPlan,
    *,
    dry_run: bool = True,
    labels_path: Path = LABELS_CSV,
) -> list[str]:
    """Apply *plan*. Returns one human-readable line per action taken.

    With ``dry_run`` nothing is written, least of all to ``labels.csv``. On any
    failure mid-batch the already-copied states keep ``status=ingested``, so a
    rerun skips them instead of redoing work.
    """
    actions: list[str] = []
    if dry_run:
        for group in plan.groups:
            actions.append(f"would ingest {group.state_id}: {len(group.photos)} photos")
        return actions

    rows = dataio.read_rows(labels_path, config.LABEL_COLUMNS)
    by_id = {row["state_id"]: row for row in rows}

    for group in plan.groups:
        state_id = group.state_id
        row = by_id.get(state_id)
        if row is None:
            raise ValueError(f"{state_id}: no label in {labels_path}")
        destination = config.raw_dir(state_id)
        if destination.exists():
            raise dataio.DataIOError(f"{state_id}: refusing to overwrite {destination}")

        copied: list[Path] = []
        try:
            for source, name in zip(group.photos, config.PHOTO_FILENAMES):
                target = destination / name
                dataio.copy_photo(source, target)
                copied.append(target)

            row.update(
                n_photos=str(PHOTOS_PER_STATE),
                photo_sha=dataio.sha256_of_files(copied),
                captured_at=_earliest_capture(group.photos),
                status=config.Status.INGESTED.value,
            )
        except BaseException:
            for path in copied:
                path.unlink(missing_ok=True)
            if destination.exists() and not any(destination.iterdir()):
                destination.rmdir()
            raise
        dataio.upsert_row(labels_path, config.LABEL_COLUMNS, state_id, row)
        actions.append(f"{state_id}: ingested {PHOTOS_PER_STATE} photos -> {destination}")
    return actions


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m cube_solver.dataset.ingest",
        description="Copy a photo batch into data/raw/<state_id>/ and record it in labels.csv.",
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
    parser.add_argument(
        "--no-plan",
        action="store_true",
        help="accept state ids outside plan.csv when discovering pending states",
    )
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    """Execute one invocation. Returns a process exit code."""
    explicit = [value.strip() for value in args.state_ids.split(",")] if args.state_ids else None
    try:
        plan = build_plan(
            args.session_id,
            inbox=args.inbox,
            labels_path=args.labels_path,
            order=args.order,
            max_gap_s=args.time_gap,
            state_ids=explicit,
            plan=not args.no_plan,
        )
    except (OSError, ValueError, dataio.DataIOError) as error:
        print(f"error: {error}")
        return 1

    print(format_plan(plan))
    if not plan.acceptable:
        print(f"error: {args.session_id}: batch refused")
        return 1
    if not args.confirm or args.dry_run:
        print(f"{args.session_id}: dry run; nothing written")
        return 0
    try:
        for line in execute(plan, dry_run=False, labels_path=args.labels_path):
            print(line)
    except (OSError, ValueError, dataio.DataIOError) as error:
        print(f"error: {error}")
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: parse arguments and dispatch."""
    return run(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
