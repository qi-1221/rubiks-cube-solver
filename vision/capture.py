"""Turn one captured image into a sampled, quality-checked cube face."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Final

import cv2
import numpy as np

from cube_solver.config import COLOUR_NAME
from vision import config
from vision.pipeline import (
    assemble,
    detect_face_with_stage,
    is_acceptable_quality,
    max_corner_cos,
    quad_quality,
    sample_face,
    to_lab_float,
    warp_face,
)

__all__ = (
    "CaptureError",
    "FaceCapture",
    "assemble_state",
    "capture_face",
    "centre_labels",
    "colour_name",
    "decode_bytes",
)

CLASSIFY_METHOD: Final[str] = "hungarian"


class CaptureError(ValueError):
    """Image bytes that cannot be decoded."""


@dataclass(frozen=True)
class FaceCapture:
    """Result of one capture attempt for a single face."""

    face: str
    digest: str
    ok: bool
    image: np.ndarray | None
    warped: np.ndarray | None
    stickers: list[np.ndarray] | None
    area_fraction: float
    edge_ratio: float
    detected_colour: str | None
    error: str | None


def decode_bytes(data: bytes) -> np.ndarray:
    """Decode encoded image bytes into a BGR array."""
    buffer = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if image is None:
        raise CaptureError("could not decode the image")
    return image


def colour_name(centre_lab: np.ndarray) -> str:
    """Return the anchor colour closest to a sampled Lab sticker."""
    palette = {
        name: to_lab_float(np.array(rgb[::-1], dtype=np.uint8).reshape(1, 1, 3)).reshape(3)
        for name, rgb in config.COLOUR_ANCHOR_RGB.items()
    }
    return min(
        palette,
        key=lambda name: float(np.linalg.norm(centre_lab - palette[name])),
    )


def _reject(
    face: str,
    digest: str,
    error: str,
    *,
    image: np.ndarray | None = None,
    warped: np.ndarray | None = None,
    stickers: list[np.ndarray] | None = None,
    area_fraction: float = 0.0,
    edge_ratio: float = 0.0,
    detected_colour: str | None = None,
) -> FaceCapture:
    return FaceCapture(
        face=face,
        digest=digest,
        ok=False,
        image=image,
        warped=warped,
        stickers=stickers,
        area_fraction=area_fraction,
        edge_ratio=edge_ratio,
        detected_colour=detected_colour,
        error=error,
    )


def capture_face(data: bytes, face: str) -> FaceCapture:
    """Gate one capture and sample nine stickers."""
    digest = hashlib.sha256(data).hexdigest()
    try:
        image = decode_bytes(data)
    except CaptureError as exc:
        return _reject(face, digest, str(exc))

    try:
        quad, _ = detect_face_with_stage(image)
    except ValueError:
        return _reject(
            face,
            digest,
            "no cube face found; fill the frame and use a plain background",
            image=image,
        )

    area_fraction, edge_ratio = quad_quality(quad, image.shape[:2])
    corner_cos = max_corner_cos(quad)
    if not is_acceptable_quality(area_fraction, edge_ratio, corner_cos):
        if area_fraction < config.MIN_QUAD_AREA_FRAC:
            message = (
                f"face too small ({area_fraction:.0%} of the frame); "
                "move the cube closer"
            )
        elif area_fraction > config.MAX_QUAD_AREA_FRAC:
            message = "face fills almost the whole frame; move the cube back"
        elif corner_cos > config.MAX_CORNER_COS:
            angle = math.degrees(math.acos(min(corner_cos, 1.0)))
            message = (
                f"face is skewed (corner {angle:.0f} degrees off a right angle); "
                "square up the cube"
            )
        else:
            message = (
                f"face is too stretched (edge ratio {edge_ratio:.2f}); "
                "square up the cube"
            )
        return _reject(
            face,
            digest,
            message,
            image=image,
            area_fraction=area_fraction,
            edge_ratio=edge_ratio,
        )

    warped = warp_face(image, quad)
    stickers = sample_face(warped)
    detected = colour_name(stickers[4])

    return FaceCapture(
        face=face,
        digest=digest,
        ok=True,
        image=image,
        warped=warped,
        stickers=stickers,
        area_fraction=area_fraction,
        edge_ratio=edge_ratio,
        detected_colour=detected,
        error=None,
    )


def assemble_state(captures: dict[str, FaceCapture | None]) -> str:
    """Assemble the 54-character state from six accepted captures."""
    accepted: dict[str, list[np.ndarray]] = {}
    missing: list[str] = []
    for face in config.FACES:
        capture = captures.get(face)
        if capture is None or not capture.ok or capture.stickers is None:
            missing.append(face)
        else:
            accepted[face] = capture.stickers
    if missing:
        raise ValueError(f"faces not accepted yet: {', '.join(missing)}")

    face_stickers = {face: accepted[face] for face in config.FACES}
    palette = {face: accepted[face][4] for face in config.FACES}
    return assemble(face_stickers, palette, classify_method=CLASSIFY_METHOD)


def centre_labels(state: str) -> dict[str, str]:
    """Return the assembled label of each face centre, keyed by face."""
    return {face: state[index * 9 + 4] for index, face in enumerate(config.FACES)}
