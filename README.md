# FALCO — Fleet Automated Lot Condition Observer

FALCO automates vehicle lot inspections using a roving camera and a computer-vision + LLM pipeline. Each vehicle is photographed from three angles; the images are sent together to GPT-4o for a holistic damage assessment. Flagged vehicles appear on an admin dashboard in real time for a human inspector to confirm, dismiss, or request a re-scan.

```
[Patrol Camera]  →  [FastAPI Backend]  →  [Admin Dashboard]
 3-angle batch        Quality Gate          Live flag alerts
                      YOLOv8 Detection      Annotated photo
                      GPT-4o Assessment     Human decision
                      Flag / Pass
```

---

## Vision

**Demo** — a phone held by hand and moved along a LEGO baseplate, pausing at each LEGO car for a right-side, front, and left-side shot. The `patrol.py` script drives the capture loop automatically; the phone's camera is connected to the Mac via Continuity Camera so no streaming app is needed.

**Production** — the same software running on an autonomous rover (think Roomba form-factor) that patrols a real vehicle lot on a fixed schedule. The key additions needed to get there:

- **Path training.** The rover is manually driven through the lot once to record its route. On subsequent runs it replays that path autonomously — no GPS or mapping required for a bounded, structured environment like a dealership lot.

- **Slot identification.** Each parking slot has a small **ArUco fiducial marker** (a printed QR-like tag, ~$0 cost). The rover's camera reads the marker as it approaches a slot, which gives it the vehicle ID without any manual entry. The same trigger tells it exactly when to stop and capture.

- **Hardware.** A Raspberry Pi with a Camera Module replaces the phone. The patrol script runs on the Pi; the backend runs in the cloud or on a local server. Everything else — the pipeline, the dashboard, the WebSocket alerts — is identical to the demo.

The backend code requires zero changes between demo and production. The only difference is what's on the other end of `POST /ingest/batch`.

---

## Quick-start (no model weights needed)

The pipeline runs without trained YOLO weights — the detector falls back to "no detections" and the LLM still reasons over the raw image.

**Terminal 1 — Backend:**
```bash
pip install -r requirements.txt
# Add OPENAI_API_KEY to .env, then:
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 — Frontend:**
```bash
cd frontend
npm install
npm run dev
# → open http://localhost:5173
```

**Capture via phone:**
```bash
# Find your Mac's local IP:
ipconfig getifaddr en0
# → open http://[your-mac-ip]:8000/capture on your phone
```

**Or capture via terminal:**
```bash
python robot_simulator.py A-1042   # uses laptop webcam
python robot_simulator.py A-1042 1 # uses camera index 1 (e.g. iPhone via Continuity Camera)
```

**Production build** (frontend served by FastAPI at `/`):
```bash
cd frontend && npm run build
uvicorn main:app --host 0.0.0.0 --port 8000
# → open http://localhost:8000
```

---

## Mobile Capture Page (`/capture`)

The phone acts as a **remote trigger** — it does not stream video. When you tap "Capture Now", the server grabs a frame from whatever camera is set as `CAMERA_SOURCE` in `.env`.

```
CAMERA_SOURCE=0   # built-in laptop webcam (default)
CAMERA_SOURCE=1   # Continuity Camera or Camo iPhone app
```

To use your iPhone as the actual camera, connect via **Continuity Camera** (macOS 13 + iOS 16, same Apple ID, WiFi + Bluetooth on) or **Camo** (requires Camo Studio on Mac). Run this to find the camera index:
```bash
python -c "
import cv2
for i in range(5):
    c = cv2.VideoCapture(i)
    if c.isOpened():
        print(f'Camera {i} available')
        c.release()
"
```

---

## File Structure

```
falco/
├── main.py                      # FastAPI app — ingest, WebSocket, background processor
├── robot_simulator.py           # Terminal capture script (webcam or camera index)
├── requirements.txt
├── .env                         # API keys and CAMERA_SOURCE
│
├── frontend/                    # TypeScript React dashboard
│   ├── vite.config.ts           # Proxy: /api /admin /ws → backend :8000
│   └── src/
│       ├── App.tsx              # Root — state, WebSocket, admin/delete actions
│       ├── api.ts               # fetchFlags, fetchReports, postAdminAction, deleteFlag, deleteReport
│       ├── types.ts             # Flag, Report, Stats, etc.
│       ├── index.css            # All styles
│       └── components/
│           ├── TopNav.tsx       # Sticky nav with live WS indicator
│           ├── StatsBar.tsx     # Total / Pending / Confirmed / Dismissed counts
│           ├── FilterBar.tsx    # Status filter tabs
│           ├── FlagCard.tsx     # Flag card with inline actions + delete
│           ├── InspectionCard.tsx  # Read-only passed inspection card + delete
│           └── ToastContainer.tsx  # Real-time arrival toasts
│
├── capture/
│   └── quality_gate.py          # Brightness / blur / resolution checks
│
├── detection/
│   ├── yolo_detector.py         # YOLOv8 wrapper (graceful no-op if weights missing)
│   └── weights/
│       └── lego_damage_v1.pt    # ← place fine-tuned checkpoint here after training
│
├── reasoning/
│   ├── llm_client.py            # OpenAI/Anthropic multimodal call → structured JSON verdict
│   └── prompts.py               # LEGO-specific system prompt + repair cost table
│
├── db/
│   ├── database.py              # SQLite engine + session factory
│   └── models.py                # Vehicle → Frame → Report → Flag (SQLAlchemy)
│
├── dashboard/
│   └── routes.py                # /api/flags, /api/reports, /admin/action, delete endpoints
│
├── data/
│   └── lego_cars.yaml           # YOLOv8 dataset config
│
└── static/
    ├── capture.html             # Mobile trigger UI (served at /capture)
    └── frames/                  # Raw + annotated frame images (auto-created)
