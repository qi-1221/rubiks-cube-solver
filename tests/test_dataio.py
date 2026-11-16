"""Acceptance criteria for ``cube_solver.dataio``.

Every test here is skipped until the module is implemented. Work top to bottom:
the CSV tests are needed by every script, the photo-timestamp tests are what
make a bulk inbox batch safe, and the hash tests are what make a swapped photo
detectable.

Run just this file while you work::

    uv run pytest -q tests/test_dataio.py
"""

import pytest

pytestmark = pytest.mark.skip(reason="dataio not implemented yet")


# ---------------------------------------------------------------------------
# CSV round trip
# ---------------------------------------------------------------------------


def test_read_rows_returns_an_empty_list_for_a_header_only_file():
    """A file with just the header is not an error."""


def test_read_rows_rejects_a_mismatched_header():
    """A reordered or renamed column must raise DataIOError, not silently map
    values onto the wrong fields."""


def test_write_then_read_round_trips():
    """Every value survives exactly, including non-ASCII and commas."""


def test_written_file_uses_lf_and_no_bom():
    """The file diffs cleanly in git: bytes contain b"\\n" and no b"\\xef\\xbb\\xbf"."""


def test_upsert_inserts_a_missing_key():
    """Returns "inserted" and the row appears once."""


def test_upsert_updates_in_place_and_keeps_order():
    """Returns "updated", the row count is unchanged, and the row keeps its
    position so the file does not churn on every edit."""


def test_upsert_on_a_missing_file_creates_the_header():
    """"inserted" and the header is written before the row."""


def test_interrupted_write_leaves_the_old_file_intact():
    """Monkeypatch os.replace to raise: the original bytes must be unchanged
    and no temporary file may be left behind."""


def test_validate_row_reports_a_missing_column():
    """The message names the column."""


def test_validate_row_reports_a_newline_in_a_value():
    """A newline in a value would corrupt the next read, so it is rejected."""


def test_validate_row_accepts_a_complete_row():
    """Returns an empty list."""


# ---------------------------------------------------------------------------
# Photo timestamps
# ---------------------------------------------------------------------------


def test_photo_capture_time_prefers_exif_over_mtime():
    """A file whose EXIF says 14:02 and whose mtime is today must report 14:02."""


def test_photo_capture_time_falls_back_to_mtime():
    """A JPEG with no EXIF reports the filesystem time, and
    capture_time_source says "mtime" rather than hiding the fallback."""


def test_photo_capture_time_returns_none_when_the_file_is_missing():
    """No timestamp rather than an exception; the caller warns."""


def test_sort_photos_breaks_ties_by_name():
    """Six photos inside the same EXIF second must still sort deterministically."""


def test_group_photos_splits_on_a_gap_larger_than_the_threshold():
    """Twelve photos at 5 s intervals with a 5 min gap in the middle become two
    groups of six."""


def test_group_photos_does_not_pad_a_short_group():
    """A run of five stays a group of five. Padding it is exactly how a shifted
    batch stays silent, so the grouping function is not allowed to do it."""


def test_group_photos_keeps_capture_order():
    """Groups come back in time order, each internally sorted."""


# ---------------------------------------------------------------------------
# Integrity
# ---------------------------------------------------------------------------


def test_sha256_of_files_is_stable():
    """Two calls on the same files agree, and the digest is 64 hex characters."""


def test_sha256_of_files_changes_when_content_changes():
    """Appending one byte to one file changes the digest."""


def test_sha256_of_files_changes_when_order_changes():
    """The digest covers order, so a renamed pair is detected."""


def test_copy_photo_preserves_the_timestamp():
    """The copy's capture time equals the original's, which keeps EXIF ordering
    valid after ingest."""


def test_copy_photo_refuses_to_overwrite():
    """Raises instead of replacing a file whose hash is already recorded."""
