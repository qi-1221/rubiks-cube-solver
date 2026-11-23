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
from vision.draw import lab_to_bgr_uint8
from vision.solve import StateError, validate_and_solve, validate_state, verify_solution

ACCENT = "#ff4b4b"
NET_CELL = 72
THUMB = 56
REDO = 44
GUIDE_SIZE = 320

NET_POSITION: dict[str, tuple[int, int]] = {
    "U": (2, 1),
    "L": (1, 2),
    "F": (2, 2),
    "R": (3, 2),
    "B": (4, 2),
    "D": (2, 3),
}

CROSS_POSITION: dict[str, tuple[int, int]] = {
    "above": (2, 1),
    "left": (1, 2),
    "right": (3, 2),
    "below": (2, 3),
}


def _hex(lab: np.ndarray) -> str:
    blue, green, red = (int(value) for value in lab_to_bgr_uint8(lab))
    return f"#{red:02x}{green:02x}{blue:02x}"


def _anchor_hex(face: str) -> str:
    red, green, blue = config.COLOUR_ANCHOR_RGB[COLOUR_NAME[face]]
    return f"#{red:02x}{green:02x}{blue:02x}"


def _text_on(face: str) -> str:
    red, green, blue = config.COLOUR_ANCHOR_RGB[COLOUR_NAME[face]]
    luminance = (0.299 * red + 0.587 * green + 0.114 * blue) / 255.0
    return "#111111" if luminance > 0.6 else "#ffffff"


def _label_html(face: str) -> str:
    return (
        f'<div style="font-size:13px;font-weight:600;line-height:1.1">{face}</div>'
        f'<div style="font-size:10px;font-weight:400;opacity:.85">{COLOUR_NAME[face]}</div>'
    )


def _sticker_grid(stickers: list[np.ndarray], size: int) -> str:
    cells = "".join(f'<div style="background:{_hex(lab)}"></div>' for lab in stickers)
    return (
        f'<div style="display:grid;grid-template-columns:repeat(3,1fr);'
        f'grid-template-rows:repeat(3,1fr);gap:2px;width:{size}px;height:{size}px">'
        f"{cells}</div>"
    )


def _face_cell(
    capture: FaceCapture | None,
    face: str,
    size: int = NET_CELL,
    *,
    active: bool = False,
) -> str:
    ring = f"box-shadow:0 0 0 3px {ACCENT};" if active else ""
    if capture is not None and capture.ok and capture.stickers is not None:
        return (
            f'<div style="width:{size}px;height:{size}px;border-radius:6px;'
            f'overflow:hidden;{ring}">{_sticker_grid(capture.stickers, size)}</div>'
        )
    if active:
        return (
            f'<div style="width:{size}px;height:{size}px;border-radius:6px;{ring}'
            f'background:{_anchor_hex(face)};color:{_text_on(face)};display:flex;'
            f'flex-direction:column;align-items:center;justify-content:center">'
            f"{_label_html(face)}</div>"
        )
    return (
        f'<div style="width:{size}px;height:{size}px;border-radius:6px;'
        f'border:2px dashed rgba(120,120,120,.45);color:rgba(90,90,90,.9);'
        f'display:flex;flex-direction:column;align-items:center;justify-content:center">'
        f"{_label_html(face)}</div>"
    )


def _net_html(faces: dict[str, FaceCapture | None], active: str | None) -> str:
    cells = []
    for face in config.FACES:
        column, row = NET_POSITION[face]
        cells.append(
            f'<div style="grid-column:{column};grid-row:{row}">'
            f"{_face_cell(faces.get(face), face, NET_CELL, active=face == active)}</div>"
        )
    return (
        f'<div style="display:grid;grid-template-columns:repeat(4,{NET_CELL}px);'
        f'grid-template-rows:repeat(3,{NET_CELL}px);gap:8px;justify-content:center;'
        f'margin:8px 0 12px">' + "".join(cells) + "</div>"
    )


def _orientation_html(face: str) -> str:
    guide = config.FACE_GUIDE[face]
    slots = []
    for position, (column, row) in CROSS_POSITION.items():
        letter = guide[position]
        slots.append(
            f'<div style="grid-column:{column};grid-row:{row};'
            f'border:1px solid rgba(120,120,120,.35);border-radius:6px;display:flex;'
            f'flex-direction:column;align-items:center;justify-content:center;'
            f'color:rgba(60,60,60,.95)">{_label_html(letter)}</div>'
        )
    slots.append(
        f'<div style="grid-column:2;grid-row:2;border-radius:6px;'
        f'background:{_anchor_hex(face)};color:{_text_on(face)};display:flex;'
        f'flex-direction:column;align-items:center;justify-content:center;'
        f'box-shadow:0 0 0 3px {ACCENT}">{_label_html(face)}</div>'
    )
    return (
        '<div style="display:grid;grid-template-columns:repeat(3,84px);'
        'grid-template-rows:repeat(3,54px);gap:6px;justify-content:center;'
        'margin:4px 0 6px">' + "".join(slots) + "</div>"
    )


