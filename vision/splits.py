"""Which states belong to which evaluation split.

Splits are written out instead of derived from id arithmetic. An id range
silently absorbs a state added later, and ``notes`` is free text. A split may
name ids that have no label row yet; those are planned, and the report lists
them as missing rather than failing.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final, Mapping, Sequence

from cube_solver import config, dataio

TUNING: Final[tuple[str, ...]] = tuple(f"s{index:03d}" for index in range(1, 21))
HOLDOUT: Final[tuple[str, ...]] = tuple(f"s{index:03d}" for index in range(21, 51))

SPLITS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {"tuning": TUNING, "holdout": HOLDOUT}
)
SPLIT_ORDER: Final[tuple[str, ...]] = ("tuning", "holdout")

#: Statuses that can be scored. Every other status may sit outside all splits,
#: so discarding a state never blocks an evaluation.
SCOREABLE_STATUSES: Final[frozenset[str]] = frozenset(
    {config.Status.INGESTED.value, config.Status.VERIFIED.value}
)

#: Registered but no photos yet. A split may list these; they count as planned
#: so a shooting session never blocks the harness.
PENDING_STATUS: Final[str] = config.Status.PENDING_PHOTOS.value


def split_of(state_id: str) -> str | None:
    """Name of the split that lists *state_id*, or None."""
    for name, members in SPLITS.items():
        if state_id in members:
            return name
    return None


def collected(
    state_ids: Sequence[str],
    rows: Mapping[str, Mapping[str, str]],
) -> list[str]:
    """Ids from *state_ids* that can be scored, in the order the split lists them.

    A registered state with no photos yet is not collected, so a shooting
    session in progress does not break the run.
    """
    return [
        state_id
        for state_id in state_ids
        if state_id in rows and rows[state_id]["status"] in SCOREABLE_STATUSES
    ]


def missing(
    state_ids: Sequence[str],
    rows: Mapping[str, Mapping[str, str]],
) -> list[str]:
    """Ids from *state_ids* that cannot be scored yet, including unshot states."""
    return [
        state_id
        for state_id in state_ids
        if state_id not in rows or rows[state_id]["status"] not in SCOREABLE_STATUSES
    ]


def validate(rows: Sequence[Mapping[str, str]]) -> list[str]:
    """Structural problems that would make a split evaluation meaningless.

    Rejects duplicate ids, an id listed in two splits, a scoreable row that
    belongs to no split, and a split id whose status cannot be scored.
    """
    problems: list[str] = []

    owner: dict[str, str] = {}
    for name, members in SPLITS.items():
        for state_id in members:
            if state_id in owner:
                problems.append(
                    f"{state_id} is listed in both {owner[state_id]} and {name}"
                )
            else:
                owner[state_id] = name

    seen: set[str] = set()
    for row in rows:
        state_id = row["state_id"]
        if state_id in seen:
            problems.append(f"{state_id} appears more than once in the label file")
            continue
        seen.add(state_id)

        status = row["status"]
        split = owner.get(state_id)
        if status in SCOREABLE_STATUSES:
            if split is None:
                problems.append(f"{state_id} is {status} but no split lists it")
        elif status == PENDING_STATUS:
            continue
        elif split is not None:
            problems.append(
                f"{state_id} is listed in {split} but its status is {status}"
            )

    return problems


def validate_provenance(rows: Sequence[Mapping[str, str]]) -> list[str]:
    """Scoreable rows whose stored ``photo_sha`` no longer matches ``data/raw``."""
    problems: list[str] = []
    for row in rows:
        if row["status"] not in SCOREABLE_STATUSES:
            continue
        state_id = row["state_id"]
        try:
            actual = dataio.sha256_of_files(config.photo_paths(state_id))
        except OSError:
            problems.append(f"{state_id} has no photos in data/raw")
            continue
        if actual != row["photo_sha"]:
            problems.append(f"{state_id} photo_sha does not match data/raw")
    return problems
