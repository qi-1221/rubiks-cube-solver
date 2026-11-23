"""Acceptance criteria for ``cube_solver.dataset.ingest``.

One missing photo in a bulk dump shifts every later state. The photographs do
not reveal that error. The batching rules turn that case into a refused batch.

Ingest reads no pixels. The fixtures use plain bytes with JPEG suffixes and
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


def test_pending_states_are_returned_in_state_id_order(tmp_path):
    """Return pending states for one session, ordered by state id."""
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
    """Group twelve states into twelve groups of six by capture time."""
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
    """Refuse a batch when one photo is missing and copy nothing."""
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
    """Refuse eleven photos for two states. Do not split or pad the batch."""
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
    """Treat missing per-state folders as blockers when any per-state folder exists."""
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
    """Write 1_U.jpg..6_B.jpg in capture order after a successful ingest."""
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
    """Leave data/raw and labels.csv unchanged during a dry run."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    before = labels.read_bytes()

    assert ingest.execute(plan, dry_run=True, labels_path=labels)
    assert not config.RAW_DIR.exists()
    assert labels.read_bytes() == before


def test_reuploading_valid_photos_updates_existing_state(monkeypatch, tmp_path):
    """Replace existing photos and update metadata for the same valid state."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)
    ingest.execute(plan, dry_run=False, labels_path=labels)

    first = dataio.read_rows(labels, config.LABEL_COLUMNS)[0]
    old_hash = first["photo_sha"]

    inbox2 = tmp_path / "inbox2"
    directory = inbox2 / "s001"
    new_sources = []
    for position, face in enumerate(cube.FACES):
        source = directory / f"{6 - position}_{face}.jpg"
        new_sources.append(
            write_photo(source, BASE_TIME + 7 * 180 + position * 5, content=f"new-{face}".encode())
        )
    plan2 = ingest.build_plan("pilot", inbox=inbox2, labels_path=labels, state_ids=["s001"])
    assert plan2.acceptable
    assert plan2.groups[0].update
    ingest.execute(
        plan2,
        dry_run=False,
        labels_path=labels,
        lighting="warm_lamp",
        camera="new camera",
    )

    updated = dataio.read_rows(labels, config.LABEL_COLUMNS)[0]
    assert updated["status"] == config.Status.INGESTED
    assert updated["photo_sha"] != old_hash
    assert updated["photo_sha"] == dataio.sha256_of_files(config.photo_paths("s001"))
    assert updated["lighting"] == "warm_lamp"
    assert updated["camera"] == "new camera"
    assert updated["facelet_string"] == first["facelet_string"]
    assert updated["scramble"] == first["scramble"]
    for source, target in zip(new_sources, config.photo_paths("s001")):
        assert target.read_bytes() == source.read_bytes()


def test_status_advances_to_ingested_only_for_copied_states(monkeypatch, tmp_path):
    """Mark copied states ingested and keep later states pending after failure."""
    inbox, labels = setup_two_states(monkeypatch, tmp_path)
    write_per_state_folder(inbox, "s001", 1)
    write_per_state_folder(inbox, "s002", 2)
    plan = ingest.build_plan("pilot", inbox=inbox, labels_path=labels)

    original_replace = dataio.replace_photo

    def fail_on_s002(source, destination):
        if destination.parent.name == "s002":
            raise dataio.DataIOError("boom")
        return original_replace(source, destination)

    # Force an error on second state by making copy fail via pre-existing bad target path.
    # Easier: monkeypatch copy_photo to fail for s002.
    import cube_solver.dataio as dio

    original_copy = dio.copy_photo

    def fail_copy(source, destination):
        if destination.parent.name == "s002" and destination.name == "1_U.jpg":
            raise dataio.DataIOError("boom")
        return original_copy(source, destination)

    monkeypatch.setattr(dio, "copy_photo", fail_copy)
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
    """Leave facelet_string and scramble unchanged."""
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
