"""Load cube photos, find the face, sample stickers, assemble a string."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from vision import config, classify


@dataclass(frozen=True)
class DetectorOptions:
    """Detection switches. The defaults are the shipped behaviour.

    The ablation turns stages off with neutral values instead of branching: a
    zero chroma limit disables the shadow rule, and a corner cosine of 1.0
    disables the corner gate.
    """

    shadow_l_delta: float = config.SHADOW_L_DELTA
    shadow_chroma_max: float = config.SHADOW_CHROMA_MAX
    max_corner_cos: float = config.MAX_CORNER_COS
    allow_square_fallback: bool = True


DEFAULT_OPTIONS: DetectorOptions = DetectorOptions()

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
def face_mask(
    lab: np.ndarray,
    background: np.ndarray,
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> np.ndarray:
    """Build a foreground mask from chroma-weighted Lab distance."""
    h, w = lab.shape[:2]
    diff = lab - background
    weighted_dist = np.sqrt(
        (0.6 * diff[:, :, 0]) ** 2
        + (1.2 * diff[:, :, 1]) ** 2
        + (1.2 * diff[:, :, 2]) ** 2
    )
    fg = weighted_dist > config.BG_DIST_THRESHOLD

    chroma_diff = np.sqrt(diff[:, :, 1] ** 2 + diff[:, :, 2] ** 2)
    shadow = (diff[:, :, 0] < -options.shadow_l_delta) & (
        chroma_diff < options.shadow_chroma_max
    )
    fg = fg & ~shadow

    mask = fg.astype(np.uint8) * 255
    k = max(15, int(0.03 * min(h, w)) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    return mask


def largest_contour(mask: np.ndarray) -> np.ndarray | None: 
    """Return the largest contour in the mask, or None if no contours found."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    return max(contours, key=cv2.contourArea)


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
    """Return (area_fraction, shortest_to_longest_edge_ratio)."""
    points = order_quad(np.asarray(quad, dtype=np.float32).reshape(4, 2))
    height, width = image_shape[0], image_shape[1]
    area_fraction = float(cv2.contourArea(points)) / float(height * width)
    edges = [
        float(np.linalg.norm(points[(index + 1) % 4] - points[index]))
        for index in range(4)
    ]
    longest = max(edges)
    edge_ratio = min(edges) / longest if longest > 0.0 else 0.0
    return area_fraction, edge_ratio


