"""Streamlit app for solving a cube from six face captures."""

from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st

import app_view
from cube_solver.config import COLOUR_NAME
from cube_solver.cube import SOLVED, apply_moves
from vision import config
from vision.capture import FaceCapture, assemble_state, capture_face
from vision.draw import lab_to_bgr_uint8
from vision.solve import StateError, validate_and_solve, validate_state, verify_solution

CAMERA, UPLOAD = "Camera", "Upload photos"

#: Streamlit's theme covers colour and type. This sets the page measure and lets
#: the heading shrink on phones, where "counterclockwise" must fit on one line.
STYLE = """
<style>
.stMainBlockContainer { max-width: 1160px; padding-top: 3.5rem; padding-bottom: 3rem; }
.wordmark { font-weight: 800; font-size: 1.125rem; letter-spacing: -0.01em; margin: 0; }
h1 { font-size: clamp(2rem, 9vw, 2.5rem) !important; letter-spacing: -0.025em;
     line-height: 1.1 !important; text-wrap: balance; }
.st-key-move [data-testid="stMarkdownContainer"] p { max-width: 46ch; }
</style>
"""


def _init_state() -> None:
    defaults: dict[str, Any] = {
        "faces": {face: None for face in config.FACES},
        "attempt": {face: 0 for face in config.FACES},
        "result": None,
        "step": 0,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _accepted(face: str) -> FaceCapture | None:
    """Return the accepted capture of one face, or None."""
    capture: FaceCapture | None = st.session_state.faces.get(face)
    return capture if capture is not None and capture.ok else None


def _active_face() -> str | None:
    """Return the next face to capture, or None when all six are accepted."""
    return next((face for face in config.FACES if _accepted(face) is None), None)


def _clear_face(face: str) -> None:
    st.session_state.faces[face] = None
    st.session_state.attempt[face] += 1
    st.session_state.result = None


def _reset_all() -> None:
    for face in config.FACES:
        _clear_face(face)


def _captured_stickers() -> dict[str, list[str] | None]:
    """Return the colours measured on each accepted face, as CSS colours."""
    stickers: dict[str, list[str] | None] = {}
    for face in config.FACES:
        capture = _accepted(face)
        if capture is None or capture.stickers is None:
            stickers[face] = None
            continue
        stickers[face] = []
        for lab in capture.stickers:
            blue, green, red = lab_to_bgr_uint8(lab).reshape(-1)[:3]
            stickers[face].append(f"#{red:02x}{green:02x}{blue:02x}")
    return stickers


def _solve(state: str) -> dict[str, Any]:
    """Return the moves for a state, or the reason it has none."""
    problems = [
        problem
        for problem in validate_state(state)
        if not problem.startswith("centres out of order")
    ]
    if problems:
        return {"state": state, "error": "; ".join(problems)}
    try:
        moves = validate_and_solve(state)
    except StateError as exc:
        return {"state": state, "error": str(exc)}
    if not verify_solution(state, moves):
        return {
            "state": state,
            "error": "solution check failed",
            "detail": "The solver returned moves that do not solve this cube, so they are not shown.",
        }
    return {"state": state, "moves": moves}


def _solve_captures() -> None:
    st.session_state.result = _solve(assemble_state(st.session_state.faces))
    _go_to(0)


def _go_to(step: int) -> None:
    """Show one move of the solution; the step after the last is the solved cube."""
    moves = (st.session_state.result or {}).get("moves", "").split()
    st.session_state.step = max(0, min(step, len(moves)))
    st.session_state.move_pick = st.session_state.step if st.session_state.step < len(moves) else None


def _pick_move() -> None:
    picked = st.session_state.move_pick
    _go_to(st.session_state.step if picked is None else picked)


def _render_net(svg: str) -> None:
    st.html(app_view.picture(svg, 620))


def _render_retakes() -> None:
    """Offer a retake for every face already captured."""
    captured = [face for face in config.FACES if _accepted(face) is not None]
    if not captured:
        return
    st.markdown("Retake a face")
    with st.container(horizontal=True, gap="small"):
        for face in captured:
            st.button(
                COLOUR_NAME[face].capitalize(),
                key=f"retake_{face}",
                on_click=_clear_face,
                args=(face,),
            )
        st.button("Start over", key="reset", type="tertiary", on_click=_reset_all)


def _render_capture(active: str) -> None:
    """Ask for one face and read it."""
    colour = COLOUR_NAME[active]
    above = COLOUR_NAME[config.FACE_GUIDE[active]["above"]]
    action, net = st.columns([5, 6], gap="large")

    with action:
        st.title(f"Show the {colour} face", anchor=False)
        st.markdown(
            f"Face {config.FACES.index(active) + 1} of {len(config.FACES)}. Point the {colour} "
            f"center at the camera and keep {above} at the top of the picture."
        )
        st.html(app_view.guide_html(active))
        mode = st.segmented_control(
            "Capture mode",
            [CAMERA, UPLOAD],
            default=CAMERA,
            required=True,
            key="capture_mode",
            label_visibility="collapsed",
        )
        key = f"{mode}_{active}_{st.session_state.attempt[active]}"
        if mode == CAMERA:
            photo = st.camera_input(f"Photograph the {colour} face", key=key, resolution="720p")
        else:
            photo = st.file_uploader(
                f"Photo of the {colour} face", type=("jpg", "jpeg", "png"), key=key
            )

        capture: FaceCapture | None = st.session_state.faces[active]
        if photo is not None:
            data = photo.getvalue()
            if capture is None or capture.digest != hashlib.sha256(data).hexdigest():
                st.session_state.faces[active] = capture_face(data, active)
                st.session_state.result = None
                st.rerun()
        if capture is not None and not capture.ok:
            reason = capture.error or "the photo could not be read"
            st.error(f"**Take this one again.** {reason[0].upper()}{reason[1:]}.")

    with net:
        read = sum(_accepted(face) is not None for face in config.FACES)
        _render_net(
            app_view.net_svg(
                _captured_stickers(),
                active=active,
                label=f"Unfolded cube, {read} of 6 faces read, {colour} next",
            )
        )
        _render_retakes()


def _render_review() -> None:
    """Let the user compare the reading with the cube before solving."""
    action, net = st.columns([5, 6], gap="large")
    with action:
        st.title("Check the colors", anchor=False)
        st.markdown(
            "All six faces are in. Compare the net with your cube, and retake any face "
            "that looks wrong."
        )
        st.button("Solve cube", type="primary", key="solve", on_click=_solve_captures)
    with net:
        _render_net(app_view.net_svg(_captured_stickers(), label="Unfolded cube, all faces read"))
        _render_retakes()


def _render_impossible(result: dict[str, Any]) -> None:
    """Show what was read when it is not a cube that can be solved."""
    action, net = st.columns([5, 6], gap="large")
    with action:
        st.title("No real cube looks like this", anchor=False)
        st.markdown(
            "At least one sticker was misread, or a face was photographed at the wrong "
            "rotation. The net shows the color chosen for every sticker. Find the face that "
            "differs from your cube and retake it."
        )
        if "detail" in result:
            st.markdown(result["detail"])
    with net:
        _render_net(
            app_view.net_svg(
                app_view.state_stickers(result["state"]), label="Unfolded cube as it was read"
            )
        )
        _render_retakes()


def _render_solution(result: dict[str, Any]) -> None:
    """Walk through the solution one move at a time."""
    moves: list[str] = result["moves"].split()
    step: int = st.session_state.step
    done = step >= len(moves)
    move = None if done else moves[step]
    state = SOLVED if done else apply_moves(result["state"], " ".join(moves[:step]))

    action, net = st.columns([5, 6], gap="large")
    with action, st.container(key="move"):
        if move is None:
            st.title("Solved", anchor=False)
            st.markdown(f"That took {len(moves)} moves.")
        else:
            st.title(app_view.describe_move(move), anchor=False)
            st.markdown(
                f"Move {step + 1} of {len(moves)}. Keep white on top and green in front. "
                "Clockwise is as seen looking straight at that side."
            )
        st.html(app_view.picture(app_view.cube_svg(state, move), 360))
        with st.container(horizontal=True):
            st.button(
                "Previous move",
                key="previous",
                disabled=step == 0,
                shortcut="Left",
                on_click=_go_to,
                args=(step - 1,),
            )
            if done:
                st.button("Solve another cube", type="primary", key="new", on_click=_reset_all)
            else:
                st.button(
                    "Next move",
                    key="next",
                    type="primary",
                    shortcut="Right",
                    on_click=_go_to,
                    args=(step + 1,),
                )

    with net:
        _render_net(
            app_view.net_svg(
                app_view.state_stickers(state),
                active=move[0] if move else None,
                label="Unfolded cube before this move" if move else "Unfolded solved cube",
            )
        )
        st.pills(
            "All moves",
            range(len(moves)),
            # Pills are matched by label, so repeated moves need their number.
            format_func=lambda index: f"{index + 1}. {moves[index]}",
            key="move_pick",
            on_change=_pick_move,
        )
        with st.expander("Copy the solution"):
            st.code(result["moves"], language=None, wrap_lines=True)
            st.markdown("The scrambled cube as 54 letters, in URFDLB order")
            st.code(result["state"], language=None, wrap_lines=True)
        if not done:
            st.button("Start over", key="reset", type="tertiary", on_click=_reset_all)


def main() -> None:
    st.set_page_config(
        page_title="Cube solver", page_icon=":material/view_in_ar:", layout="wide"
    )
    st.html(STYLE)
    _init_state()
    st.html('<p class="wordmark">Cube solver</p>')

    active = _active_face()
    result: dict[str, Any] | None = st.session_state.result
    if active is not None:
        _render_capture(active)
    elif result is None:
        _render_review()
    elif "error" in result:
        _render_impossible(result)
    else:
        _render_solution(result)


if __name__ == "__main__":
    main()
