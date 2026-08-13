from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

import json


def utcnow() -> datetime:
    return datetime.now()


class Base(DeclarativeBase):
    pass


class Operator(Base):
    __tablename__ = "operators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    salt: Mapped[str] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80), index=True)
    sex: Mapped[str] = mapped_column(String(8))
    birth_date: Mapped[date] = mapped_column(Date)
    mobile: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    height_cm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)

    assessments: Mapped[list["AssessmentSession"]] = relationship(
        back_populates="user", cascade="save-update, merge"
    )

    @property
    def age(self) -> int:
        today = date.today()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )

    @property
    def profile_complete(self) -> bool:
        return bool(
            self.mobile
            and self.height_cm is not None
            and self.weight_kg is not None
            and self.address
        )


class AssessmentSession(Base):
    __tablename__ = "assessment_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_no: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    assessment_type: Mapped[str] = mapped_column(String(40), default="综合检测")
    status: Mapped[str] = mapped_column(String(20), default="待检测")
    report_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship(back_populates="assessments")


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_no: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    source_name: Mapped[str] = mapped_column(String(255))
    source_sha256: Mapped[str] = mapped_column(String(64))
    operator_name: Mapped[str] = mapped_column(String(64))
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    log_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SpineAssessmentResult(Base):
    __tablename__ = "spine_assessment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_sessions.id"), index=True
    )
    # 三维重建算法一致性指标
    surface_points: Mapped[int] = mapped_column(Integer, default=0)
    symmetry_rms_mm: Mapped[float] = mapped_column(Float, default=0.0)
    p95_diff_mm: Mapped[float] = mapped_column(Float, default=0.0)
    keypoint_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    depth_coverage_pct: Mapped[float] = mapped_column(Float, default=0.0)
    # 深度热图指标
    heatmap_rms_mm: Mapped[float] = mapped_column(Float, default=0.0)
    max_positive_depth_mm: Mapped[float] = mapped_column(Float, default=0.0)
    max_negative_depth_mm: Mapped[float] = mapped_column(Float, default=0.0)
    body_p95_mm: Mapped[float] = mapped_column(Float, default=0.0)
    heatmap_resolution_mm: Mapped[float] = mapped_column(Float, default=0.0)
    # 等高线质量
    contour_line_count: Mapped[int] = mapped_column(Integer, default=0)
    midline_connectivity_pct: Mapped[float] = mapped_column(Float, default=0.0)
    missing_area_pct: Mapped[float] = mapped_column(Float, default=0.0)
    fitting_rms_mm: Mapped[float] = mapped_column(Float, default=0.0)
    reprojection_error_px: Mapped[float] = mapped_column(Float, default=0.0)
    # 脊柱体表测量结果
    coronal_offset_angle: Mapped[float] = mapped_column(Float, default=0.0)
    adams_height_diff_mm: Mapped[float] = mapped_column(Float, default=0.0)
    atr_angle: Mapped[float] = mapped_column(Float, default=0.0)
    thoracic_shift_mm: Mapped[float] = mapped_column(Float, default=0.0)
    lumbar_shift_mm: Mapped[float] = mapped_column(Float, default=0.0)
    trunk_rotation_angle: Mapped[float] = mapped_column(Float, default=0.0)
    coronal_surface_shift_mm: Mapped[float] = mapped_column(Float, default=0.0)
    # 横断面层位数据 (JSON: 各层位的左右峰高差等)
    cross_section_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 扫描姿态数据 (JSON: 站立位和Adams扫描状态)
    scan_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    session: Mapped[AssessmentSession] = relationship()

    @property
    def cross_sections(self) -> dict:
        if self.cross_section_data:
            return json.loads(self.cross_section_data)
        return {}

    @cross_sections.setter
    def cross_sections(self, value: dict) -> None:
        self.cross_section_data = json.dumps(value, ensure_ascii=False)

    @property
    def scan_info(self) -> dict:
        if self.scan_status:
            return json.loads(self.scan_status)
        return {}

    @scan_info.setter
    def scan_info(self, value: dict) -> None:
        self.scan_status = json.dumps(value, ensure_ascii=False)
