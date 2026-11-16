"""CSV and photo-file IO for the dataset.

Everything that touches a file on disk lives here, so the scripts above stay
about decisions rather than about ``csv`` and ``os.replace``.

Two rules that the rest of the pipeline relies on:

* **Writes are atomic.** A row is written to a temporary file in the same
  directory and moved into place with ``os.replace``, so an interrupted run
  leaves either the old file or the new one, never half of each.
* **Reads validate.** Every row is checked against the declared column tuple
  before it is returned; a schema drift surfaces as a named error at the
  boundary rather than as a ``KeyError`` three modules later.

Third-party imports (Pillow) are made inside the function that needs them.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Final, Iterable, Mapping, Sequence

#: EXIF tags read by :func:`photo_capture_time`.
EXIF_DATETIME_ORIGINAL: Final = 36867
EXIF_SUBSEC_TIME_ORIGINAL: Final = 37521

#: Photos of one state are taken within seconds of each other; a gap larger
#: than this means something else was photographed in between.
INTRA_STATE_MAX_GAP_S: Final = 120.0

CSV_ENCODING: Final = "utf-8"


class DataIOError(Exception):
    """Raised when a file on disk is missing, malformed or out of schema."""


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------


def read_rows(path: Path, columns: Sequence[str]) -> list[dict[str, str]]:
    """Read *path* into rows keyed by *columns*.

    * ``FileNotFoundError`` if *path* does not exist; callers that allow a
      missing file check first.
    * ``DataIOError`` if the header does not equal *columns* exactly (order
      included), or if any row has a different field count.

    Returns an empty list for a header-only file.
    """
    raise NotImplementedError


def write_rows_atomic(path: Path, columns: Sequence[str], rows: Iterable[Mapping[str, str]]) -> None:
    """Replace *path* with *rows*, atomically, writing *columns* as the header.

    The temporary file is created in ``path.parent`` so that ``os.replace``
    stays on one filesystem. Line endings are ``"\\n"`` and the encoding is
    UTF-8 without a BOM, so the file diffs cleanly in git.

    Raises ``DataIOError`` if a row's keys are not exactly *columns*.
    """
    raise NotImplementedError


def upsert_row(
    path: Path,
    columns: Sequence[str],
    key: str,
    row: Mapping[str, str],
    key_column: str = "state_id",
) -> str:
    """Insert or replace the row whose ``key_column`` equals *key*.

    Returns ``"inserted"`` or ``"updated"``. The file is created with a header
    if it does not exist yet. Read-modify-write is not concurrency safe: one
    process at a time, by convention.
    """
    raise NotImplementedError


def validate_row(row: Mapping[str, str], columns: Sequence[str]) -> list[str]:
    """Return human-readable problems with *row*, or ``[]`` if it is valid.

    Checks the key set, that every value is a ``str``, and that no value
    contains a newline (which would corrupt the file on the next read).
    Semantic checks — enum membership, state legality — belong to the callers,
    which know what the columns mean.
    """
    raise NotImplementedError


# ---------------------------------------------------------------------------
# Photo timestamps
# ---------------------------------------------------------------------------


def exif_datetime(path: Path) -> datetime | None:
    """``EXIF DateTimeOriginal`` of *path* as an aware UTC datetime.

    Combines ``DateTimeOriginal`` with ``SubSecTimeOriginal`` when present,
    because EXIF resolves only to one second and six photos of one state can
    fall inside the same second. Returns ``None`` when the tag is absent, which
    is what a messaging-app re-encode does.
    """
    raise NotImplementedError


def file_mtime(path: Path) -> datetime:
    """Filesystem modification time of *path* as an aware UTC datetime."""
    raise NotImplementedError


def photo_capture_time(path: Path) -> datetime | None:
    """Best available capture time: EXIF first, filesystem mtime as fallback.

    Use :func:`capture_time_source` to report which one was used, so a session
    ordered by mtime is visible in the logs rather than silent.
    """
    raise NotImplementedError


def capture_time_source(path: Path) -> str:
    """``"exif"``, ``"mtime"`` or ``"missing"`` — which clock :func:`photo_capture_time` used."""
    raise NotImplementedError


def sort_photos(paths: Sequence[Path]) -> list[Path]:
    """Sort *paths* by capture time, breaking ties with the file name.

    A file with no readable timestamp sorts last; callers should warn.
    """
    raise NotImplementedError


def group_photos(
    paths: Sequence[Path],
    max_gap_s: float = INTRA_STATE_MAX_GAP_S,
) -> list[list[Path]]:
    """Chunk time-sorted *paths* into runs whose consecutive gaps are small.

    Returns groups in capture order. A group of any size other than
    ``PHOTOS_PER_STATE`` is a caller problem, not a grouping problem: this
    function never splits or pads to make the count work, because doing so is
    exactly how a shifted batch stays silent.
    """
    raise NotImplementedError


# ---------------------------------------------------------------------------
# Integrity
# ---------------------------------------------------------------------------


def sha256_of_file(path: Path) -> str:
    """Hex SHA-256 of one file's bytes."""
    raise NotImplementedError


def sha256_of_files(paths: Sequence[Path]) -> str:
    """Hex SHA-256 over the ordered files, as one digest.

    Each file contributes its name and its own digest, so the result changes if
    either the order or the content changes.
    """
    raise NotImplementedError


def copy_photo(source: Path, destination: Path) -> None:
    """Copy one photo, preserving timestamps, creating ``destination.parent``.

    Refuses to overwrite an existing file: replacing a photo silently would
    invalidate the recorded ``photo_sha``.
    """
    raise NotImplementedError


__all__ = [
    "CSV_ENCODING",
    "DataIOError",
    "EXIF_DATETIME_ORIGINAL",
    "EXIF_SUBSEC_TIME_ORIGINAL",
    "INTRA_STATE_MAX_GAP_S",
    "capture_time_source",
    "copy_photo",
    "exif_datetime",
    "file_mtime",
    "group_photos",
    "photo_capture_time",
    "read_rows",
    "sha256_of_file",
    "sha256_of_files",
    "sort_photos",
    "upsert_row",
    "validate_row",
    "write_rows_atomic",
]
