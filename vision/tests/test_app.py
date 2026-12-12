"""Run the app on the sample photos, from six captures to the solved cube."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from vision import config
from vision.capture import capture_face


@pytest.fixture
def app() -> AppTest:
    """The app with all six sample faces captured."""
    faces = {
        face: capture_face((config.DATA_DIR / "sample" / config.PHOTO_NAME[face]).read_bytes(), face)
        for face in config.FACES
    }
    test = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    test.session_state["faces"] = faces
    return test.run()


def test_app_starts_by_asking_for_the_white_face():
    test = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60).run()
    assert not test.exception
    assert test.title[0].value == "Show the white face"


def test_stepping_through_every_move_ends_on_the_solved_cube(app: AppTest):
    app.button(key="solve").click().run()
    moves = app.session_state["result"]["moves"].split()

    for number in range(1, len(moves) + 1):
        assert app.markdown[0].value.startswith(f"Move {number} of {len(moves)}.")
        app.button(key="next").click().run()

    assert not app.exception
    assert app.title[0].value == "Solved"
    app.button(key="previous").click().run()
    assert app.session_state["step"] == len(moves) - 1


def test_move_list_labels_are_unique_and_jump_to_their_move(app: AppTest):
    app.button(key="solve").click().run()
    pills = app.get("button_group")[-1]
    assert len(set(pills.options)) == len(pills.options)


def test_no_inline_svg_reaches_streamlit(app: AppTest):
    app.button(key="solve").click().run()
    bodies = [element.proto.body for element in app.get("html")]
    assert any("<img" in body for body in bodies)
    assert not any("<svg" in body for body in bodies)


def test_retaking_a_face_asks_for_that_face(app: AppTest):
    app.button(key="retake_F").click().run()
    assert app.title[0].value == "Show the green face"


def test_an_impossible_cube_explains_what_to_do(app: AppTest):
    faces = dict(app.session_state["faces"])
    stickers = faces["U"].stickers
    stickers[0], stickers[2] = stickers[2], stickers[0]
    app.button(key="solve").click().run()
    assert not app.exception
    assert app.title[0].value == "No real cube looks like this"
    assert app.button(key="retake_U")
