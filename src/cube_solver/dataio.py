"""CSV and photo-file IO for the dataset.

This module owns disk access, so dataset scripts handle decisions instead of
``csv`` and ``os.replace``.

Two rules for the rest of the pipeline:

* **Writes are atomic.** Write rows to a temporary file in the same directory
  and move it into place with ``os.replace``. An interrupted run leaves the old
  file or the new file.
* **Reads validate.** Check every row against the declared column tuple before
  returning it. A schema drift raises a named error at the boundary.

Import Pillow inside the function that needs it.
"""

from __future__ import annotations

import csv
import hashlib
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Final, Iterable, Mapping, Sequence

#: EXIF tags read by :func:`photo_capture_time`.
EXIF_DATETIME_ORIGINAL: Final = 36867
EXIF_SUBSEC_TIME_ORIGINAL: Final = 37521

#: Pointer to the Exif sub-IFD, where spec-compliant cameras put both tags.
EXIF_IFD_POINTER: Final = 0x8769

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
    expected = tuple(columns)
    with path.open("r", encoding=CSV_ENCODING, newline="") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            raise DataIOError(f"{path}: empty file, expected header {list(expected)}") from None
        if tuple(header) != expected:
            raise DataIOError(f"{path}: header {header} does not match {list(expected)}")
        rows: list[dict[str, str]] = []
        for line_number, values in enumerate(reader, start=2):
            if len(values) != len(expected):
                raise DataIOError(
                    f"{path}: line {line_number} has {len(values)} fields, expected {len(expected)}"
                )
            rows.append(dict(zip(expected, values)))
    return rows


def write_rows_atomic(path: Path, columns: Sequence[str], rows: Iterable[Mapping[str, str]]) -> None:
    """Replace *path* with *rows*, atomically, writing *columns* as the header.

    The temporary file is created in ``path.parent`` so that ``os.replace``
    stays on one filesystem. Line endings are ``"\\n"`` and the encoding is
    UTF-8 without a BOM, so the file diffs cleanly in git.

    Raises ``DataIOError`` if a row's keys are not exactly *columns*.
    """
    expected = tuple(columns)
    materialized = [dict(row) for row in rows]
    problems = [
        f"row {index}: {problem}"
        for index, candidate in enumerate(materialized, start=1)
        for problem in validate_row(candidate, expected)
    ]
    if problems:
        raise DataIOError(f"{path}: " + "; ".join(problems))

    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding=CSV_ENCODING, newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(expected), lineterminator="\n")
            writer.writeheader()
            writer.writerows(materialized)
        os.replace(temporary_name, path)
    except BaseException:
        Path(temporary_name).unlink(missing_ok=True)
        raise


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
    expected = tuple(columns)
    if key_column not in expected:
        raise DataIOError(f"key column {key_column!r} is not in {list(expected)}")
    problems = validate_row(row, expected)
    if problems:
        raise DataIOError(f"{path}: " + "; ".join(problems))
    if row[key_column] != key:
        raise DataIOError(
            f"row has {key_column}={row[key_column]!r}, expected {key!r}"
        )

    rows = read_rows(path, expected) if path.exists() else []
    for index, existing in enumerate(rows):
        if existing[key_column] == key:
            rows[index] = dict(row)
            write_rows_atomic(path, expected, rows)
            return "updated"
    rows.append(dict(row))
    write_rows_atomic(path, expected, rows)
    return "inserted"


def validate_row(row: Mapping[str, str], columns: Sequence[str]) -> list[str]:
    """Return human-readable problems with *row*, or ``[]`` if it is valid.

    Checks the key set, that every value is a ``str``, and that no value
    contains a newline (which would corrupt the file on the next read).
    Callers handle semantic checks such as enum membership and state legality.
    They know what the columns mean.
    """
    expected = tuple(columns)
    problems: list[str] = []
    for column in expected:
        if column not in row:
            problems.append(f"missing column {column!r}")
    for column in row:
        if column not in expected:
            problems.append(f"unexpected column {column!r}")
    for column in expected:
        if column not in row:
            continue
        value = row[column]
        if not isinstance(value, str):
            problems.append(
                f"column {column!r} must be a string, got {type(value).__name__}"
            )
        elif "\n" in value or "\r" in value:
            problems.append(f"column {column!r} contains a newline")
    return problems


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
    from PIL import Image

    try:
        with Image.open(path) as image:
            exif = image.getexif()
    except (OSError, ValueError):
        return None

    try:
        exif_ifd = exif.get_ifd(EXIF_IFD_POINTER)
    except (AttributeError, KeyError, OSError, ValueError):
        exif_ifd = {}

    raw_datetime = exif_ifd.get(EXIF_DATETIME_ORIGINAL) or exif.get(EXIF_DATETIME_ORIGINAL)
    if raw_datetime is None:
        return None
    raw_subsec = exif_ifd.get(EXIF_SUBSEC_TIME_ORIGINAL) or exif.get(EXIF_SUBSEC_TIME_ORIGINAL)

    text = _exif_text(raw_datetime)
    try:
        moment = datetime.strptime(text, "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None

    if raw_subsec is not None:
        digits = _exif_text(raw_subsec)
        if digits.isascii() and digits.isdigit():
            moment = moment.replace(microsecond=int(digits.ljust(6, "0")[:6]))
    return moment.replace(tzinfo=timezone.utc)


def _exif_text(value: object) -> str:
    """Decode an EXIF value into text, dropping the NUL some cameras append."""
    if isinstance(value, bytes):
        return value.decode("ascii", "ignore").strip(" \x00")
    return str(value).strip(" \x00")


def file_mtime(path: Path) -> datetime:
    """Filesystem modification time of *path* as an aware UTC datetime."""
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)


