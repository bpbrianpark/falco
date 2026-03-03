import asyncio
import json
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, UploadFile, WebSocket, WebSocketDisconnect
from typing import List
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from capture.quality_gate import quality_gate
from db.database import SessionLocal, create_tables
from db import models
from reasoning.llm_client import reason, reason_batch
from dashboard.routes import router as dashboard_router

# ── Static file storage ───────────────────────────────────────────────────────

FRAMES_DIR = Path("static/frames")
FRAMES_DIR.mkdir(parents=True, exist_ok=True)

# ── Frame processing queue ────────────────────────────────────────────────────

frame_queue: asyncio.Queue = asyncio.Queue()


# ── WebSocket connection manager ──────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active_connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


# ── Background frame processor ────────────────────────────────────────────────

async def _save_verdict(vehicle_id, primary_frame_id, annotated_path, verdict):
    """Persist a verdict (from single or batch) and return (report_id, flag_id)."""
    db = SessionLocal()
    try:
        report_id = f"rpt_{uuid.uuid4().hex[:8]}"
        report = models.Report(
            id=report_id,
            frame_id=primary_frame_id,
            vehicle_id=vehicle_id,
            condition_score=verdict.get("condition_score"),
            damage_summary=verdict.get("damage_summary"),
            damage_classes=json.dumps(verdict.get("damage_classes", [])),
            estimated_repair_cost=verdict.get("estimated_repair_cost"),
            flag_for_review=verdict.get("flag_for_review", False),
            flag_reason=verdict.get("flag_reason"),
            confidence=verdict.get("confidence"),
            annotated_image_path=str(annotated_path),
        )
        db.add(report)
        db.flush()

        damage_classes = verdict.get("damage_classes", [])
        should_flag = (
            any(c in ("missing_wheel", "missing_panel") for c in damage_classes)
            or verdict.get("flag_for_review", False)
            or (verdict.get("confidence") or 1.0) < 0.75
            or (verdict.get("condition_score") or 10) <= 6
        )

        flag_id = None
        if should_flag:
            flag_id = f"flg_{uuid.uuid4().hex[:8]}"
            db.add(models.Flag(id=flag_id, report_id=report_id, vehicle_id=vehicle_id))

        db.commit()
        return report_id, flag_id
    finally:
        db.close()


async def process_frames():
    """Pull frame tasks from the queue and run YOLO → LLM → flag pipeline."""
    while True:
        item = await frame_queue.get()
        try:
            if item.get("type") == "batch":
                await _process_batch(item)
            else:
                await _process_single(item)
        except Exception as e:
            import traceback
            print(f"[PROCESSOR] Unhandled error: {e}")
            print(traceback.format_exc())
        finally:
            frame_queue.task_done()


async def _process_single(item):
    frame_id: str  = item["frame_id"]
    vehicle_id: str = item["vehicle_id"]
    frame_bytes: bytes = item["frame_bytes"]

    print(f"[PROCESSOR] Starting {frame_id} (vehicle {vehicle_id})")
    try:
        annotated_path = FRAMES_DIR / f"{frame_id}_annotated.jpg"
        with open(annotated_path, "wb") as fh:
            fh.write(frame_bytes)

        print(f"[PROCESSOR] {frame_id} → calling LLM...")
        verdict = reason(frame_bytes, vehicle_id)
        print(f"[PROCESSOR] {frame_id} → score={verdict.get('condition_score')} confidence={verdict.get('confidence')} flag={verdict.get('flag_for_review')}")

        report_id, flag_id = await _save_verdict(vehicle_id, frame_id, annotated_path, verdict)
        print(f"[PROCESSOR] {frame_id} → report {report_id}" + (f", flag {flag_id}" if flag_id else ", no flag"))

        if flag_id:
            await manager.broadcast({
                "flag_id": flag_id,
                "vehicle_id": vehicle_id,
                "condition_score": verdict.get("condition_score"),
                "damage_summary": verdict.get("damage_summary"),
                "estimated_repair_cost": verdict.get("estimated_repair_cost"),
                "confidence": verdict.get("confidence"),
                "flag_reason": verdict.get("flag_reason"),
                "annotated_image_url": f"/static/frames/{frame_id}_annotated.jpg",
            })

        print(f"[PROCESSOR] {frame_id} → {'FLAGGED' if flag_id else 'PASSED'}")
    except Exception as e:
        import traceback
        print(f"[PROCESSOR] ERROR on {frame_id}: {e}")
        print(traceback.format_exc())


