import cv2
import numpy as np


def quality_gate(frame: np.ndarray) -> tuple[bool, str]:
    """
    Validates a frame before passing it to the ML pipeline.

    Returns (passed: bool, reason_code: str).
    Reason codes: PASS | TOO_DARK | BLURRY | LOW_RESOLUTION
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    if gray.mean() < 40:
        return False, "TOO_DARK"

    if cv2.Laplacian(gray, cv2.CV_64F).var() < 50:
        return False, "BLURRY"

    h, w = frame.shape[:2]
    if w < 640 or h < 480:
        return False, "LOW_RESOLUTION"

    return True, "PASS"