def is_acceptable_quality(
    area_fraction: float,
    edge_ratio: float,
    corner_cos: float,
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> bool:
    """True when the quad is reasonably sized, square, and has right-angled corners."""
    return (
        config.MIN_QUAD_AREA_FRAC <= area_fraction <= config.MAX_QUAD_AREA_FRAC
        and edge_ratio >= config.MIN_EDGE_RATIO
        and corner_cos <= options.max_corner_cos
    )


def max_corner_cos(quad: np.ndarray) -> float:
    """Return the worst |cos| of the four corner angles (0 is a right angle)."""
    points = order_quad(np.asarray(quad, dtype=np.float32).reshape(4, 2))
    worst = 0.0
    for index in range(4):
        previous = points[(index - 1) % 4]
        corner = points[index]
        following = points[(index + 1) % 4]
        first = previous - corner
        second = following - corner
        first_len = float(np.linalg.norm(first))
        second_len = float(np.linalg.norm(second))
        if first_len <= 0.0 or second_len <= 0.0:
            return 1.0
        cosine = abs(float(np.dot(first, second)) / (first_len * second_len))
        worst = max(worst, cosine)
    return worst


def is_hull_roughly_square(hull: np.ndarray) -> bool:
    """True when the convex hull fills a roughly square minimum-area box."""
    hull_area = float(cv2.contourArea(hull))
    if hull_area <= 0.0:
        return False

    (_, _), (rect_w, rect_h), _ = cv2.minAreaRect(hull)
    rect_area = float(rect_w * rect_h)
    longest_side = max(float(rect_w), float(rect_h))
    shortest_side = min(float(rect_w), float(rect_h))
    if rect_area <= 0.0 or longest_side <= 0.0:
        return False

    rectangularity = hull_area / rect_area
    side_ratio = shortest_side / longest_side
    return (
        rectangularity >= config.MIN_HULL_RECTANGULARITY
        and side_ratio >= config.MIN_HULL_SIDE_RATIO
    )


def quad_from_contour(
    contour: np.ndarray,
    image_shape: tuple[int, ...],
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> np.ndarray | None: 
    """Fit a square-ish quad to the contour, rejecting non-square hulls."""
    hull = cv2.convexHull(contour)
    if not is_hull_roughly_square(hull):
        return None

    peri = cv2.arcLength(hull, True)
    if peri <= 0.0:
        return None

    for epsilon in np.linspace(0.01, 0.1, 20):
        approx = cv2.approxPolyDP(hull, epsilon * peri, True)
        if len(approx) == 4:
            candidate = order_quad(approx.reshape(4, 2))
            area_frac, edge_ratio = quad_quality(candidate, image_shape)
            if is_acceptable_quality(
                area_frac, edge_ratio, max_corner_cos(candidate), options
            ):
                return candidate

    box = order_quad(cv2.boxPoints(cv2.minAreaRect(hull)))
    area_frac, edge_ratio = quad_quality(box, image_shape)
    if is_acceptable_quality(area_frac, edge_ratio, max_corner_cos(box), options):
        return box

    return None


def square_from_contour(
    contour: np.ndarray,
    image_shape: tuple[int, ...],
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> np.ndarray | None:
    """Force the contour's minimum-area box into a true square at the same place."""
    hull = cv2.convexHull(contour)
    (centre_x, centre_y), (rect_w, rect_h), angle = cv2.minAreaRect(hull)
    side = max(float(rect_w), float(rect_h))
    if side <= 0.0:
        return None

    height, width = image_shape[0], image_shape[1]
    side = min(side, float(np.sqrt(config.MAX_QUAD_AREA_FRAC * height * width)))

    square = cv2.boxPoints(((centre_x, centre_y), (side, side), angle))
    quad = order_quad(np.asarray(square, dtype=np.float32))
    area_frac, edge_ratio = quad_quality(quad, image_shape)
    if is_acceptable_quality(area_frac, edge_ratio, max_corner_cos(quad), options):
        return quad

    return None


def detect_face_with_stage(
    image: np.ndarray,
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> tuple[np.ndarray, str]:
    """Detect the cube face and return (ordered_quad, stage_name)."""
    lab = to_lab_float(image)
    background = background_colour(lab)

    contour = largest_contour(face_mask(lab, background, options))
    if contour is not None:
        quad = quad_from_contour(contour, image.shape, options)
        if quad is not None:
            return order_quad(quad), "color"

        if options.allow_square_fallback:
            squared = square_from_contour(contour, image.shape, options)
            if squared is not None:
                return squared, "color+squared"

    raise ValueError("no cube face found")


def detect_face(
    image: np.ndarray,
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> np.ndarray:
    """Detect the cube face in the image and return its ordered quadrilateral corners."""
    quad, _ = detect_face_with_stage(image, options)
    return quad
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

def sample_state(
    state: str,
    stages_out: dict[str, str] | None = None,
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> tuple[dict[str, list[np.ndarray]], dict[str, np.ndarray]]:
    """Sample all 6 faces of a cube state and return (face_stickers, centre_palette)."""
    state_dir = config.RAW_DIR / state
    if not state_dir.exists():
        raise FileNotFoundError(f"State directory not found: {state_dir}")

    face_stickers: dict[str, list[np.ndarray]] = {}
    centre_palette: dict[str, np.ndarray] = {}

    for face in config.FACES:
        photo_path = state_dir / config.PHOTO_NAME[face]
        image = load_image(photo_path)
        quad, stage = detect_face_with_stage(image, options)
        if stages_out is not None:
            stages_out[face] = stage

        warped_face = warp_face(image, quad)
        stickers = sample_face(warped_face)
        face_stickers[face] = stickers

        centre_palette[face] = get_centre_stickers(stickers)

    return face_stickers, centre_palette


def sample_state_partial(
    state: str,
    options: DetectorOptions = DEFAULT_OPTIONS,
) -> tuple[
    dict[str, list[np.ndarray]],
    dict[str, np.ndarray],
    dict[str, str],
    list[str],
]:
    """Sample every face that can be detected.

    Returns (face_stickers, centre_palette, stages, failed_faces). A face in
    ``failed_faces`` is absent from the other three, so the caller scores it as
    zero instead of dropping it from the denominator.
    """
    state_dir = config.RAW_DIR / state
    if not state_dir.exists():
        raise FileNotFoundError(f"State directory not found: {state_dir}")

    face_stickers: dict[str, list[np.ndarray]] = {}
    centre_palette: dict[str, np.ndarray] = {}
    stages: dict[str, str] = {}
    failed_faces: list[str] = []

    for face in config.FACES:
        image = load_image(state_dir / config.PHOTO_NAME[face])
        try:
            quad, stage = detect_face_with_stage(image, options)
        except ValueError:
            failed_faces.append(face)
            continue

        stages[face] = stage
        stickers = sample_face(warp_face(image, quad))
        face_stickers[face] = stickers
        centre_palette[face] = get_centre_stickers(stickers)

    return face_stickers, centre_palette, stages, failed_faces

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