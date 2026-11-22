"""OpenCV drawing helpers for the vision pipeline."""

from __future__ import annotations

import cv2
import numpy as np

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


def bgr_centre_sticker(centre_lab: np.ndarray) -> np.ndarray:
    """Return a 300x300 BGR image of the centre sticker Lab color."""
    bgr = lab_to_bgr_uint8(centre_lab)
    return np.full((300, 300, 3), bgr, dtype=np.uint8)
