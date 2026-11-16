"""Acceptance criteria for ``cube_solver.dataset.ingest``.

This is the highest-risk script in the pipeline, so its tests are written as
failure scenarios rather than happy paths. The dangerous case is boring: one
photo missing from a bulk dump shifts every state after it, and nothing about
the photographs themselves reveals the error. The batching rules below are what
turn that into a refused batch.

Photo fixtures are synthetic solid-colour images written with OpenCV, so these
tests need no real photographs::

    uv sync --extra dataset
    uv run pytest -q tests/test_ingest.py
"""

import pytest

pytestmark = pytest.mark.skip(reason="ingest not implemented yet")


def test_pending_states_are_returned_in_shoot_order():
    """Two sessions' worth of labels: only this session's pending states come
    back, ordered by plan.shoot_order, not by state id."""


def test_grouping_by_capture_time_recovers_the_expected_states():
    """Twelve synthetic states, five seconds between photos and three minutes
    between states, group into twelve groups of six."""


def test_a_missing_photo_is_a_warning_and_blocks_the_batch():
    """Delete one photo: the group count no longer matches, and
    IngestPlan.acceptable is False. Nothing is copied."""


def test_a_wrong_total_count_is_not_repaired():
    """Eleven photos for two states must not be split into 6 + 5 or padded;
    the batch is refused with a message naming the expected count."""


def test_a_shifted_batch_scores_near_chance_and_is_rejected():
    """Rename every group to its neighbour's state id. Each group is internally
    consistent, so only the ground-truth score catches it: agreement falls to
    roughly one sticker in six and the batch is refused."""


def test_photos_are_named_in_urfd_order():
    """After a successful ingest the folder holds 1_U.jpg..6_B.jpg and the
    mapping recorded in the plan matches the sorted order."""


def test_dry_run_writes_nothing():
    """No data/raw directory, no net.png, no labels.csv change."""


def test_an_existing_state_directory_is_never_overwritten():
    """Re-running ingest for a state that already has photos raises instead of
    replacing them, because the recorded photo_sha would no longer match."""


def test_ingest_renders_the_net_from_the_label_not_the_photos():
    """net.png is byte-identical to render_net_image(facelet_string), so a
    wrong label is visible in the net rather than hidden behind a correct
    render of a wrong read."""


def test_status_advances_to_ingested_only_for_copied_states():
    """States after a mid-batch failure keep pending_photos, so a rerun does
    not redo completed work."""


def test_ingest_records_photo_sha_and_photo_count():
    """photo_sha equals dataio.sha256_of_files over the six copied files."""


def test_ingest_never_writes_a_facelet_string():
    """The label comes from enter_state; ingest may not create or modify it."""


def test_a_conflicting_rotation_is_a_warning():
    """A state whose best rotation is not 0 is ingested but flagged, so it is
    visible in the report rather than silently accepted."""