def _camera_guide_html(face: str) -> str:
    """Return a square framing panel showing the top colour and a 3x3 grid."""
    top = config.FACE_GUIDE[face]["above"]
    grid = (
        "repeating-linear-gradient(to right, rgba(255,255,255,.75) 0 2px, "
        "transparent 2px calc(100% / 3)),"
        "repeating-linear-gradient(to bottom, rgba(255,255,255,.75) 0 2px, "
        "transparent 2px calc(100% / 3))"
    )
    return (
        f'<div style="position:relative;width:{GUIDE_SIZE}px;height:{GUIDE_SIZE}px;'
        f'background:rgba(30,30,30,.82);border:2px solid rgba(120,120,120,.55);'
        f'border-radius:8px;overflow:hidden;margin:4px 0 8px">'
        f'<div style="position:absolute;inset:0;background-image:{grid}"></div>'
        f'<div style="position:absolute;top:0;left:0;right:0;height:34px;'
        f'background:{_anchor_hex(top)};color:{_text_on(top)};display:flex;'
        f'align-items:center;justify-content:center;font-size:13px;font-weight:700">'
        f'TOP: {COLOUR_NAME[top].upper()}</div>'
        f'<div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);'
        f'color:rgba(255,255,255,.85);font-size:12px">centre here</div>'
        f"</div>"
    )


def _inject_camera_css() -> None:
    """Make the browser camera preview square and overlay a 3x3 grid.

    Streamlit owns the widget markup, so these selectors are best effort. The
    static guide from `_camera_guide_html` remains if a selector changes.
    """
    st.markdown(
        "<style>"
        f"[data-testid='stCameraInput']{{position:relative;width:{GUIDE_SIZE}px;}}"
        "[data-testid='stCameraInput'] video,"
        "[data-testid='stCameraInput'] img{"
        f"width:{GUIDE_SIZE}px!important;height:{GUIDE_SIZE}px!important;object-fit:cover;}}"
        "[data-testid='stCameraInput']::before{content:'';position:absolute;"
        "left:0;top:2.4rem;"
        f"width:{GUIDE_SIZE}px;height:{GUIDE_SIZE}px;"
        "pointer-events:none;z-index:2;background-image:"
        "repeating-linear-gradient(to right,rgba(255,255,255,.7) 0 2px,"
        "transparent 2px calc(100% / 3)),"
        "repeating-linear-gradient(to bottom,rgba(255,255,255,.7) 0 2px,"
        "transparent 2px calc(100% / 3));}"
        "</style>",
        unsafe_allow_html=True,
    )


def _previous_face(faces: dict[str, FaceCapture | None], active: str) -> str | None:
    accepted = [
        face
        for face in config.FACES
        if face != active
        and (capture := faces.get(face)) is not None
        and capture.ok
    ]
    return accepted[-1] if accepted else None


def _banner_html(faces: dict[str, FaceCapture | None], active: str) -> str:
    previous = _previous_face(faces, active)
    top_colour = COLOUR_NAME[config.FACE_GUIDE[active]["above"]]
    if previous is None:
        left = '<div style="font-size:11px;opacity:.7;width:56px">start</div>'
        hint = (
            f"Start with the {COLOUR_NAME['U']} centre facing the camera "
            f"and {top_colour} at the top"
        )
    else:
        left = _face_cell(faces.get(previous), previous, THUMB)
        hint = (
            f"Turn the cube so the {COLOUR_NAME[active]} centre points at the camera; "
            f"keep {top_colour} at the top"
        )
    right = _face_cell(None, active, THUMB, active=True)
    return (
        '<div style="display:flex;align-items:center;gap:10px;padding:8px 10px;'
        'border:1px solid rgba(120,120,120,.35);border-radius:8px;margin:6px 0 10px">'
        f"{left}<div style=\"font-size:24px;line-height:1;color:{ACCENT}\">&#8594;</div>"
        f"{right}<div style=\"font-size:13px\">{hint}</div></div>"
    )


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


