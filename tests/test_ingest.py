"""Acceptance criteria for ``cube_solver.dataset.ingest``.

The dangerous case is boring: one photo missing from a bulk dump shifts every
state after it, and nothing about the photographs themselves reveals the error.
The batching rules below turn that into a refused batch.

Ingest reads no pixels, so the fixtures are plain bytes with JPEG suffixes and
controlled modification times.
"""

import os
import random
from datetime import datetime, timezone
from pathlib import Path

import pytest

from cube_solver import config, cube, dataio
from cube_solver.dataset import ingest

BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def scramble_for(index: int) -> str:
    return cube.random_scramble(20, rng=random.Random(index))


def state_for(index: int) -> str:
    return cube.apply_moves(cube.SOLVED, scramble_for(index))


def make_label(state_id: str, index: int, *, session: str = "pilot", status: str = "pending_photos"):
    row = {column: "" for column in config.LABEL_COLUMNS}
    row.update(
        state_id=state_id,
        facelet_string=state_for(index),
        scramble=scramble_for(index),
        scramble_source="generated",
        cube_id="c1",
        lighting="daylight_window",
        split="train",
        session_id=session,
        status=status,
    )
    return row


def write_labels(labels: Path, rows) -> Path:
    dataio.write_rows_atomic(labels, config.LABEL_COLUMNS, rows)
    return labels


def write_photo(path: Path, timestamp: float, content: bytes = b"photo bytes") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    os.utime(path, (timestamp, timestamp))
    return path


def write_bulk_state(directory: Path, index: int, *, count: int = config.PHOTOS_PER_STATE):
    paths = []
    for position, face in enumerate(cube.FACES[:count]):
        path = directory / f"s{index:02d}_{position + 1}_{face}.jpg"
        paths.append(write_photo(path, BASE_TIME + index * 180 + position * 5))
    return paths


def write_per_state_folder(inbox: Path, state_id: str, index: int):
    directory = inbox / state_id
    paths = []
    for position, face in enumerate(cube.FACES):
        # Deliberately not alphabetical: capture time must decide the order.
        source = directory / f"{6 - position}_{face}.jpg"
        paths.append(write_photo(source, BASE_TIME + index * 180 + position * 5))
    return paths


def setup_two_states(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "data" / "raw")
    inbox = tmp_path / "inbox"
    labels = write_labels(
        tmp_path / "labels.csv",
        [make_label("s001", 1), make_label("s002", 2)],
    )
    return inbox, labels


# ---------------------------------------------------------------------------
# Batch rules
# ---------------------------------------------------------------------------


def test_pending_states_are_returned_in_shoot_order(tmp_path):
    """Two sessions' worth of labels: only this session's pending states come
    back, ordered by plan.shoot_order, not by state id."""
    labels = write_labels(
        tmp_path / "labels.csv",
        [
            make_label("s002", 2, session="pilot"),
            make_label("s003", 3, session="other"),
            make_label("s001", 1, session="pilot"),
            make_label("s004", 4, session="pilot", status="ingested"),
        ],
    )
    assert ingest.pending_states("pilot", labels) == ["s001", "s002"]


def test_grouping_by_capture_time_recovers_the_expected_states(monkeypatch, tmp_path):
    """Twelve states, five seconds between photos and three minutes between
    states, group into twelve groups of six."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "data" / "raw")
    inbox = tmp_path / "inbox"
    bulk = inbox / "pilot"
    labels_rows = []
    for index in range(1, 13):
        write_bulk_state(bulk, index)
        labels_rows.append(make_label(config.format_state_id(index), index))
    labels = write_labels(tmp_path / "labels.csv", labels_rows)

    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    assert len(plan.groups) == 12
    assert all(len(group.photos) == config.PHOTOS_PER_STATE for group in plan.groups)
    assert all(group.time_source == "mtime" for group in plan.groups)
    assert plan.acceptable
    assert all("ordered by mtime" in warning for warning in plan.warnings)


def test_a_missing_photo_blocks_the_batch(monkeypatch, tmp_path):
    """Delete one photo: the group count no longer matches, and
    IngestPlan.acceptable is False. Nothing is copied."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    bulk = inbox / "pilot"
    write_bulk_state(bulk, 1)
    write_bulk_state(bulk, 2, count=config.PHOTOS_PER_STATE - 1)

    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    assert not plan.acceptable
    assert any("expected 12 photos" in blocker for blocker in plan.blockers)
    assert ingest.execute(plan, labels_path=labels)
    assert not config.RAW_DIR.exists()


def test_a_wrong_total_count_is_not_repaired(monkeypatch, tmp_path):
    """Eleven photos for two states must not be split into 6 + 5 or padded;
    the batch is refused with a message naming the expected count."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    bulk = inbox / "pilot"
    write_bulk_state(bulk, 1)
    write_bulk_state(bulk, 2, count=5)
    write_photo(bulk / "stray_13.jpg", BASE_TIME + 900)

    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    assert not plan.acceptable
    assert any("expected 12 photos" in blocker for blocker in plan.blockers)
    assert all(len(group.photos) == config.PHOTOS_PER_STATE for group in plan.groups)


def test_per_state_folders_take_precedence_over_a_bulk_dump(monkeypatch, tmp_path):
    """If one per-state folder exists, missing folders are blockers rather
    than being silently replaced by bulk groups."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    write_bulk_state(inbox / "pilot", 1)
    write_bulk_state(inbox / "pilot", 2)

    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    assert [group.state_id for group in plan.groups] == ["s001"]
    assert any("missing" in blocker for blocker in plan.blockers)
    assert not plan.acceptable


