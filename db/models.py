import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from db.database import Base


def _gen_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(String, primary_key=True, default=lambda: _gen_id("veh"))
    vehicle_id = Column(String, unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    frames = relationship("Frame", back_populates="vehicle")


class Frame(Base):
    __tablename__ = "frames"

    id = Column(String, primary_key=True, default=lambda: _gen_id("frm"))
    vehicle_id = Column(String, ForeignKey("vehicles.vehicle_id"), nullable=False, index=True)
    angle = Column(String, nullable=False)
    file_path = Column(String)
    quality_status = Column(String, default="PENDING")
    created_at = Column(DateTime, default=datetime.utcnow)

    vehicle = relationship("Vehicle", back_populates="frames")
    report = relationship("Report", back_populates="frame", uselist=False)


class Report(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, default=lambda: _gen_id("rpt"))
    frame_id = Column(String, ForeignKey("frames.id"), nullable=False, index=True)
    vehicle_id = Column(String, nullable=False, index=True)
    condition_score = Column(Integer)
    damage_summary = Column(Text)
    damage_classes = Column(Text)          # JSON-encoded list, e.g. '["scratch","dent"]'
    estimated_repair_cost = Column(String)
    flag_for_review = Column(Boolean, default=False)
    flag_reason = Column(Text)
    confidence = Column(Float)
    annotated_image_path = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    frame = relationship("Frame", back_populates="report")
    flag = relationship("Flag", back_populates="report", uselist=False)


class Flag(Base):
    __tablename__ = "flags"

    id = Column(String, primary_key=True, default=lambda: _gen_id("flg"))
    report_id = Column(String, ForeignKey("reports.id"), nullable=False, index=True)
    vehicle_id = Column(String, nullable=False, index=True)
    # pending | confirmed | dismissed | rescanned
    status = Column(String, default="pending")
    admin_id = Column(String)
    admin_note = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime)

    report = relationship("Report", back_populates="flag")