def _redo_row(faces: dict[str, FaceCapture | None], source: str) -> None:
    columns = st.columns(len(config.FACES))
    for column, face in zip(columns, config.FACES, strict=True):
        capture = faces.get(face)
        with column:
            if st.button(
                face,
                key=f"{source}_redo_{face}",
                disabled=capture is None,
                help=f"Retake the {COLOUR_NAME[face]} face",
            ):
                _clear_face(face)
                st.rerun()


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
                    error=(
                        f"centre read as {centres[face]}, expected {face}; "
                        "retake this face"
                    ),
                )
        return {"error": "Centre check failed on " + ", ".join(wrong) + "."}

    problems = validate_state(state)
    if problems:
        return {"error": "Inconsistent state: " + "; ".join(problems) + "."}

    try:
        moves = validate_and_solve(state)
    except StateError as exc:
        return {"error": f"Not a solvable cube: {exc}."}

    if not verify_solution(state, moves):
        return {"error": "Internal solver check failed. No solution shown."}

    return {"state": state, "moves": moves, "move_count": len(moves.split())}


def _render_step(source: str, active: str) -> None:
    faces: dict[str, FaceCapture | None] = st.session_state.faces
    accepted = _accepted_count(faces)
    st.progress(
        accepted / len(config.FACES),
        text=f"{accepted} of {len(config.FACES)} faces accepted",
    )
    st.markdown(_net_html(faces, active), unsafe_allow_html=True)
    _redo_row(faces, source)

    colour = COLOUR_NAME[active]
    guide = config.FACE_GUIDE[active]
    step = config.FACES.index(active) + 1
    st.markdown(f"#### Step {step} of {len(config.FACES)} · {colour} face ({active})")
    st.caption(f"Top of the frame: {COLOUR_NAME[guide['above']].upper()}")

    st.markdown(_orientation_html(active), unsafe_allow_html=True)
    st.caption(
        f"Centre above: {COLOUR_NAME[guide['above']]} · "
        f"right: {COLOUR_NAME[guide['right']]} · "
        f"below: {COLOUR_NAME[guide['below']]} · "
        f"left: {COLOUR_NAME[guide['left']]}"
    )
    st.markdown(_banner_html(faces, active), unsafe_allow_html=True)

    key = f"{source}_{active}_{st.session_state.attempt[active]}"
    if source == "camera":
        st.markdown(_camera_guide_html(active), unsafe_allow_html=True)
        uploaded = st.camera_input(f"Capture the {colour} face", key=key)
    else:
        uploaded = st.file_uploader(
            f"Upload the {colour} face", type=("jpg", "jpeg", "png"), key=key
        )

    if uploaded is not None:
        data = uploaded.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        current = faces.get(active)
        if current is None or current.digest != digest:
            faces[active] = capture_face(data, active)
            st.session_state.result = None
            st.rerun()

    capture = faces.get(active)
    if capture is not None and not capture.ok:
        if capture.image is not None:
            st.image(
                np.ascontiguousarray(capture.image[:, :, ::-1]),
                caption="Rejected capture",
                width=260,
            )
        st.error(capture.error or "capture rejected")
        st.caption(
            f"Area {capture.area_fraction:.0%} · "
            f"edge ratio {capture.edge_ratio:.2f} · "
            f"centre {capture.detected_colour or 'unknown'}"
        )

    st.divider()
    if st.button("Reset all", key=f"{source}_reset"):
        _reset_all()
        st.rerun()


def _render_solution() -> None:
    faces: dict[str, FaceCapture | None] = st.session_state.faces
    st.markdown(_net_html(faces, None), unsafe_allow_html=True)

    if st.session_state.result is None:
        if st.button("Solve cube", type="primary", key="solve"):
            state = assemble_state(faces)
            st.session_state.result = _solve(state, faces)
            st.rerun()
        return

    result = st.session_state.result
    if "error" in result:
        st.error(result["error"])
        st.caption("Retake the face that was read wrong, or start over.")
        _redo_row(faces, "solution")
        if st.button("Start over", key="solution_reset"):
            _reset_all()
            st.rerun()
        return

    st.success("Solution verified against the detected state.")
    st.caption("Detected state, URFDLB order")
    st.code(result["state"], language=None)
    st.caption(f"{result['move_count']} moves")
    st.code(result["moves"], language=None)
    if st.button("New cube", key="solution_new"):
        _reset_all()
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="Cube Solver", page_icon="🧩", layout="centered")
    _inject_camera_css()
    _init_state()
    st.title("Cube Solver")
    st.caption("Capture one face at a time. The app checks each frame before moving on.")

    faces: dict[str, FaceCapture | None] = st.session_state.faces
    active = _active_face(faces)
    if active is None:
        _render_solution()
        return

    camera_tab, upload_tab = st.tabs(["Camera", "Upload photos"])
    with camera_tab:
        _render_step("camera", active)
    with upload_tab:
        _render_step("upload", active)


if __name__ == "__main__":
    main()
