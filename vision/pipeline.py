"""Load cube photos, find the face, sample stickers, assemble a string."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from vision import config, classify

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
    diff = lab - background

    #weighted distance: resists dim lighting (L*) \
    weighted_dist = np.sqrt(
        (0.4 * diff[:, :, 0]) ** 2
        + (1.5 * diff[:, :, 1]) ** 2
        + (1.5 * diff[:, :, 2]) ** 2
    )
    mask = (weighted_dist > config.BG_DIST_THRESHOLD).astype(np.uint8) * 255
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

    for epsilon in np.linspace(0.01, 0.1, 20):
        approx = cv2.approxPolyDP(hull, epsilon * peri, True)
        if len(approx) == 4:
            return approx.reshape(4, 2)
    return None
   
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
def quad_quality(quad: np.ndarray, image_shape: tuple[int, ...]) -> tuple[float, float]:
    """Return the quad area fraction and its shortest-to-longest edge ratio."""
    points = np.asarray(quad, dtype=np.float32).reshape(4, 2)
    height, width = image_shape[0], image_shape[1]
    area_fraction = float(cv2.contourArea(points)) / float(height * width)
    edges = [
        float(np.linalg.norm(points[(index + 1) % 4] - points[index]))
        for index in range(4)
    ]
    longest = max(edges)
    edge_ratio = min(edges) / longest if longest > 0.0 else 0.0
    return area_fraction, edge_ratio


def is_acceptable_quality(area_fraction: float, edge_ratio: float) -> bool:
    """True when a quad is large enough and square enough to sample."""
    return (
        area_fraction >= config.MIN_QUAD_AREA_FRAC
        and edge_ratio >= config.MIN_QUAD_EDGE_RATIO
    )


def detect_face(image: np.ndarray) -> np.ndarray | None: 
    """Detect the face of the cube in the image and return its quadrilateral corners."""
    lab = to_lab_float(image)
    background = background_colour(lab)
    mask = face_mask(lab, background)
    contour = largest_contour(mask)
    if contour is None:
        return None
    quad = quad_from_contour(contour)
    if quad is None:
        return None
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
def sample_face(face: np.ndarray) -> list[np.ndarray]:
    """Sample all the face stickers and return a list of sticker data in order """
    h, w = face.shape[:2]
    stickers = []
    #Split the face into a grid of stickers
    cell_size = config.WARP_PX // config.GRID
    for row in range(config.GRID):
        for col in range(config.GRID):
            x = row * cell_size
            y = col * cell_size
            cell = face[x:x + cell_size, y:y + cell_size]
            # Compute the medan colorof the centre region of the cell
            centre = int(config.CELL_CENTRE_FRAC * cell_size)
            margin = (cell_size - centre) // 2
            centre_region = cell[margin:margin + centre, margin:margin + centre]
            median_color = np.median(centre_region.reshape(-1, 3), axis=0)
            lab_color = to_lab_float(median_color.reshape(1, 1, 3)).reshape(3)
            stickers.append(lab_color)
    return stickers

#Get the centre stciker of each face
def get_centre_stickers(stickers: list[np.ndarray]) -> np.ndarray:
    """Return centre stickers lab color for a face."""
    return stickers[4]

def sample_state(state: str) -> tuple[dict[str, list[np.ndarray]], dict[str, np.ndarray]]:
    """Sample all 6 faces of a cube state and return (face_stickers, centre_palette)."""
    state_dir = config.RAW_DIR / state
    if not state_dir.exists():
        raise FileNotFoundError(f"State directory not found: {state_dir}")

    face_stickers: dict[str, list[np.ndarray]] = {}
    centre_palette: dict[str, np.ndarray] = {}

    for face in config.FACES:
        photo_path = state_dir / config.PHOTO_NAME[face]
        image = load_image(photo_path)
        quad = detect_face(image)
        if quad is None:
            raise ValueError(f"Face not detected in {photo_path}")

        warped_face = warp_face(image, quad)
        stickers = sample_face(warped_face)
        face_stickers[face] = stickers

        centre_palette[face] = get_centre_stickers(stickers)

    return face_stickers, centre_palette
    

# Assembly
def assemble(all_stickers: dict[str, list[np.ndarray]], palette: dict[str, np.ndarray], classify_method: str = "anchors") -> str: 
    """Assemble the predicted cube state string."""
    state_str = ""
    #Flatten the sticker into a single list in Kociemba order: U, R, F, D, L, B
    stickers = [sticker for face in config.FACES for sticker in all_stickers[face]]
    #Classify the stickers using the specified method
    if classify_method == "anchors":
        labels = classify.classify_anchors(stickers, palette)
    elif classify_method == "kmeans":
        labels = classify.classify_kmeans(stickers, palette)
    elif classify_method == "hungarian":
        labels = classify.classify_hungarian(stickers, palette)
    else:
        raise ValueError(f"Unknown classification method: {classify_method}")
    state_str = "".join(labels)
    return state_str


if __name__ == "__main__":
   pass