"""
patrol.py  —  Continuous lot inspection patrol

Simulates a robot walking through a vehicle lot.
The camera stays open the whole time — move LEGO cars in front of it
between captures. No phone interaction needed.

Usage:
    python patrol.py              # laptop webcam
    python patrol.py 1            # camera index 1  (Continuity Camera / Camo)
    python patrol.py 1 8          # index 1, 8-second countdown per angle

Press Ctrl+C to stop.
"""

import itertools
import sys
import time

import cv2
import httpx

SERVER    = "http://localhost:8000"
ANGLES    = ["right_side", "front", "left_side"]

_raw = sys.argv[1] if len(sys.argv) > 1 else 0
try:
    SOURCE = int(_raw)
except (ValueError, TypeError):
    SOURCE = _raw

COUNTDOWN = int(sys.argv[2]) if len(sys.argv) > 2 else 5


def draw_hud(frame, lines):
    """Burn a translucent status bar onto the frame."""
    h, w = frame.shape[:2]
    bar_h = 46 * len(lines) + 16
    roi = frame[:bar_h, :w]
    dark = roi.copy()
    dark[:] = (0, 0, 0)
    cv2.addWeighted(dark, 0.55, roi, 0.45, 0, roi)
    for i, (text, color) in enumerate(lines):
        cv2.putText(frame, text, (14, 36 + i * 42),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.82, color, 2, cv2.LINE_AA)


def post_batch(vehicle_id, angle_frames):
    """POST all frames for one vehicle together as a batch."""
    files = [
        ("files", (f"{angle}.jpg", img_bytes, "image/jpeg"))
        for angle, img_bytes in angle_frames
    ]
    try:
        r = httpx.post(
            f"{SERVER}/ingest/batch",
            data={"vehicle_id": vehicle_id, "angles": ",".join(a for a, _ in angle_frames)},
            files=files,
            timeout=60.0,
        )
        d = r.json()
        return d.get("quality", "?"), d.get("queued", False)
    except Exception as e:
        return "UPLOAD_ERROR", False


cap = cv2.VideoCapture(SOURCE)
if not cap.isOpened():
    print(f"ERROR: Could not open camera: {SOURCE}")
    sys.exit(1)

print("=" * 52)
print("  FALCO Patrol Mode")
print("=" * 52)
print(f"  Camera   : {SOURCE}")
print(f"  Server   : {SERVER}")
print(f"  Countdown: {COUNTDOWN}s per angle")
print()
print("  Ctrl+C to stop.")
print()

cv2.namedWindow("FALCO Patrol", cv2.WINDOW_NORMAL)
cv2.resizeWindow("FALCO Patrol", 960, 540)

try:
    for vehicle_id in (f"V-{i:03d}" for i in itertools.count(1)):
        print(f"\n{'─' * 52}")
        print(f"  Vehicle: {vehicle_id}")
        print(f"{'─' * 52}")

        captured_frames = []   # (angle, jpeg_bytes)

        for angle in ANGLES:
            print(f"\n  [{angle.upper().replace('_', ' ')}]  Point camera at vehicle.")
            start = time.time()

            while True:
                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.1)
                    continue

                remaining = max(0.0, COUNTDOWN - (time.time() - start))
                time_color = (80, 140, 255) if remaining > 2 else (60, 210, 255)

                hud = [
                    (f"Vehicle: {vehicle_id}   Angle: {angle.upper().replace('_', ' ')}",
                     (180, 215, 255)),
                    (f"Capturing in {remaining:.1f}s",
                     time_color),
                ]
                display = frame.copy()
                draw_hud(display, hud)
                cv2.imshow("FALCO Patrol", display)
                if cv2.waitKey(30) & 0xFF == ord('q'):
                    raise KeyboardInterrupt

                if remaining <= 0:
                    break

            # Drain buffered frames and grab a fresh one
            for _ in range(3):
                cap.grab()
            ret, frame = cap.read()
            if not ret:
                print(f"  Camera error — skipping {angle}")
                continue

            _, img_bytes = cv2.imencode(".jpg", frame)
            captured_frames.append((angle, img_bytes.tobytes()))
            print(f"  ✓  {angle} captured")

            # Show captured flash
            flash = frame.copy()
            draw_hud(flash, [(f"CAPTURED  {angle.upper().replace('_', ' ')}", (180, 215, 255))])
            cv2.imshow("FALCO Patrol", flash)
            cv2.waitKey(500)

        # All angles captured — send as a batch
        if captured_frames:
            print(f"\n  Sending batch ({len(captured_frames)} frames)...")
            quality, queued = post_batch(vehicle_id, captured_frames)
            status = "Queued for assessment" if queued else f"Rejected ({quality})"
            icon   = "✓" if queued else "✗"
            print(f"  {icon}  {vehicle_id} → {status}")

except KeyboardInterrupt:
    print("\n\n  Patrol stopped.")
finally:
    cap.release()
    cv2.destroyAllWindows()
    print(f"  Dashboard → http://localhost:5173\n")