def test_explicit_state_ids_zip_with_bulk_groups(monkeypatch, tmp_path):
    """--state-ids overrides the pending-label lookup for the mapping."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_bulk_state(inbox / "pilot", 1)
    write_bulk_state(inbox / "pilot", 2)

    plan = ingest.build_plan(
        "pilot", inbox=inbox, labels_path=labels, state_ids=["s002", "s001"]
    )
    assert [group.state_id for group in plan.groups] == ["s002", "s001"]
    assert plan.acceptable


# ---------------------------------------------------------------------------
# Applying a plan
# ---------------------------------------------------------------------------


def test_photos_are_named_in_urfd_order(monkeypatch, tmp_path):
    """After a successful ingest the folder holds 1_U.jpg..6_B.jpg and the
    mapping recorded in the plan matches the capture order."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    sources = write_per_state_folder(inbox, "s001", 1)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    mapping = ingest.format_plan(plan)
    assert "1_U.jpg <- 6_U.jpg" in mapping
    assert "6_B.jpg <- 1_B.jpg" in mapping

    ingest.execute(plan, dry_run=False, labels_path=labels)
    raw = config.raw_dir("s001")
    assert sorted(path.name for path in raw.iterdir()) == sorted(config.PHOTO_FILENAMES)
    for source, target in zip(sources, config.photo_paths("s001")):
        assert target.read_bytes() == source.read_bytes()


def test_dry_run_writes_nothing(monkeypatch, tmp_path):
    """No data/raw directory and no labels.csv change."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    before = labels.read_bytes()

    assert ingest.execute(plan, dry_run=True, labels_path=labels)
    assert not config.RAW_DIR.exists()
    assert labels.read_bytes() == before


def test_an_existing_state_directory_is_never_overwritten(monkeypatch, tmp_path):
    """Re-running ingest for a state that already has photos raises instead of
    replacing them, because the recorded photo_sha would no longer match."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)

    sentinel = config.raw_dir("s001") / "1_U.jpg"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_bytes(b"do not touch")
    with pytest.raises(dataio.DataIOError, match="refusing to overwrite"):
        ingest.execute(plan, dry_run=False, labels_path=labels)
    assert sentinel.read_bytes() == b"do not touch"


def test_status_advances_to_ingested_only_for_copied_states(monkeypatch, tmp_path):
    """States after a mid-batch failure keep pending_photos, so a rerun does
    not redo completed work."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    write_per_state_folder(inbox, "s002", 2)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)

    config.raw_dir("s002").mkdir(parents=True)
    with pytest.raises(dataio.DataIOError):
        ingest.execute(plan, dry_run=False, labels_path=labels)

    rows = {row["state_id"]: row for row in dataio.read_rows(labels, config.LABEL_COLUMNS)}
    assert rows["s001"]["status"] == config.Status.INGESTED
    assert rows["s002"]["status"] == config.Status.PENDING_PHOTOS


def test_ingest_records_photo_sha_and_photo_count(monkeypatch, tmp_path):
    """photo_sha equals dataio.sha256_of_files over the six copied files."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    sources = write_per_state_folder(inbox, "s001", 1)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    ingest.execute(plan, dry_run=False, labels_path=labels)

    row = dataio.read_rows(labels, config.LABEL_COLUMNS)[0]
    assert row["n_photos"] == "6"
    assert row["photo_sha"] == dataio.sha256_of_files(config.photo_paths("s001"))
    assert row["captured_at"] == datetime.fromtimestamp(
        min(path.stat().st_mtime for path in sources), tz=timezone.utc
    ).isoformat()
    assert row["rotation_ok"] == ""


def test_ingest_never_writes_a_facelet_string(monkeypatch, tmp_path):
    """The label comes from enter_state; ingest may not create or modify it."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    before = dataio.read_rows(labels, config.LABEL_COLUMNS)[0]
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    ingest.execute(plan, dry_run=False, labels_path=labels)
    after = dataio.read_rows(labels, config.LABEL_COLUMNS)[0]
    assert after["facelet_string"] == before["facelet_string"] == state_for(1)
    assert after["scramble"] == before["scramble"]


def test_run_defaults_to_a_read_only_dry_run(monkeypatch, tmp_path, capsys):
    """Without --confirm the CLI prints the mapping and writes nothing."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    before = labels.read_bytes()

    assert (
        ingest.main(
            [
                "pilot",
                "--state-ids",
                "s001",
                "--inbox",
                str(inbox),
                "--labels-path",
                str(labels),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "1_U.jpg <- 6_U.jpg" in output
    assert "dry run; nothing written" in output
    assert not config.RAW_DIR.exists()
    assert labels.read_bytes() == before


def test_pending_states_outside_the_plan_need_no_plan_mode(tmp_path):
    labels = write_labels(
        tmp_path / "labels.csv",
        [make_label("s061", 0, session="debug"), make_label("s062", 1, session="debug")],
    )
    with pytest.raises(ValueError, match="frozen plan"):
        ingest.pending_states("debug", labels)
    assert ingest.pending_states("debug", labels, plan=False) == ["s061", "s062"]
