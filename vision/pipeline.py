"""Load cube photos, find the face, sample stickers, assemble a string."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from vision import config

# Photo loading
def load_image(path: Path) -> np.ndarray:
    if path is None or not path.exists():
        raise FileNotFoundError(f"Image file not found: {path}")
    return cv2.imread(str(path))


# Geometry
def to_lab_float(bgr: np.ndarray) -> np.ndarray:
    """Convert a BGR image into CIE-Lab image then extarct float32 array."""
    bgr = bgr.astype(np.float32) / 255.0
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    return lab

def background_colour(lab: np.ndarray) -> np.ndarray:
    """Return the average colour of the background."""
    h, w, _ = lab.shape
    border = int(config.BORDER_FRAC * min(h, w))
    mask = np.ones((h, w), dtype=np.uint8)
    mask[border:h-border, border:w-border] = 0
    border_lab = lab[mask == 1]
    return np.median(border_lab, axis=0)
def face_mask(lab: np.ndarray, background: np.ndarray) -> np.ndarray:
    """Return a mask of the face region, excluding the background."""
    dist = np.linalg.norm(lab - background, axis=2)
    mask = (dist > config.BG_DIST_THRESHOLD).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (31, 31))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    return mask
def largest_contour(mask: np.ndarray) -> np.ndarray | None: 
    """Return the largest contour in the mask, or None if no contours found."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    return max(contours, key=cv2.contourArea)
def quad_from_contour(contour: np.ndarray) -> np.ndarray: 
    """Approximate the contour with a quadrilateral and its corners."""
    hull = cv2.convexHull(contour)
    peri = cv2.arcLength(hull, True)

    corners = None
    for epsilon in np.linspace(0.01, 0.1, 20):
        approx = cv2.approxPolyDP(hull, epsilon * peri, True)
        if len(approx) == 4:
            corners = approx
            break
    if corners is None:
        raise ValueError("Could not find a quadrilateral in the contour.")
    return corners.reshape(4, 2)
def order_quad(points: np.ndarray) -> np.ndarray: 
    """Order the quadrilateral points in the order: top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype="float32")
    s = points.sum(axis=1)
    rect[0] = points[np.argmin(s)]  # top-left
    rect[2] = points[np.argmax(s)]  # bottom-right
    diff = np.diff(points, axis=1)
    rect[1] = points[np.argmin(diff)]  # top-right
    rect[3] = points[np.argmax(diff)]  # bottom-left
    return rect
def detect_face(image: np.ndarray) -> np.ndarray | None: 
    """Detect the face of the cube in the image and return its quadrilateral corners."""
    lab = to_lab_float(image)
    background = background_colour(lab)
    mask = face_mask(lab, background)
    contour = largest_contour(mask)
    if contour is None:
        return None
    quad = quad_from_contour(contour)
    ordered_quad = order_quad(quad)
    return ordered_quad
def warp_face(image: np.ndarray, quad: np.ndarray) -> np.ndarray: 
    """Warp the detected face quadrilateral to a square image"""
    size = config.WARP_PX
    source = quad.astype(np.float32)
    target = np.array([[0, 0], [size - 1, 0], [size - 1, size - 1], [0, size - 1]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(source, target)
    warped = cv2.warpPerspective(image, matrix, (size, size))
    return warped

# Sampling
def sample_face(face: np.ndarray) -> list[dict[str, object]]:...
    
# Assembly
def assemble(stickers: list[dict[str, object]]) -> str: ...

if __name__ == "__main__":
   pass