def photo_capture_time(path: Path) -> datetime | None:
    """Best available capture time: EXIF first, filesystem mtime as fallback.

    Use :func:`capture_time_source` to report which one was used, so a session
    ordered by mtime is visible in the logs rather than silent.
    """
    moment = exif_datetime(path)
    if moment is not None:
        return moment
    try:
        return file_mtime(path)
    except FileNotFoundError:
        return None


def capture_time_source(path: Path) -> str:
    """``"exif"``, ``"mtime"`` or ``"missing"``: which clock :func:`photo_capture_time` used."""
    if exif_datetime(path) is not None:
        return "exif"
    return "mtime" if path.exists() else "missing"


def sort_photos(paths: Sequence[Path]) -> list[Path]:
    """Sort *paths* by capture time, breaking ties with the file name.

    A file with no readable timestamp sorts last; callers should warn.
    """

    def sort_key(path: Path) -> tuple[bool, datetime, str, str]:
        moment = photo_capture_time(path)
        epoch = datetime.min.replace(tzinfo=timezone.utc)
        return (moment is None, moment or epoch, path.name, str(path))

    return sorted(paths, key=sort_key)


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
    groups: list[list[Path]] = []
    current: list[Path] = []
    previous: datetime | None = None
    for path in sort_photos(paths):
        moment = photo_capture_time(path)
        gap_too_large = (
            previous is None
            or moment is None
            or (moment - previous).total_seconds() > max_gap_s
        )
        if current and gap_too_large:
            groups.append(current)
            current = []
        current.append(path)
        previous = moment
    if current:
        groups.append(current)
    return groups


# ---------------------------------------------------------------------------
# Integrity
# ---------------------------------------------------------------------------


def sha256_of_file(path: Path) -> str:
    """Hex SHA-256 of one file's bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_of_files(paths: Sequence[Path]) -> str:
    """Hex SHA-256 over the ordered files, as one digest.

    Each file contributes its name and its own digest, so the result changes if
    either the order or the content changes.
    """
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode(CSV_ENCODING))
        digest.update(b"\0")
        digest.update(sha256_of_file(path).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def copy_photo(source: Path, destination: Path) -> None:
    """Copy one photo, preserving timestamps, creating ``destination.parent``.

    Refuses to overwrite an existing file: replacing a photo silently would
    invalidate the recorded ``photo_sha``.
    """
    if destination.exists():
        raise DataIOError(f"refusing to overwrite {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with source.open("rb") as reader, destination.open("xb") as writer:
            shutil.copyfileobj(reader, writer)
        shutil.copystat(source, destination)
    except FileExistsError as error:
        raise DataIOError(f"refusing to overwrite {destination}") from error
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def replace_photo(source: Path, destination: Path) -> None:
    """Copy one photo over *destination*, preserving timestamps.

    Writes to a temporary file in the destination directory and moves it into
    place with ``os.replace``. Use this when intentionally updating an existing
    photo and recording the new ``photo_sha``.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "wb") as writer, source.open("rb") as reader:
            shutil.copyfileobj(reader, writer)
        shutil.copystat(source, temporary_name)
        os.replace(temporary_name, destination)
    except BaseException:
        Path(temporary_name).unlink(missing_ok=True)
        raise


__all__ = [
    "CSV_ENCODING",
    "DataIOError",
    "EXIF_DATETIME_ORIGINAL",
    "EXIF_IFD_POINTER",
    "EXIF_SUBSEC_TIME_ORIGINAL",
    "INTRA_STATE_MAX_GAP_S",
    "capture_time_source",
    "copy_photo",
    "exif_datetime",
    "file_mtime",
    "group_photos",
    "photo_capture_time",
    "read_rows",
    "replace_photo",
    "sha256_of_file",
    "sha256_of_files",
    "sort_photos",
    "upsert_row",
    "validate_row",
    "write_rows_atomic",
]
