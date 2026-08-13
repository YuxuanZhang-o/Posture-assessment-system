"""脊柱测量结果页面 —— 占位，后续实现。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from posture_assessment.models import AssessmentSession, User


class SpineResultPage(QWidget):
    view_reconstruction = Signal()
    generate_report = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel("测量结果")
        lbl.setStyleSheet("font-size:28px; font-weight:700;")
        layout.addWidget(lbl, alignment=Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("该页面将在后续阶段实现")
        sub.setStyleSheet("color:#73797d;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sub, alignment=Qt.AlignmentFlag.AlignCenter)

    def set_context(self, user: User | None, assessment: AssessmentSession | None) -> None:
        pass
