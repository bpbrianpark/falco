"""
robot_simulator.py — Walk-the-lot script

Usage:
    # Laptop webcam (default):
    python robot_simulator.py A-1042

    # Virtual camera device (Camo, Continuity Camera) — pass the index number:
    python robot_simulator.py A-1042 1

    # MJPEG stream URL (Android IP Webcam):
    python robot_simulator.py A-1042 http://192.168.1.5:8080/video

    # Custom countdown (default is 5 seconds):
    python robot_simulator.py A-1042 1 3

In production, the robot stops at each slot, reads an ArUco marker for the
vehicle ID, and auto-triggers the capture. Every line of upload code stays the same.
"""

import sys
import time

import cv2
import httpx

SERVER    = "http://localhost:8000"
VEHICLE_ID = sys.argv[1] if len(sys.argv) > 1 else "A-0001"

# Accept either a camera index (int) or a stream URL (str).
_raw = sys.argv[2] if len(sys.argv) > 2 else 0
try:
    STREAM_URL = int(_raw)
except (ValueError, TypeError):
    STREAM_URL = _raw

COUNTDOWN = int(sys.argv[3]) if len(sys.argv) > 3 else 5

# Two angles — front and side. Rear removed to save credits and time.
ANGLES = ["front_left", "side"]

cap = cv2.VideoCapture(STREAM_URL)

if not cap.isOpened():
    print(f"ERROR: Could not open camera/stream: {STREAM_URL}")
    sys.exit(1)

print("=" * 55)
print(" AVCRS Robot Simulator")
print("=" * 55)
print(f"  Vehicle  : {VEHICLE_ID}")
print(f"  Stream   : {STREAM_URL}")
print(f"  Server   : {SERVER}")
print(f"  Angles   : {', '.join(ANGLES)}")
print(f"  Countdown: {COUNTDOWN}s per angle")
print("=" * 55)
print()

results_summary = []

for angle in ANGLES:
    print(f"  ── [{angle}] ──────────────────────────────")
    print(f"     Point camera at vehicle now.")

    for i in range(COUNTDOWN, 0, -1):
        print(f"     Capturing in {i}...", end="\r", flush=True)
        time.sleep(1)

    # Drain any buffered frames and grab a fresh one
    for _ in range(3):
        cap.grab()
    ret, frame = cap.read()

    if not ret:
        print(f"\n  ✗ Camera error — skipping {angle}      ")
        results_summary.append((angle, "CAMERA_ERROR"))
        print()
        continue

    print(f"     Captured!                     ")

    _, img_bytes = cv2.imencode(".jpg", frame)

    try:
        response = httpx.post(
            f"{SERVER}/ingest/frame",
            data={"vehicle_id": VEHICLE_ID, "angle": angle},
            files={"file": ("frame.jpg", img_bytes.tobytes(), "image/jpeg")},
            timeout=30.0,
        )
        result   = response.json()
        quality  = result.get("quality", "?")
        queued   = result.get("queued", False)
        frame_id = result.get("frame_id", "?")
        status   = "queued for AI" if queued else f"rejected ({quality})"
        print(f"  ✓  {frame_id} → {status}")
        results_summary.append((angle, quality))
    except Exception as e:
        print(f"  ✗  Upload failed: {e}")
        results_summary.append((angle, "UPLOAD_ERROR"))

    print()

cap.release()

print("─" * 55)
print("  Session summary")
print("─" * 55)
for angle, status in results_summary:
    icon = "✓" if status == "PASS" else "✗"
    print(f"  {icon}  {angle:<15} {status}")
print()
print(f"  Dashboard → http://localhost:5173")
print()