```

---

## Environment Variables

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key (used by default) |
| `ANTHROPIC_API_KEY` | Anthropic API key (fallback if no OpenAI key) |
| `CAMERA_SOURCE` | Camera index or URL for `/capture/trigger` (default: `0`) |

---

## API Reference

### `POST /ingest/frame`
Upload a frame from the robot/simulator.

| Field | Type | Notes |
|---|---|---|
| `vehicle_id` | form string | e.g. `A-1042` |
| `angle` | form string | `front_left` \| `side` |
| `file` | JPEG upload | raw camera frame |

**Response:** `{ "frame_id": "frm_a1b2c3d4", "quality": "PASS", "queued": true }`
Quality codes: `PASS` · `TOO_DARK` · `BLURRY` · `LOW_RESOLUTION`

### `POST /capture/trigger`
Server-side camera grab (used by the `/capture` mobile page).

| Param | Type | Notes |
|---|---|---|
| `vehicle_id` | query string | e.g. `A-1042` |
| `angle` | query string | `front_left` \| `side` |

### `GET /api/flags`
Returns all flags + stats as JSON.

### `GET /api/reports`
Returns passed inspections (reports with no associated flag), newest first.

### `POST /admin/action`
```json
{ "flag_id": "flg_abc12345", "action": "confirm", "admin_id": "admin_001", "note": "..." }
```
Actions: `confirm` · `dismiss` · `rescan` · `note`

### `DELETE /api/flags/{flag_id}`
Permanently deletes a flag.

### `DELETE /api/reports/{report_id}`
Permanently deletes a passed inspection report.

### `WS /ws/flags`
Real-time flag push. Payload on new flag:
```json
{
  "flag_id": "flg_abc12345",
  "vehicle_id": "A-1042",
  "condition_score": 4,
  "damage_summary": "Missing front wheel and cracked panel",
  "estimated_repair_cost": "$150–$400",
  "confidence": 0.88,
  "flag_reason": "Missing parts detected",
  "annotated_image_url": "/static/frames/frm_a1b2c3d4_annotated.jpg"
}
```

---

## Processing Pipeline

```
POST /ingest/frame  (or /capture/trigger)
      │
      ▼
┌─────────────────────────────────┐
│        DATA QUALITY GATE        │
│  Brightness  < 40 → TOO_DARK    │
│  Laplacian   < 100 → BLURRY     │
│  Width/Height < 640/480 → LOW_RES│
└──────────────┬──────────────────┘
               │ PASS
               ▼
        asyncio.Queue
               │
               ▼ (background worker)
        YOLOv8 Detection
        → bounding boxes + annotated frame
               │
               ▼
        LLM (gpt-4o / claude-haiku)
        → condition_score, damage_summary,
          damage_classes, repair cost, confidence
               │
      ┌────────┴─────────┐
      │ flag_for_review   │ passes all thresholds
      │ OR confidence<.75 │
      │ OR score ≤ 7      │
      ▼                   ▼
  INSERT Flag          INSERT Report only
  WebSocket push       (visible in Passed tab)
  Admin sees alert
```

---

## Demo vs. Production

| | Demo | Production |
|---|---|---|
| **Robot** | Hand-held phone | Autonomous rover (Roomba-style) |
| **Path** | Manual — operator walks the lot | Pre-trained route replayed autonomously |
| **Vehicle ID** | Typed into `patrol.py` | Read from ArUco marker in each slot |
| **Camera** | iPhone via Continuity Camera | Raspberry Pi Camera Module |
| **Capture trigger** | `patrol.py` countdown | Rover detects marker → auto-captures |
| **Database** | SQLite | PostgreSQL |
| **Backend** | Single uvicorn process | Gunicorn + worker pool + Redis queue |
