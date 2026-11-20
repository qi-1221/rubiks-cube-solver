"""Acceptance criteria for ``cube_solver.dataio``.

Work top to bottom: the CSV tests are needed by every script, the
photo-timestamp tests are what make a bulk inbox batch safe, and the hash tests
are what make a swapped photo detectable.

Run just this file while you work::

    uv run pytest -q tests/test_dataio.py
"""

import os
from datetime import datetime, timezone
from pathlib import Path

import pytest
from PIL import Image

from cube_solver import dataio

COLUMNS = ("state_id", "note")


def row(state_id: str, note: str = "x") -> dict[str, str]:
    return {"state_id": state_id, "note": note}


def write_jpeg(
    path: Path,
    *,
    capture: str | None = None,
    subsec: str | None = None,
) -> Path:
    """Write a tiny JPEG, optionally carrying EXIF capture tags."""
    image = Image.new("RGB", (8, 8), (200, 30, 40))
    if capture is None:
        image.save(path, format="JPEG")
    else:
        exif = Image.Exif()
        exif[dataio.EXIF_DATETIME_ORIGINAL] = capture
        if subsec is not None:
            exif[dataio.EXIF_SUBSEC_TIME_ORIGINAL] = subsec
        image.save(path, format="JPEG", exif=exif)
    return path


def exif_stamp(offset_s: int) -> str:
    """An EXIF timestamp *offset_s* seconds after 2026-11-16 12:00:00."""
    minutes, seconds = divmod(offset_s, 60)
    return f"2026:11:16 12:{minutes:02d}:{seconds:02d}"


def jpeg_series(root: Path, offsets_s: list[int]) -> list[Path]:
    return [
        write_jpeg(root / f"p{index:02d}.jpg", capture=exif_stamp(offset))
        for index, offset in enumerate(offsets_s)
    ]


# ---------------------------------------------------------------------------
# CSV round trip
# ---------------------------------------------------------------------------


def test_read_rows_returns_an_empty_list_for_a_header_only_file(tmp_path):
    """A file with just the header is not an error."""
    path = tmp_path / "labels.csv"
    dataio.write_rows_atomic(path, COLUMNS, [])
    assert dataio.read_rows(path, COLUMNS) == []


def test_read_rows_rejects_a_mismatched_header(tmp_path):
    """A reordered or renamed column must raise DataIOError, not silently map
    values onto the wrong fields."""
    path = tmp_path / "labels.csv"
    path.write_text("state_id,other\ns001,x\n", encoding="utf-8")
    with pytest.raises(dataio.DataIOError, match="header"):
        dataio.read_rows(path, COLUMNS)


def test_write_then_read_round_trips(tmp_path):
    """Every value survives exactly, including non-ASCII and commas."""
    path = tmp_path / "labels.csv"
    rows = [row("s001", "naïve, with a comma"), row("s002", "ümlaut")]
    dataio.write_rows_atomic(path, COLUMNS, rows)
    assert dataio.read_rows(path, COLUMNS) == rows


def test_written_file_uses_lf_and_no_bom(tmp_path):
    """The file diffs cleanly in git: bytes contain b"\\n" and no b"\\xef\\xbb\\xbf"."""
    path = tmp_path / "labels.csv"
    dataio.write_rows_atomic(path, COLUMNS, [row("s001", "naïve")])
    data = path.read_bytes()
    assert b"\xef\xbb\xbf" not in data
    assert b"\r\n" not in data
    assert data.endswith(b"\n")


def test_upsert_inserts_a_missing_key(tmp_path):
    """Returns "inserted" and the row appears once."""
    path = tmp_path / "labels.csv"
    dataio.write_rows_atomic(path, COLUMNS, [row("s001")])
    assert dataio.upsert_row(path, COLUMNS, "s002", row("s002")) == "inserted"
    assert [candidate["state_id"] for candidate in dataio.read_rows(path, COLUMNS)] == [
        "s001",
        "s002",
    ]


