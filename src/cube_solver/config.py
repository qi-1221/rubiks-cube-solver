"""Shared configuration: filesystem layout, CSV schemas and the colour scheme.

Every dataset script reads its paths, column order and enumerations from this
module, so each schema lives in one place. This module performs no I/O and has
no import side effects.

Convention for every module in this package: module scope may import only the
standard library and ``cube_solver``. The function that reads EXIF timestamps
imports Pillow inside its body.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Final, Mapping

from .cube import FACES

# ---------------------------------------------------------------------------
# Filesystem layout
# ---------------------------------------------------------------------------

ROOT: Final = Path(__file__).resolve().parents[2]
DATA_DIR: Final = ROOT / "data"
LABELS_CSV: Final = DATA_DIR / "labels.csv"
INBOX_DIR: Final = DATA_DIR / "inbox"
RAW_DIR: Final = DATA_DIR / "raw"

STATE_TXT_FILENAME: Final = "state.txt"

#: Files expected in ``data/raw/<state_id>/``, in capture order (URFDLB).
PHOTO_FILENAMES: Final[tuple[str, ...]] = tuple(
    f"{position}_{face}.jpg" for position, face in enumerate(FACES, start=1)
)
PHOTOS_PER_STATE: Final = len(PHOTO_FILENAMES)

# ---------------------------------------------------------------------------
# Cube colour scheme
# ---------------------------------------------------------------------------

#: Face letter -> colour name. Verify once against the physical cube. Change this
#: mapping if the cube does not use the standard white-U / green-F arrangement.
#: Some cubes use the Japanese scheme, where white is opposite blue.
COLOUR_NAME: Final[Mapping[str, str]] = MappingProxyType(
    {"U": "white", "R": "red", "F": "green", "D": "yellow", "L": "orange", "B": "blue"}
)

# ---------------------------------------------------------------------------
# Enumerations (values are what appear in the CSV, verbatim)
# ---------------------------------------------------------------------------


class Lighting(StrEnum):
    """Lighting condition recorded with a state."""

    DAYLIGHT_WINDOW = "daylight_window"
    WARM_LAMP = "warm_lamp"
    COOL_OVERHEAD = "cool_overhead"
    DIM_SHADOW = "dim_shadow"
    STRESS_GLARE = "stress_glare"


class Status(StrEnum):
    """Lifecycle of a state row in ``labels.csv``."""

    PENDING_PHOTOS = "pending_photos"
    INGESTED = "ingested"
    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    DISCARDED = "discarded"


class CheckResult(StrEnum):
    """Outcome of a physical check. Shared by ``undo_check`` and ``solveback``."""

    OK = "ok"
    FAILED = "failed"
    SKIPPED = "skipped"


class ScrambleSource(StrEnum):
    """Where the scramble string came from. The state always comes from cube.py."""

    CSTIMER = "cstimer"
    MANUAL = "manual"
    GENERATED = "generated"


STATE_ID_PREFIX: Final = "s"
STATE_ID_WIDTH: Final = 3
STATE_ID_EXAMPLE: Final = "s001"

# ---------------------------------------------------------------------------
# CSV schemas
# ---------------------------------------------------------------------------

#: Append/update record, one row per state. All 54 sticker labels are derived
#: from ``facelet_string``; nothing here is ever read off a photo.
LABEL_COLUMNS: Final[tuple[str, ...]] = (
    "state_id",
    "facelet_string",
    "scramble",
    "scramble_source",
    "cube_id",
    "lighting",
    "session_id",
    "captured_at",
    "n_photos",
    "photo_sha",
    "camera",
    "background",
    "undo_check",
    "solveback",
    "rotation_ok",
    "status",
    "notes",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def format_state_id(number: int) -> str:
    """Format a 1-based row number as a state id: ``1 -> "s001"``."""
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ValueError(f"Row number must be a positive integer (>= 1), got {number!r}")
    return f"{STATE_ID_PREFIX}{number:0{STATE_ID_WIDTH}d}"


def parse_state_id(state_id: str) -> int:
    """Inverse of :func:`format_state_id`. Raise ``ValueError`` if malformed."""
    if not is_state_id(state_id):
        raise ValueError(f"Malformed state id: {state_id!r}")
    return int(state_id[1:])


def is_state_id(value: str) -> bool:
    """True if *value* has the ``s001`` shape."""
    if not isinstance(value, str) or len(value) != 1 + STATE_ID_WIDTH:
        return False
    digits = value[1:]
    return (
        value.startswith(STATE_ID_PREFIX)
        and digits.isascii()
        and digits.isdigit()
        and int(digits) >= 1
    )


def raw_dir(state_id: str) -> Path:
    """``data/raw/<state_id>/``: the six canonical photos for one state."""
    return DATA_DIR / "raw" / state_id


def inbox_dir(state_id: str) -> Path:
    """``data/inbox/<state_id>/``: where one state's photos are dropped."""
    return DATA_DIR / "inbox" / state_id


def inbox_session_dir(session_id: str) -> Path:
    """``data/inbox/<session_id>/``: a bulk dump, grouped by capture time."""
    return DATA_DIR / "inbox" / session_id


def photo_paths(state_id: str) -> tuple[Path, ...]:
    """The six photo paths in ``URFDLB`` order, whether or not they exist."""
    return tuple(raw_dir(state_id) / filename for filename in PHOTO_FILENAMES)


__all__ = [
    "COLOUR_NAME",
    "CheckResult",
    "DATA_DIR",
    "INBOX_DIR",
    "LABELS_CSV",
    "Lighting",
    "PHOTOS_PER_STATE",
    "PHOTO_FILENAMES",
    "RAW_DIR",
    "ROOT",
    "ScrambleSource",
    "STATE_ID_EXAMPLE",
    "STATE_TXT_FILENAME",
    "Status",
    "format_state_id",
    "inbox_dir",
    "inbox_session_dir",
    "is_state_id",
    "parse_state_id",
    "photo_paths",
    "raw_dir",
]
