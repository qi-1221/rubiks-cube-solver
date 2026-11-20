"""Shared configuration: filesystem layout, CSV schemas and the colour scheme.

Every dataset script reads its paths, column order, plan size and enumerations
from this module, so each schema is declared exactly once. Nothing here
performs I/O and importing it has no side effects.

Convention for every module in this package: module scope may import only the
standard library and ``cube_solver``. Third-party imports (Pillow, OpenCV,
NumPy) belong inside function bodies so that ``uv run pytest`` works on a
plain ``uv sync`` with no optional extras installed.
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
PLAN_CSV: Final = DATA_DIR / "plan.csv"
LABELS_CSV: Final = DATA_DIR / "labels.csv"
PATCHES_CSV: Final = DATA_DIR / "patches.csv"
INBOX_DIR: Final = DATA_DIR / "inbox"
RAW_DIR: Final = DATA_DIR / "raw"
QA_DIR: Final = DATA_DIR / "qa"

NET_FILENAME: Final = "net.png"
STATE_TXT_FILENAME: Final = "state.txt"

#: Files expected in ``data/raw/<state_id>/``, in capture order (URFDLB).
PHOTO_FILENAMES: Final[tuple[str, ...]] = tuple(
    f"{position}_{face}.jpg" for position, face in enumerate(FACES, start=1)
)
PHOTOS_PER_STATE: Final = len(PHOTO_FILENAMES)

# ---------------------------------------------------------------------------
# Cube colour scheme
# ---------------------------------------------------------------------------

#: Face letter -> colour name. Verify once against the physical cube and change
#: here if it is not the standard white-U / green-F arrangement (some cubes use
#: the Japanese scheme, where white is opposite blue).
COLOUR_NAME: Final[Mapping[str, str]] = MappingProxyType(
    {"U": "white", "R": "red", "F": "green", "D": "yellow", "L": "orange", "B": "blue"}
)

#: Display colours only, used by the net renderers. The classifier calibrates
#: from the six centre stickers in the image, so these values never become a
#: classification threshold.
COLOUR_RGB: Final[Mapping[str, tuple[int, int, int]]] = MappingProxyType(
    {
        "white": (245, 245, 245),
        "red": (200, 30, 40),
        "green": (0, 150, 70),
        "yellow": (245, 215, 0),
        "orange": (240, 130, 20),
        "blue": (20, 60, 190),
    }
)

# ---------------------------------------------------------------------------
# Enumerations (values are what appear in the CSV, verbatim)
# ---------------------------------------------------------------------------


class Split(StrEnum):
    """Evaluation bucket a state belongs to, assigned in the frozen plan."""

    TRAIN = "train"
    TEST = "test"
    STRESS = "stress"
    SPARE = "spare"


class Lighting(StrEnum):
    """Lighting condition. ``STRESS_GLARE`` is held out from training entirely."""

    DAYLIGHT_WINDOW = "daylight_window"
    WARM_LAMP = "warm_lamp"
    COOL_OVERHEAD = "cool_overhead"
    DIM_SHADOW = "dim_shadow"
    STRESS_GLARE = "stress_glare"


#: The four conditions the training and test splits are stratified over.
STANDARD_LIGHTINGS: Final[tuple[Lighting, ...]] = (
    Lighting.DAYLIGHT_WINDOW,
    Lighting.WARM_LAMP,
    Lighting.COOL_OVERHEAD,
    Lighting.DIM_SHADOW,
)

ALL_LIGHTINGS: Final[tuple[Lighting, ...]] = STANDARD_LIGHTINGS + (Lighting.STRESS_GLARE,)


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


# ---------------------------------------------------------------------------
# Plan size
#
# 4 standard lightings x 12 states = 48, split 9 train / 3 test per lighting,
# giving 36 train and 12 test. Plus 6 stress (glare) states = 54 usable, plus
# 6 spare rows so a ruined state can be replaced without unfreezing the plan.
# ---------------------------------------------------------------------------

STATES_PER_LIGHTING: Final = 12
TRAIN_PER_LIGHTING: Final = 9
TEST_PER_LIGHTING: Final = 3
STRESS_STATES: Final = 6
SPARE_STATES: Final = 6

ACTIVE_STATES: Final = STATES_PER_LIGHTING * len(STANDARD_LIGHTINGS) + STRESS_STATES
PLAN_SIZE: Final = ACTIVE_STATES + SPARE_STATES

#: Training sizes used for the learning curve, in states.
LEARNING_CURVE_SIZES: Final[tuple[int, ...]] = (12, 24, 36)

STATE_ID_PREFIX: Final = "s"
STATE_ID_WIDTH: Final = 3
STATE_ID_EXAMPLE: Final = "s001"

# ---------------------------------------------------------------------------
# CSV schemas
# ---------------------------------------------------------------------------

#: Frozen schedule, written once by plan_dataset.py. Scrambles are NOT here:
#: they are generated at entry time from csTimer and recorded in labels.csv.
PLAN_COLUMNS: Final[tuple[str, ...]] = (
    "state_id",
    "lighting",
    "split",
    "shoot_order",
    "notes",
)

#: Append/update record, one row per state. All 54 sticker labels are derived
#: from ``facelet_string``; nothing here is ever read off a photo.
LABEL_COLUMNS: Final[tuple[str, ...]] = (
    "state_id",
    "facelet_string",
    "scramble",
    "scramble_source",
    "cube_id",
    "lighting",
    "split",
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

#: One row per sticker patch, built by extract_patches.py. ``expected_colour``
#: is ground truth: never use it, or anything derived from it, as a feature.
PATCH_COLUMNS: Final[tuple[str, ...]] = (
    "state_id",
    "face",
    "row",
    "col",
    "facelet_index",
    "expected_colour",
    "r",
    "g",
    "b",
    "lab_l",
    "lab_a",
    "lab_b",
    "rel_l",
    "rel_a",
    "rel_b",
    "glare",
    "image_path",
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
    """True if *value* has the ``s001`` shape (does not check the plan)."""
    if not isinstance(value, str) or len(value) != 1 + STATE_ID_WIDTH:
        return False
    digits = value[1:]
    return (
        value.startswith(STATE_ID_PREFIX)
        and digits.isascii()
        and digits.isdigit()
        and int(digits) >= 1
    )


def rgb_for_face(face: str) -> tuple[int, int, int]:
    """Display RGB for a face letter (``"U"`` -> white). Raise ``KeyError`` otherwise."""
    return COLOUR_RGB[COLOUR_NAME[face]]


def raw_dir(state_id: str) -> Path:
    """``data/raw/<state_id>/`` — the six canonical photos and ``net.png``."""
    return DATA_DIR / "raw" / state_id


def inbox_dir(state_id: str) -> Path:
    """``data/inbox/<state_id>/`` — where one state's photos are dropped."""
    return DATA_DIR / "inbox" / state_id


