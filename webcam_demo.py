"""Capture six cube faces from a local webcam."""

from __future__ import annotations

import cv2


def main() -> int:
    capture = cv2.VideoCapture(0)
    if not capture.isOpened():
        print("No camera found")
        return 1
    capture.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
