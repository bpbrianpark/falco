import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy.orm import Session

from db.database import get_db
from db import models

router = APIRouter()
templates = Jinja2Templates(directory="dashboard/templates")


def _build_flag_dict(flag) -> dict:
    """Serialize a Flag ORM row to a JSON-safe dict."""
    report = flag.report
    return {
        "flag_id": flag.id,
        "vehicle_id": flag.vehicle_id,
        "status": flag.status,
        "created_at": flag.created_at.isoformat() if flag.created_at else None,
        "resolved_at": flag.resolved_at.isoformat() if flag.resolved_at else None,
        "admin_id": flag.admin_id,
        "admin_note": flag.admin_note,
        "condition_score": report.condition_score if report else None,
        "damage_summary": report.damage_summary if report else None,
        "damage_classes": (
            json.loads(report.damage_classes)
            if report and report.damage_classes
            else []
        ),
        "estimated_repair_cost": report.estimated_repair_cost if report else None,
        "confidence": report.confidence if report else None,
        "flag_reason": report.flag_reason if report else None,
        "annotated_image_url": (
            f"/static/frames/{report.frame_id}_annotated.jpg"
            if report
            else None
        ),
    }


# ── Dashboard view ────────────────────────────────────────────────────────────

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, db: Session = Depends(get_db)):
    flags = (
        db.query(models.Flag)
        .join(models.Report, models.Flag.report_id == models.Report.id)
        .order_by(models.Flag.created_at.desc())
        .all()
    )

    flag_data = [_build_flag_dict(f) for f in flags]

    # Summary counts
    total = len(flag_data)
    pending = sum(1 for f in flag_data if f["status"] == "pending")
    confirmed = sum(1 for f in flag_data if f["status"] == "confirmed")
    dismissed = sum(1 for f in flag_data if f["status"] == "dismissed")

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "flags": flag_data,
            "stats": {
                "total": total,
                "pending": pending,
                "confirmed": confirmed,
                "dismissed": dismissed,
            },
        },
    )


# ── JSON API for TypeScript frontend ──────────────────────────────────────────

@router.get("/api/flags")
async def api_flags(db: Session = Depends(get_db)):
    """Return all flags + stats as JSON for the TypeScript frontend."""
    flags = (
        db.query(models.Flag)
        .join(models.Report, models.Flag.report_id == models.Report.id)
        .order_by(models.Flag.created_at.desc())
        .all()
    )

    flag_data = [_build_flag_dict(f) for f in flags]
    total = len(flag_data)

    return {
        "flags": flag_data,
        "stats": {
            "total": total,
            "pending":   sum(1 for f in flag_data if f["status"] == "pending"),
            "confirmed": sum(1 for f in flag_data if f["status"] == "confirmed"),
            "dismissed": sum(1 for f in flag_data if f["status"] == "dismissed"),
            "rescanned": sum(1 for f in flag_data if f["status"] == "rescanned"),
        },
    }


# ── Admin action ──────────────────────────────────────────────────────────────

class AdminActionRequest(BaseModel):
    flag_id: str
    action: str          # confirm | dismiss | rescan | note
    admin_id: str = "admin_001"
    note: Optional[str] = None


@router.post("/admin/action")
async def admin_action(payload: AdminActionRequest, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).filter_by(id=payload.flag_id).first()
    if not flag:
        return {"error": "Flag not found"}

    flag.admin_id = payload.admin_id

    if payload.note:
        flag.admin_note = payload.note

    if payload.action == "confirm":
        flag.status = "confirmed"
        flag.resolved_at = datetime.utcnow()
    elif payload.action == "dismiss":
        flag.status = "dismissed"
        flag.resolved_at = datetime.utcnow()
    elif payload.action == "rescan":
        flag.status = "rescanned"
        flag.resolved_at = datetime.utcnow()
    # "note" only updates admin_note, no status change

    db.commit()
    return {"flag_id": flag.id, "status": flag.status}


# ── Passed inspections ────────────────────────────────────────────────────────

@router.get("/api/reports")
async def api_reports(db: Session = Depends(get_db)):
    """Return reports that passed inspection (no flag generated), newest first."""
    passed = (
        db.query(models.Report)
        .outerjoin(models.Flag, models.Flag.report_id == models.Report.id)
        .filter(models.Flag.id == None)  # noqa: E711
        .order_by(models.Report.created_at.desc())
        .all()
    )

    return {
        "reports": [
            {
                "report_id": r.id,
                "frame_id": r.frame_id,
                "vehicle_id": r.vehicle_id,
                "condition_score": r.condition_score,
                "damage_summary": r.damage_summary,
                "damage_classes": json.loads(r.damage_classes) if r.damage_classes else [],
                "estimated_repair_cost": r.estimated_repair_cost,
                "confidence": r.confidence,
                "annotated_image_url": f"/static/frames/{r.frame_id}_annotated.jpg",
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in passed
        ]
    }


# ── Delete endpoints ───────────────────────────────────────────────────────────

@router.delete("/api/flags/{flag_id}")
async def delete_flag(flag_id: str, db: Session = Depends(get_db)):
    flag = db.query(models.Flag).filter_by(id=flag_id).first()
    if not flag:
        return JSONResponse({"error": "Not found"}, status_code=404)
    report = flag.report
    db.delete(flag)
    db.flush()
    if report:
        db.delete(report)
    db.commit()
    return {"deleted": flag_id}


@router.delete("/api/reports/{report_id}")
async def delete_report(report_id: str, db: Session = Depends(get_db)):
    report = db.query(models.Report).filter_by(id=report_id).first()
    if not report:
        return JSONResponse({"error": "Not found"}, status_code=404)
    db.delete(report)
    db.commit()
    return {"deleted": report_id}