async def _process_batch(item):
    vehicle_id: str       = item["vehicle_id"]
    passing: list         = item["passing"]          # [(angle, frame_id, frame_bytes)]
    primary_frame_id: str = item["primary_frame_id"]

    print(f"[BATCH] Processing {len(passing)} angles for vehicle {vehicle_id}")
    try:
        angle_frames = []   # (angle, frame_bytes)
        primary_annotated_path = None

        for angle, frame_id, frame_bytes in passing:
            annotated_path = FRAMES_DIR / f"{frame_id}_annotated.jpg"
            with open(annotated_path, "wb") as fh:
                fh.write(frame_bytes)

            angle_frames.append((angle, frame_bytes))

            if frame_id == primary_frame_id:
                primary_annotated_path = annotated_path

        if primary_annotated_path is None:
            primary_annotated_path = FRAMES_DIR / f"{primary_frame_id}_annotated.jpg"

        print(f"[BATCH] Calling LLM with {len(angle_frames)} angle(s)...")
        verdict = await asyncio.to_thread(reason_batch, angle_frames, vehicle_id)
        print(f"[BATCH] score={verdict.get('condition_score')} confidence={verdict.get('confidence')} flag={verdict.get('flag_for_review')}")

        report_id, flag_id = await _save_verdict(
            vehicle_id, primary_frame_id, primary_annotated_path, verdict
        )
        print(f"[BATCH] report {report_id}" + (f", flag {flag_id}" if flag_id else ", no flag"))

        if flag_id:
            await manager.broadcast({
                "flag_id": flag_id,
                "vehicle_id": vehicle_id,
                "condition_score": verdict.get("condition_score"),
                "damage_summary": verdict.get("damage_summary"),
                "estimated_repair_cost": verdict.get("estimated_repair_cost"),
                "confidence": verdict.get("confidence"),
                "flag_reason": verdict.get("flag_reason"),
                "annotated_image_url": f"/static/frames/{primary_frame_id}_annotated.jpg",
            })

        print(f"[BATCH] vehicle {vehicle_id} → {'FLAGGED' if flag_id else 'PASSED'}")
    except Exception as e:
        import traceback
        print(f"[BATCH] ERROR for vehicle {vehicle_id}: {e}")
        print(traceback.format_exc())


# ── App lifespan ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    worker = asyncio.create_task(process_frames())
    yield
    worker.cancel()


# ── FastAPI app ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="FALCO — Fleet Automated Lot Condition Observer",
    lifespan=lifespan,
)

# Allow the Vite dev server (port 5173) to call the API without proxy issues
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(dashboard_router)

# Serve built TypeScript frontend (production)
_FRONTEND_DIST = Path("frontend/dist")
if _FRONTEND_DIST.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=str(_FRONTEND_DIST / "assets")),
        name="frontend-assets",
    )

    @app.get("/")
    async def serve_frontend_root():
        return FileResponse(str(_FRONTEND_DIST / "index.html"))


# ── Routes ────────────────────────────────────────────────────────────────────

