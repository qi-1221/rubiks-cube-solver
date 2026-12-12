"""Run the vision pipeline on one cube state."""

from __future__ import annotations

import sys

import cv2

from cube_solver import config as dataset_config
from cube_solver import dataio
from vision import config
from vision.pipeline import load_image, detect_face, sample_state, assemble
from vision.draw import draw_quad, contact_sheet


def main() -> int:
    state = sys.argv[1] if len(sys.argv) > 1 else "s001"
    sample_dir = config.VISION_DIR / state
    sample_dir.mkdir(parents=True, exist_ok=True)

    face_stickers, centre_palette = sample_state(state)
    state_str = assemble(face_stickers, centre_palette, classify_method="hungarian")
    # Save one contact sheet per face
    for face in config.FACES:
        sheet_path = sample_dir / f"{face}_contact.png"
        cv2.imwrite(str(sheet_path), contact_sheet(face_stickers[face]))
        print(f"Contact sheet saved to {sheet_path}")

    # Save the detected quad over each original photo
    for face in config.FACES:
        photo_path = config.RAW_DIR / state / config.PHOTO_NAME[face]
        image = load_image(photo_path)
        quad = detect_face(image)
        if quad is None:
            print(f"[WARN] No face detected in {photo_path}; skipping quad overlay.")
            continue
        overlay_path = sample_dir / f"{face}_quad.png"
        if not cv2.imwrite(str(overlay_path), draw_quad(image, quad)):
            print(f"[WARN] Could not write quad overlay to {overlay_path}")
            continue
        print(f"Quad overlay saved to {overlay_path}")

    #save the state string to a text file
    out_path = sample_dir / "state.txt"
    out_path.write_text(state_str + "\n", encoding="utf-8")
    print(f"State saved to {out_path}")

    rows = dataio.read_rows(dataset_config.LABELS_CSV, dataset_config.LABEL_COLUMNS)
    matches = [row["facelet_string"] for row in rows if row["state_id"] == state]
    if not matches:
        print(f"No ground-truth row found in labels.csv for {state}.")
        return 1

    expected_state = matches[0].strip()
    if state_str == expected_state:
        print(f"[PASS] {state}: 54/54 stickers match ground truth.")
    else:
        correct = sum(got == exp for got, exp in zip(state_str, expected_state))
        mismatches = [
            f"{config.FACES[i // 9]}[{i % 9}]: got {got}, expected {exp}"
            for i, (got, exp) in enumerate(zip(state_str, expected_state))
            if got != exp
        ]
        print(f"[FAIL] {state}: {correct}/54 stickers match.")
        print("Mismatches:", ", ".join(mismatches))
        return 1

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
