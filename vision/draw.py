"""OpenCV drawing helpers for the vision pipeline."""

from __future__ import annotations

import cv2
import numpy as np

from cube_solver.config import COLOUR_NAME
from vision import config


# Overlays
def draw_quad(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Return a copy with the quad drawn as a closed line."""
    overlay = image.copy()
    cv2.polylines(overlay, [quad.astype(np.int32)], isClosed=True, color=(0, 255, 0), thickness=10)
    return overlay
def draw_grid(face: np.ndarray) -> np.ndarray:
    """Return a copy with the grid drawn on the face."""
    overlay = face.copy()
    h, w = overlay.shape[:2]
    for i in range(1, config.GRID):
        y = int(i * h / config.GRID)
        x = int(i * w / config.GRID)
        cv2.line(overlay, (0, y), (w, y), color=(0, 255, 0), thickness=5)
        cv2.line(overlay, (x, 0), (x, h), color=(0, 255, 0), thickness=5)
    return overlay

# Display
def show(image: np.ndarray, title: str, max_side: int = 900) -> None: 
    """Show an image in a window, resizing if necessary."""
    h, w = image.shape[:2]
    scale = min(max_side / h, max_side / w, 1.0)
    if scale < 1.0:
        image = cv2.resize(image, (int(w * scale), int(h * scale)))
    cv2.imshow(title, image)

def lab_to_bgr_uint8(lab: np.ndarray) -> np.ndarray:
    """Convert a single float32 CIE-Lab vector (3,) to a uint8 BGR vector (3,)."""
    bgr_float = cv2.cvtColor(lab.reshape(1, 1, 3), cv2.COLOR_LAB2BGR)
    return np.clip(bgr_float * 255.0, 0, 255).astype(np.uint8).reshape(3)


def contact_sheet(stickers: list[np.ndarray]) -> np.ndarray:
    """Return the sampled Lab colors rendered as a BGR contact sheet image."""
    cell_size = 100
    sheet = np.zeros((cell_size * config.GRID, cell_size * config.GRID, 3), dtype=np.uint8)
    for idx, lab in enumerate(stickers):
        row, col = divmod(idx, config.GRID)
        bgr = lab_to_bgr_uint8(lab)
        sheet[row * cell_size : (row + 1) * cell_size, col * cell_size : (col + 1) * cell_size] = bgr
    return sheet


def labels_image(labels: str, *, cell_size: int = 24, gap: int = 2) -> np.ndarray:
    """Return nine classified labels as solid BGR swatches, row-major.

    Use this to show what the classifier decided, not what the camera saw.
    ``gap`` draws a dark divider between cells so runs of one colour keep
    their 3x3 shape.
    """
    expected = config.GRID * config.GRID
    if len(labels) != expected:
        raise ValueError(f"expected {expected} labels, got {len(labels)}")
    if cell_size <= gap:
        raise ValueError("cell_size must be larger than gap")
    size = cell_size * config.GRID
    image = np.zeros((size, size, 3), dtype=np.uint8)
    for index, label in enumerate(labels):
        if label not in COLOUR_NAME:
            raise ValueError(f"unknown face label: {label!r}")
        row, column = divmod(index, config.GRID)
        bgr = np.array(config.COLOUR_ANCHOR_RGB[COLOUR_NAME[label]][::-1], dtype=np.uint8)
        image[
            row * cell_size : (row + 1) * cell_size,
            column * cell_size : (column + 1) * cell_size,
        ] = bgr
    if gap > 0:
        for boundary in range(1, config.GRID):
            start = boundary * cell_size - gap // 2
            image[start : start + gap, :] = 0
            image[:, start : start + gap] = 0
    return image


def bgr_centre_sticker(centre_lab: np.ndarray) -> np.ndarray:
    """Return a 300x300 BGR image of the centre sticker Lab color."""
    bgr = lab_to_bgr_uint8(centre_lab)
    return np.full((300, 300, 3), bgr, dtype=np.uint8)
