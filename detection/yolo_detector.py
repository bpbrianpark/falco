from pathlib import Path

import numpy as np

WEIGHTS_PATH = Path("detection/weights/lego_damage_v1.pt")

model = None

if WEIGHTS_PATH.exists():
    try:
        from ultralytics import YOLO
        model = YOLO(str(WEIGHTS_PATH))
        print(f"[YOLO] Loaded model from {WEIGHTS_PATH}")
    except Exception as e:
        print(f"[YOLO] WARNING: Could not load model: {e}")
else:
    print(
        f"[YOLO] WARNING: Weights not found at {WEIGHTS_PATH}. "
        "Run training first (see architecture.md §3c). "
        "Using passthrough mode (no detections) until weights are present."
    )


def detect(frame: np.ndarray) -> dict:
    """
    Run YOLO detection on a frame.

    Returns:
        {
            "detections": [{"class": str, "confidence": float, "bbox": [x1,y1,x2,y2]}, ...],
            "annotated_frame": np.ndarray  # frame with bounding boxes drawn
        }

    If model weights are not yet available, returns empty detections and the
    original frame so the rest of the pipeline continues normally.
    """
    if model is None:
        return {"detections": [], "annotated_frame": frame.copy()}

    results = model(frame)[0]
    detections = []
    for box in results.boxes:
        detections.append({
            "class": results.names[int(box.cls)],
            "confidence": float(box.conf),
            "bbox": box.xyxy[0].tolist(),
        })
    annotated = results.plot()
    return {"detections": detections, "annotated_frame": annotated}