def test_upsert_updates_in_place_and_keeps_order(tmp_path):
    """Returns "updated", the row count is unchanged, and the row keeps its
    position so the file does not churn on every edit."""
    path = tmp_path / "labels.csv"
    dataio.write_rows_atomic(path, COLUMNS, [row("s001"), row("s002"), row("s003")])
    assert dataio.upsert_row(path, COLUMNS, "s002", row("s002", "changed")) == "updated"
    rows = dataio.read_rows(path, COLUMNS)
    assert [candidate["state_id"] for candidate in rows] == ["s001", "s002", "s003"]
    assert rows[1]["note"] == "changed"


def test_upsert_on_a_missing_file_creates_the_header(tmp_path):
    """"inserted" and the header is written before the row."""
    path = tmp_path / "labels.csv"
    assert dataio.upsert_row(path, COLUMNS, "s001", row("s001")) == "inserted"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(COLUMNS)
    assert dataio.read_rows(path, COLUMNS) == [row("s001")]


def test_interrupted_write_leaves_the_old_file_intact(tmp_path, monkeypatch):
    """Monkeypatch os.replace to raise: the original bytes must be unchanged
    and no temporary file may be left behind."""
    path = tmp_path / "labels.csv"
    original = "state_id,note\ns001,keep\n"
    path.write_text(original, encoding="utf-8", newline="")

    def refuse_to_replace(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(dataio.os, "replace", refuse_to_replace)
    with pytest.raises(OSError):
        dataio.write_rows_atomic(path, COLUMNS, [row("s002")])

    assert path.read_text(encoding="utf-8") == original
    assert list(tmp_path.iterdir()) == [path]


def test_validate_row_reports_a_missing_column():
    """The message names the column."""
    problems = dataio.validate_row({"state_id": "s001"}, COLUMNS)
    assert any("note" in problem for problem in problems)


def test_validate_row_reports_a_newline_in_a_value():
    """A newline in a value would corrupt the next read, so it is rejected."""
    problems = dataio.validate_row({"state_id": "s001", "note": "a\nb"}, COLUMNS)
    assert any("note" in problem for problem in problems)


def test_validate_row_accepts_a_complete_row():
    """Returns an empty list."""
    assert dataio.validate_row(row("s001"), COLUMNS) == []


# ---------------------------------------------------------------------------
# Photo timestamps
# ---------------------------------------------------------------------------


def test_photo_capture_time_prefers_exif_over_mtime(tmp_path):
    """A file whose EXIF says 14:02 and whose mtime is today must report 14:02."""
    path = write_jpeg(tmp_path / "photo.jpg", capture="2026:11:16 14:02:03")
    os.utime(path, (1_700_000_000, 1_700_000_000))
    assert dataio.photo_capture_time(path) == datetime(
        2026, 11, 16, 14, 2, 3, tzinfo=timezone.utc
    )
    assert dataio.capture_time_source(path) == "exif"


def test_photo_capture_time_falls_back_to_mtime(tmp_path):
    """A JPEG with no EXIF reports the filesystem time, and
    capture_time_source says "mtime" rather than hiding the fallback."""
    path = write_jpeg(tmp_path / "photo.jpg")
    os.utime(path, (1_700_000_000, 1_700_000_000))
    assert dataio.photo_capture_time(path) == datetime.fromtimestamp(
        1_700_000_000, tz=timezone.utc
    )
    assert dataio.capture_time_source(path) == "mtime"


def test_photo_capture_time_returns_none_when_the_file_is_missing(tmp_path):
    """No timestamp rather than an exception; the caller warns."""
    missing = tmp_path / "absent.jpg"
    assert dataio.photo_capture_time(missing) is None
    assert dataio.capture_time_source(missing) == "missing"


def test_sort_photos_breaks_ties_by_name(tmp_path):
    """Six photos inside the same EXIF second must still sort deterministically."""
    paths = [
        write_jpeg(tmp_path / name, capture="2026:11:16 14:02:03")
        for name in ("6_B.jpg", "1_U.jpg", "3_F.jpg")
    ]
    assert [path.name for path in dataio.sort_photos(paths)] == [
        "1_U.jpg",
        "3_F.jpg",
        "6_B.jpg",
    ]


def test_exif_subseconds_order_photos_inside_one_second(tmp_path):
    """SubSecTimeOriginal is what separates six shots taken in one second."""
    later = write_jpeg(tmp_path / "a.jpg", capture="2026:11:16 12:00:00", subsec="900")
    earlier = write_jpeg(tmp_path / "b.jpg", capture="2026:11:16 12:00:00", subsec="100")
    assert dataio.exif_datetime(later).microsecond == 900_000
    assert dataio.exif_datetime(earlier).microsecond == 100_000
    assert [path.name for path in dataio.sort_photos([later, earlier])] == [
        "b.jpg",
        "a.jpg",
    ]


def test_group_photos_splits_on_a_gap_larger_than_the_threshold(tmp_path):
    """Twelve photos at 5 s intervals with a 5 min gap in the middle become two
    groups of six."""
    offsets = [0, 5, 10, 15, 20, 25, 600, 605, 610, 615, 620, 625]
    paths = jpeg_series(tmp_path, offsets)
    assert [len(group) for group in dataio.group_photos(paths)] == [6, 6]


def test_group_photos_does_not_pad_a_short_group(tmp_path):
    """A run of five stays a group of five. Padding it is exactly how a shifted
    batch stays silent, so the grouping function is not allowed to do it."""
    offsets = [0, 5, 10, 15, 20, 600, 605, 610, 615, 620, 625]
    paths = jpeg_series(tmp_path, offsets)
    assert [len(group) for group in dataio.group_photos(paths)] == [5, 6]


def test_group_photos_keeps_capture_order(tmp_path):
    """Groups come back in time order, each internally sorted."""
    paths = jpeg_series(tmp_path, [0, 5, 600, 605])
    shuffled = [paths[2], paths[0], paths[3], paths[1]]
    assert dataio.group_photos(shuffled) == [[paths[0], paths[1]], [paths[2], paths[3]]]


# ---------------------------------------------------------------------------
# Integrity
# ---------------------------------------------------------------------------


def test_sha256_of_files_is_stable(tmp_path):
    """Two calls on the same files agree, and the digest is 64 hex characters."""
    paths = [write_jpeg(tmp_path / "1_U.jpg"), write_jpeg(tmp_path / "2_R.jpg")]
    first = dataio.sha256_of_files(paths)
    second = dataio.sha256_of_files(paths)
    assert first == second
    assert len(first) == 64


def test_sha256_of_files_changes_when_content_changes(tmp_path):
    """Appending one byte to one file changes the digest."""
    paths = [write_jpeg(tmp_path / "1_U.jpg"), write_jpeg(tmp_path / "2_R.jpg")]
    before = dataio.sha256_of_files(paths)
    with paths[1].open("ab") as handle:
        handle.write(b"x")
    assert dataio.sha256_of_files(paths) != before


def test_sha256_of_files_changes_when_order_changes(tmp_path):
    """The digest covers order, so a renamed pair is detected."""
    paths = [write_jpeg(tmp_path / "1_U.jpg"), write_jpeg(tmp_path / "2_R.jpg")]
    assert dataio.sha256_of_files(paths) != dataio.sha256_of_files(list(reversed(paths)))


def test_copy_photo_preserves_the_timestamp(tmp_path):
    """The copy's capture time equals the original's, which keeps EXIF ordering
    valid after ingest."""
    source = write_jpeg(tmp_path / "inbox.jpg")
    os.utime(source, (1_700_000_000, 1_700_000_000))
    destination = tmp_path / "raw" / "s001" / "1_U.jpg"
    dataio.copy_photo(source, destination)
    assert destination.read_bytes() == source.read_bytes()
    assert destination.stat().st_mtime_ns == source.stat().st_mtime_ns
    assert dataio.photo_capture_time(destination) == dataio.photo_capture_time(source)


def test_copy_photo_refuses_to_overwrite(tmp_path):
    """Raises instead of replacing a file whose hash is already recorded."""
    source = write_jpeg(tmp_path / "inbox.jpg")
    destination = tmp_path / "1_U.jpg"
    destination.write_bytes(b"already here")
    with pytest.raises(dataio.DataIOError):
        dataio.copy_photo(source, destination)
    assert destination.read_bytes() == b"already here"