@app.post("/ingest/frame")
async def ingest_frame(
    vehicle_id: str = Form(...),
    angle: str = Form(...),
    file: UploadFile = File(...),
):
    """
    Robot (or simulator) POSTs a JPEG frame here.
    Runs quality gate, saves to disk, enqueues for YOLO+LLM processing.
    """
    frame_bytes = await file.read()

    # Decode for quality check
    arr = np.frombuffer(frame_bytes, np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    if frame is None:
        return JSONResponse({"error": "Invalid or unreadable image"}, status_code=400)

    passed, quality_code = quality_gate(frame)

    # Save raw frame
    frame_id = f"frm_{uuid.uuid4().hex[:8]}"
    frame_path = FRAMES_DIR / f"{frame_id}.jpg"
    with open(frame_path, "wb") as fh:
        fh.write(frame_bytes)

    # Persist frame record
    db = SessionLocal()
    try:
        vehicle = db.query(models.Vehicle).filter_by(vehicle_id=vehicle_id).first()
        if not vehicle:
            vehicle = models.Vehicle(
                id=f"veh_{uuid.uuid4().hex[:8]}",
                vehicle_id=vehicle_id,
            )
            db.add(vehicle)

        frame_record = models.Frame(
            id=frame_id,
            vehicle_id=vehicle_id,
            angle=angle,
            file_path=str(frame_path),
            quality_status=quality_code,
        )
        db.add(frame_record)
        db.commit()
    finally:
        db.close()

    if not passed:
        return {"frame_id": frame_id, "quality": quality_code, "queued": False}

    await frame_queue.put({
        "frame_id": frame_id,
        "vehicle_id": vehicle_id,
        "frame_bytes": frame_bytes,
    })

    return {"frame_id": frame_id, "quality": "PASS", "queued": True}


@app.post("/ingest/batch")
async def ingest_batch(
    vehicle_id: str = Form(...),
    angles: str = Form(...),          # comma-separated, e.g. "right_side,front,left_side"
    files: List[UploadFile] = File(...),
):
    """
    Receive all angles for one vehicle in a single request.
    Runs YOLO on each frame, then sends all annotated images to the LLM together
    so it can cross-reference angles for a complete assessment.
    """
    angle_list = [a.strip() for a in angles.split(",")]
    print(f"[BATCH] Vehicle {vehicle_id} — {len(files)} frames: {angle_list}")

    # ── Save frames + quality gate ────────────────────────────────────────────
    db = SessionLocal()
    try:
        vehicle = db.query(models.Vehicle).filter_by(vehicle_id=vehicle_id).first()
        if not vehicle:
            vehicle = models.Vehicle(id=f"veh_{uuid.uuid4().hex[:8]}", vehicle_id=vehicle_id)
            db.add(vehicle)

        passing = []   # (angle, frame_id, frame_bytes)
        frame_ids = []

        for angle, upload in zip(angle_list, files):
            frame_bytes = await upload.read()
            arr   = np.frombuffer(frame_bytes, np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if frame is None:
                continue

            passed, quality_code = quality_gate(frame)
            frame_id   = f"frm_{uuid.uuid4().hex[:8]}"
            frame_path = FRAMES_DIR / f"{frame_id}.jpg"
            with open(frame_path, "wb") as fh:
                fh.write(frame_bytes)

            db.add(models.Frame(
                id=frame_id, vehicle_id=vehicle_id, angle=angle,
                file_path=str(frame_path), quality_status=quality_code,
            ))
            frame_ids.append(frame_id)
            if passed:
                passing.append((angle, frame_id, frame_bytes))
            else:
                print(f"[BATCH]   {angle} → rejected ({quality_code})")

        db.commit()
    finally:
        db.close()

    if not passing:
        return {"frame_ids": frame_ids, "quality": "ALL_REJECTED", "queued": False}

    print(f"[BATCH] {len(passing)}/{len(files)} frames passed quality gate — enqueuing")
    await frame_queue.put({
        "type": "batch",
        "vehicle_id": vehicle_id,
        "passing": passing,          # list of (angle, frame_id, frame_bytes)
        "primary_frame_id": next(
            (fid for a, fid, _ in passing if a == "front"), passing[0][1]
        ),
    })
    return {"frame_ids": frame_ids, "quality": "PASS", "queued": True}


@app.get("/capture")
async def capture_page():
    """Mobile-friendly capture UI — open this on your phone."""
    return FileResponse("static/capture.html")


_capture_lock = asyncio.Lock()


@app.post("/capture/trigger")
async def capture_trigger(vehicle_id: str, angle: str):
    """
    Grab a frame server-side from CAMERA_SOURCE and run the ingest pipeline.
    Called by the /capture mobile page instead of robot_simulator.py.
    """
    raw = os.environ.get("CAMERA_SOURCE", "0")
    try:
        camera_source = int(raw)
    except ValueError:
        camera_source = raw

    async with _capture_lock:
        def _grab():
            cap = cv2.VideoCapture(camera_source)
            if not cap.isOpened():
                return None
            for _ in range(3):   # drain buffer
                cap.grab()
            ret, frame = cap.read()
            cap.release()
            return frame if ret else None

        frame = await asyncio.to_thread(_grab)

    if frame is None:
        return JSONResponse({"error": f"Could not open camera source: {camera_source}"}, status_code=503)

    passed, quality_code = quality_gate(frame)

    _, img_bytes = cv2.imencode(".jpg", frame)
    frame_bytes = img_bytes.tobytes()

    frame_id = f"frm_{uuid.uuid4().hex[:8]}"
    frame_path = FRAMES_DIR / f"{frame_id}.jpg"
    with open(frame_path, "wb") as fh:
        fh.write(frame_bytes)

    db = SessionLocal()
    try:
        vehicle = db.query(models.Vehicle).filter_by(vehicle_id=vehicle_id).first()
        if not vehicle:
            vehicle = models.Vehicle(id=f"veh_{uuid.uuid4().hex[:8]}", vehicle_id=vehicle_id)
            db.add(vehicle)
        db.add(models.Frame(
            id=frame_id, vehicle_id=vehicle_id, angle=angle,
            file_path=str(frame_path), quality_status=quality_code,
        ))
        db.commit()
    finally:
        db.close()

    if not passed:
        return {"frame_id": frame_id, "quality": quality_code, "queued": False}

    await frame_queue.put({"frame_id": frame_id, "vehicle_id": vehicle_id, "frame_bytes": frame_bytes})
    return {"frame_id": frame_id, "quality": "PASS", "queued": True}


@app.get("/api/debug")
async def debug():
    """Quick sanity check — shows counts of everything in the DB and queue size."""
    db = SessionLocal()
    try:
        frames   = db.query(models.Frame).count()
        reports  = db.query(models.Report).count()
        flags    = db.query(models.Flag).count()
        queued   = frame_queue.qsize()

        recent_frames = db.query(models.Frame).order_by(models.Frame.created_at.desc()).limit(5).all()
        recent_reports = db.query(models.Report).order_by(models.Report.created_at.desc()).limit(5).all()

        return {
            "counts": {"frames": frames, "reports": reports, "flags": flags},
            "queue_size": queued,
            "recent_frames": [
                {"id": f.id, "vehicle_id": f.vehicle_id, "quality": f.quality_status, "created_at": str(f.created_at)}
                for f in recent_frames
            ],
            "recent_reports": [
                {"id": r.id, "vehicle_id": r.vehicle_id, "score": r.condition_score, "confidence": r.confidence, "created_at": str(r.created_at)}
                for r in recent_reports
            ],
        }
    finally:
        db.close()


@app.websocket("/ws/flags")
async def websocket_flags(websocket: WebSocket):
    """Dashboard clients connect here to receive real-time flag notifications."""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()   # keep-alive ping loop
    except WebSocketDisconnect:
        manager.disconnect(websocket)
