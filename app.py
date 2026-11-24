"""Streamlit app for solving a cube from six face captures."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from typing import Any

import numpy as np
import streamlit as st

from cube_solver.config import COLOUR_NAME
from vision import config
from vision.capture import FaceCapture, assemble_state, capture_face, centre_labels
from vision.draw import contact_sheet, labels_image
from vision.solve import StateError, validate_and_solve, validate_state, verify_solution

TILE = 72
CAMERA_WIDTH = 520
OUTLINE = (24, 24, 27)
ACCENT = ":material/arrow_forward:"

NET_ROWS: tuple[tuple[str | None, ...], ...] = (
    (None, None, "U", None, None),
    (None, "L", "F", "R", "B"),
    (None, None, "D", None, None),
)


def _face_image(capture: FaceCapture | None, face: str, active: bool) -> np.ndarray:
    """Return an RGB image for one net tile."""
    if capture is not None and capture.ok and capture.stickers is not None:
        return contact_sheet(capture.stickers)[:, :, ::-1].copy()

    rgb = np.full((TILE, TILE, 3), config.COLOUR_ANCHOR_RGB[COLOUR_NAME[face]], dtype=np.uint8)
    if active:
        rgb[:5, :, :] = OUTLINE
        rgb[-5:, :, :] = OUTLINE
        rgb[:, :5, :] = OUTLINE
        rgb[:, -5:, :] = OUTLINE
    return rgb


def _swatch(face: str) -> np.ndarray:
    """Return a small RGB swatch for one centre colour."""
    rgb = np.full((28, 28, 3), config.COLOUR_ANCHOR_RGB[COLOUR_NAME[face]], dtype=np.uint8)
    return rgb


def _predicted_face_image(labels: str, face: str, retake: bool) -> np.ndarray:
    """Return predicted label swatches as RGB, outlined when retake is suggested."""
    rgb = labels_image(labels, cell_size=24, gap=2)[:, :, ::-1].copy()
    if retake:
        rgb[:5, :, :] = (220, 38, 38)
        rgb[-5:, :, :] = (220, 38, 38)
        rgb[:, :5, :] = (220, 38, 38)
        rgb[:, -5:, :] = (220, 38, 38)
    return rgb


def _render_predicted_net(state: str, retake: set[str]) -> None:
    """Render the classified face colours for an invalid cube state."""
    st.caption("Predicted colours — what the classifier read on each face")
    for row in NET_ROWS:
        columns = st.columns(5, gap="small")
        for column, face in zip(columns, row, strict=True):
            if face is None:
                continue
            index = config.FACES.index(face) * 9
            labels = state[index : index + 9]
            with column:
                with st.container(horizontal_alignment="center"):
                    st.image(
                        _predicted_face_image(labels, face, face in retake),
                        width=TILE,
                        alt=f"Predicted {face} face, {COLOUR_NAME[face]}",
                    )
                    suffix = " · retake" if face in retake else ""
                    st.caption(f"{face} · {COLOUR_NAME[face]}{suffix}")


def _render_net(faces: dict[str, FaceCapture | None], active: str | None) -> None:
    """Render the persistent cube net with native images and captions."""
    for row in NET_ROWS:
        columns = st.columns(5, gap="small")
        for column, face in zip(columns, row, strict=True):
            if face is None:
                continue
            capture = faces.get(face)
            with column:
                with st.container(horizontal_alignment="center"):
                    st.image(
                        _face_image(capture, face, face == active),
                        width=TILE,
                        alt=f"{face} face, {COLOUR_NAME[face]}"
                        + (" , current step" if face == active else ""),
                    )
                    st.caption(f"{face} · {COLOUR_NAME[face]}")


def _render_orientation(face: str) -> None:
    """Show the four neighbouring centres in a native 3x3 layout."""
    guide = config.FACE_GUIDE[face]
    rows: tuple[tuple[str | None, ...], ...] = (
        (None, guide["above"], None),
        (guide["left"], face, guide["right"]),
        (None, guide["below"], None),
    )
    with st.container(border=True):
        st.markdown("**Hold the cube with these centres around it**")
        for row in rows:
            columns = st.columns(3, gap="small")
            for column, neighbour in zip(columns, row, strict=True):
                if neighbour is None:
                    continue
                with column:
                    with st.container(horizontal_alignment="center"):
                        st.image(
                            _swatch(neighbour),
                            width=28,
                            alt=f"{COLOUR_NAME[neighbour]} centre",
                        )
                        st.caption(COLOUR_NAME[neighbour])


def _previous_face(faces: dict[str, FaceCapture | None], active: str) -> str | None:
    accepted = [
        face
        for face in config.FACES
        if face != active
        and (capture := faces.get(face)) is not None
        and capture.ok
    ]
    return accepted[-1] if accepted else None


def _render_direction(faces: dict[str, FaceCapture | None], active: str) -> None:
    """Show the previous face, an arrow, and the next target."""
    previous = _previous_face(faces, active)
    top_colour = COLOUR_NAME[config.FACE_GUIDE[active]["above"]]
    if previous is None:
        hint = f"Start with the white centre facing the camera and {top_colour} at the top."
    else:
        hint = (
            f"Turn the cube so the {COLOUR_NAME[active]} centre faces the camera; "
            f"keep {top_colour} at the top."
        )

    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            if previous is None:
                st.caption("Start")
            else:
                st.image(
                    _face_image(faces.get(previous), previous, False),
                    width=44,
                    alt=f"Previous face, {previous}",
                )
                st.markdown(ACCENT)
            st.image(_face_image(None, active, True), width=44, alt=f"Next face, {active}")
            st.markdown(hint)


def _init_state() -> None:
    if "faces" not in st.session_state:
        st.session_state.faces = {face: None for face in config.FACES}
    if "attempt" not in st.session_state:
        st.session_state.attempt = {face: 0 for face in config.FACES}
    if "result" not in st.session_state:
        st.session_state.result = None


def _active_face(faces: dict[str, FaceCapture | None]) -> str | None:
    for face in config.FACES:
        capture = faces.get(face)
        if capture is None or not capture.ok:
            return face
    return None


def _accepted_count(faces: dict[str, FaceCapture | None]) -> int:
    return sum(
        1
        for face in config.FACES
        if (capture := faces.get(face)) is not None and capture.ok
    )


def _clear_face(face: str) -> None:
    st.session_state.faces[face] = None
    st.session_state.attempt[face] += 1
    st.session_state.result = None


def _reset_all() -> None:
    for face in config.FACES:
        st.session_state.faces[face] = None
        st.session_state.attempt[face] += 1
    st.session_state.result = None


def _render_retakes(faces: dict[str, FaceCapture | None], source: str) -> None:
    with st.container(horizontal=True, wrap=False):
        for face in config.FACES:
            capture = faces.get(face)
            accepted = capture is not None and capture.ok
            st.button(
                face,
                key=f"{source}_redo_{face}",
                disabled=capture is None,
                icon=":material/check:" if accepted else None,
                help=f"Retake the {COLOUR_NAME[face]} face",
                on_click=_clear_face,
                args=(face,),
            )


def _retake_faces(state: str, problems: list[str]) -> list[str]:
    suspects = [face for face in config.FACES if state.count(face) != 9]
    return suspects or list(config.FACES)


def _solve(state: str, faces: dict[str, FaceCapture | None]) -> dict[str, Any]:
    centres = centre_labels(state)
    wrong = [face for face in config.FACES if centres[face] != face]
    if wrong:
        for face in wrong:
            capture = faces.get(face)
            if capture is not None:
                faces[face] = replace(
                    capture,
                    ok=False,
                    error=f"centre read as {centres[face]}, expected {face}; retake this face",
                )
        return {
            "error": "Centre check failed on " + ", ".join(wrong) + ".",
            "state": state,
            "retake": wrong,
        }

    problems = validate_state(state)
    if problems:
        return {
            "error": "Inconsistent state: " + "; ".join(problems) + ".",
            "state": state,
            "retake": _retake_faces(state, problems),
        }

    try:
        moves = validate_and_solve(state)
    except StateError as exc:
        return {
            "error": f"Not a solvable cube: {exc}.",
            "state": state,
            "retake": list(config.FACES),
        }

    if not verify_solution(state, moves):
        return {
            "error": "Internal solver check failed. No solution shown.",
            "state": state,
        }

    return {"state": state, "moves": moves, "move_count": len(moves.split())}


def _render_step(source: str, active: str) -> None:
    faces: dict[str, FaceCapture | None] = st.session_state.faces
    accepted = _accepted_count(faces)
    st.progress(
        accepted / len(config.FACES),
        text=f"{accepted} of {len(config.FACES)} faces accepted",
    )
    _render_net(faces, active)
    _render_retakes(faces, source)

    colour = COLOUR_NAME[active]
    step = config.FACES.index(active) + 1
    st.subheader(f"Step {step} of {len(config.FACES)} · {colour} face ({active})")

    guide = config.FACE_GUIDE[active]
    st.info(
        f"Put **{COLOUR_NAME[guide['above']]}** at the top of the cube. "
        f"Above: {COLOUR_NAME[guide['above']]} · right: {COLOUR_NAME[guide['right']]} · "
        f"below: {COLOUR_NAME[guide['below']]} · left: {COLOUR_NAME[guide['left']]}.",
        icon=":material/rotate_90_degrees_ccw:",
    )
    _render_orientation(active)
    _render_direction(faces, active)

    key = f"{source}_{active}_{st.session_state.attempt[active]}"
    if source == "camera":
        with st.container(horizontal_alignment="center"):
            uploaded = st.camera_input(
                f"Capture the {colour} face", key=key, width=CAMERA_WIDTH, resolution="720p"
            )
    else:
        uploaded = st.file_uploader(
            f"Upload the {colour} face", type=("jpg", "jpeg", "png"), key=key
        )

    if uploaded is not None:
        data = uploaded.getvalue()
        current = faces.get(active)
        if current is None or current.digest != hashlib.sha256(data).hexdigest():
            faces[active] = capture_face(data, active)
            st.session_state.result = None
            st.rerun()

    capture = faces.get(active)
    if capture is not None and not capture.ok:
        if capture.image is not None:
            st.image(
                capture.image[:, :, ::-1].copy(),
                caption="Rejected capture",
                width=260,
                alt="Rejected face capture, check the guidance below",
            )
        st.error(capture.error or "capture rejected")
        st.caption(
            f"Area {capture.area_fraction:.0%} · edge ratio {capture.edge_ratio:.2f} · "
            f"centre {capture.detected_colour or 'unknown'}"
        )

    with st.container(horizontal=True):
        st.button(
            "Reset all",
            icon=":material/restart_alt:",
            key=f"{source}_reset",
            on_click=_reset_all,
        )


def _render_solution() -> None:
    faces: dict[str, FaceCapture | None] = st.session_state.faces
    _render_net(faces, None)

    if st.session_state.result is None:
        if st.button("Solve cube", type="primary", icon=":material/auto_fix:", key="solve"):
            state = assemble_state(faces)
            st.session_state.result = _solve(state, faces)
            st.rerun()
        return

    result = st.session_state.result
    if "error" in result:
        st.error(result["error"], icon=":material/error:")
        state = result.get("state")
        retake = set(result.get("retake", []))
        if state and len(state) == 54 and set(state) <= set(COLOUR_NAME):
            _render_predicted_net(state, retake)
            st.caption("Red outline marks faces to retake.")
        else:
            st.caption("Retake the face that was read wrong, or start over.")
        _render_retakes(faces, "solution")
        st.button(
            "Start over",
            icon=":material/restart_alt:",
            key="solution_reset",
            on_click=_reset_all,
        )
        return

    st.success(
        "The moves were applied to the detected state and reached the solved cube.",
        title="Solution verified",
        icon=":material/check_circle:",
    )
    st.caption("Detected state, URFDLB order")
    st.code(result["state"], language=None)
    st.caption(f"{result['move_count']} moves")
    st.code(result["moves"], language=None)
    st.button(
        "New cube",
        icon=":material/restart_alt:",
        key="solution_new",
        on_click=_reset_all,
    )


def main() -> None:
    st.set_page_config(page_title="Cube solver", page_icon=":material/view_in_ar:")
    _init_state()
    st.title("Cube solver", icon=":material/view_in_ar:")
    st.caption("Capture one face at a time. Each frame is checked before you move on.")

    faces: dict[str, FaceCapture | None] = st.session_state.faces
    active = _active_face(faces)
    if active is None:
        _render_solution()
        return

    mode = st.segmented_control(
        "Capture mode",
        ["Camera", "Upload photos"],
        default="Camera",
        key="capture_mode",
    )
    if mode == "Camera":
        _render_step("camera", active)
    else:
        _render_step("upload", active)


if __name__ == "__main__":
    main()