def inbox_session_dir(session_id: str) -> Path:
    """``data/inbox/<session_id>/`` — a bulk dump, grouped by capture time."""
    return DATA_DIR / "inbox" / session_id


def qa_dir(state_id: str) -> Path:
    """``data/qa/<state_id>/`` — contact sheets and per-state QA output."""
    return DATA_DIR / "qa" / state_id


def photo_paths(state_id: str) -> tuple[Path, ...]:
    """The six photo paths in ``URFDLB`` order, whether or not they exist."""
    return tuple(raw_dir(state_id) / filename for filename in PHOTO_FILENAMES)


def net_path(state_id: str) -> Path:
    """``data/raw/<state_id>/net.png``."""
    return raw_dir(state_id) / NET_FILENAME


__all__ = [
    "ACTIVE_STATES",
    "ALL_LIGHTINGS",
    "COLOUR_NAME",
    "COLOUR_RGB",
    "CheckResult",
    "DATA_DIR",
    "INBOX_DIR",
    "LABELS_CSV",
    "LEARNING_CURVE_SIZES",
    "Lighting",
    "NET_FILENAME",
    "PATCHES_CSV",
    "PATCH_COLUMNS",
    "PHOTOS_PER_STATE",
    "PHOTO_FILENAMES",
    "PLAN_COLUMNS",
    "PLAN_CSV",
    "PLAN_SIZE",
    "QA_DIR",
    "RAW_DIR",
    "ROOT",
    "ScrambleSource",
    "Split",
    "STANDARD_LIGHTINGS",
    "STATE_ID_EXAMPLE",
    "STATE_TXT_FILENAME",
    "STATES_PER_LIGHTING",
    "Status",
    "TEST_PER_LIGHTING",
    "TRAIN_PER_LIGHTING",
    "format_state_id",
    "inbox_dir",
    "inbox_session_dir",
    "is_state_id",
    "net_path",
    "parse_state_id",
    "photo_paths",
    "qa_dir",
    "raw_dir",
    "rgb_for_face",
]
