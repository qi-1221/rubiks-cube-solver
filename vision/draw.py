"""OpenCV drawing helpers for the vision pipeline."""

from __future__ import annotations

import cv2
import numpy as np

from vision import config


# Overlays
def draw_quad(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Return a copy with the quad drawn as a closed line."""
    overlay = image.copy()
    cv2.polylines(overlay, [quad.astype(np.int32)], isClosed=True, color=(0, 255, 0), thickness=5)
    return overlay
def draw_grid(face: np.ndarray) -> np.ndarray:
    """Return a copy with the grid drawn on the face."""
    overlay = face.copy()
    h, w = overlay.shape[:2]
    for i in range(1, config.GRID):
        y = int(i * h / config.GRID)
        x = int(i * w / config.GRID)
        cv2.line(overlay, (0, y), (w, y), color=(0, 255, 0), thickness=1)
        cv2.line(overlay, (x, 0), (x, h), color=(0, 255, 0), thickness=1)
    return overlay



# Display
def show(image: np.ndarray, title: str, max_side: int = 900) -> None: 
    """Show an image in a window, resizing if necessary."""
    h, w = image.shape[:2]
    scale = min(max_side / h, max_side / w, 1.0)
    if scale < 1.0:
        image = cv2.resize(image, (int(w * scale), int(h * scale)))
    cv2.imshow(title, image)
def contact_sheet(images: list[np.ndarray]) -> np.ndarray:...
