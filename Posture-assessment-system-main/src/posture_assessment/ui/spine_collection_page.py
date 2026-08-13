"""脊柱深度采集页面 —— 含图像模式切换 + 摄像头自检。"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from posture_assessment.azure_kinect import (
    AzureKinectCamera,
    CameraSimulator,
    KINECT_AVAILABLE,
)
from posture_assessment.models import AssessmentSession, User
from posture_assessment.ui.theme import BACKGROUND, BORDER, MUTED, PINK, TEXT

logger = logging.getLogger(__name__)

# ---------- 颜色常量 ----------
_BG_DARK = QColor("#0b0f12")
_TEXT_DIM = QColor("#3a4a5a")
_TEXT_OK = QColor("#48bb78")
_TEXT_ERR = QColor("#e53e3e")

# 模式标签
_MODE_LABELS = {"depth": "深度图", "color": "彩色图", "ir": "红外图"}
_MODE_ORDER = ["depth", "color", "ir"]


class ModeSwitcher(QWidget):
    """三个小按钮切换 depth / color / ir。"""

    mode_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._current = "depth"
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self._buttons: dict[str, QPushButton] = {}
        for mode in _MODE_ORDER:
            btn = QPushButton(_MODE_LABELS[mode])
            btn.setCheckable(True)
            btn.setChecked(mode == "depth")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(24)
            btn.setStyleSheet(self._style_btn(True if mode == "depth" else False))
            btn.clicked.connect(lambda checked, m=mode: self._on_click(m))
            self._buttons[mode] = btn
            layout.addWidget(btn)
        layout.addStretch()

    def _style_btn(self, active: bool) -> str:
        if active:
            return (
                "QPushButton { background:#ea5064; color:white; border:none; "
                "border-radius:3px; font-size:11px; padding:2px 8px; font-weight:600; }"
            )
        return (
            "QPushButton { background:#1a2332; color:#8899aa; border:none; "
            "border-radius:3px; font-size:11px; padding:2px 8px; }"
            "QPushButton:hover { background:#243444; }"
        )

    def _on_click(self, mode: str) -> None:
        if mode == self._current:
            return
        self._current = mode
        for m, btn in self._buttons.items():
            btn.setChecked(m == mode)
            btn.setStyleSheet(self._style_btn(m == mode))
        self.mode_changed.emit(mode)

    @property
    def mode(self) -> str:
        return self._current


class CameraPreviewWidget(QWidget):
    """摄像头预览区域，支持模式切换。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(320, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._camera: Optional[AzureKinectCamera | CameraSimulator] = None
        self._frame = None
        self._streaming = False
        self._mode = "depth"
        # "idle" | "ready" | "no_camera" | "streaming"
        self._status: str = "idle"
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    # -- 外部接口 --

    def set_camera(self, camera: AzureKinectCamera | CameraSimulator) -> None:
        self._camera = camera

    def set_mode(self, mode: str) -> None:
        self._mode = mode

    def check_camera(self) -> bool:
        if self._camera is None:
            self._status = "no_camera"
            self.update()
            return False
        if self._camera.is_open:
            self._status = "ready"
            self.update()
            return True
        ok = self._camera.open()
        if ok:
            self._status = "ready"
            self._camera.close()
        else:
            self._status = "no_camera"
        self.update()
        return ok

    def start(self) -> bool:
        if self._camera is None:
            return False
        if not self._camera.is_open:
            if not self._camera.open():
                self._status = "no_camera"
                self.update()
                return False
        self._streaming = True
        self._status = "streaming"
        self._timer.start(33)
        self.update()
        return True

    def stop(self) -> None:
        self._streaming = False
        self._timer.stop()
        self._frame = None
        if self._camera and self._camera.is_open:
            self._status = "ready"
        else:
            self._status = "no_camera"
        self.update()

    # -- 内部 --

    def _tick(self) -> None:
        if self._camera and self._streaming:
            self._frame = self._camera.get_frame(self._mode)
            self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), _BG_DARK)

        if self._status == "streaming" and self._frame is not None:
            self._paint_frame(p, w, h)
        elif self._status == "ready":
            self._paint_center_text(p, "相机准备就绪", _TEXT_OK)
        elif self._status == "no_camera":
            self._paint_center_text(p, "相机未连接", _TEXT_ERR)
        else:
            self._paint_center_text(p, "等待启动相机…", _TEXT_DIM)

        p.end()

    def _paint_center_text(self, p: QPainter, text: str, color: QColor) -> None:
        p.setPen(color)
        font = p.font()
        font.setPointSize(14)
        font.setBold(True)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, text)

    def _paint_frame(self, p: QPainter, w: int, h: int) -> None:
        try:
            import cv2
            frame = self._frame
            if frame.ndim == 3 and frame.shape[2] == 3:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            else:
                rgb = frame
            fh, fw = rgb.shape[:2]
            qimg = QImage(rgb.data, fw, fh, 3 * fw, QImage.Format.Format_RGB888)
            pix = QPixmap.fromImage(qimg)
            scaled = pix.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            x = (w - scaled.width()) // 2
            y = (h - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)
        except Exception:
            self._paint_center_text(p, "画面加载失败", _TEXT_ERR)


class ScanCard(QFrame):
    """单个扫描卡片：编号 + 模式切换 + 图像区 + 说明 + 标题 + 按钮。"""

    start_clicked = Signal(str)

    def __init__(
        self,
        number: int,
        number_color: str,
        pose: str,
        image_caption: str,
        title: str,
        button_text: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.scan_key = pose
        self.setObjectName("card")
        self.setStyleSheet(
            f"QFrame#card {{ background: white; border: 1px solid {BORDER}; border-radius: 4px; }}"
        )
        self._build_ui(number, number_color, image_caption, title, button_text)

    def _build_ui(
        self, number: int, number_color: str,
        image_caption: str, title: str, button_text: str,
    ) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        # ---- 图像区域 ----
        image_frame = QFrame()
        image_frame.setStyleSheet("background:#0b0f12; border-radius:3px;")
        img_layout = QVBoxLayout(image_frame)
        img_layout.setContentsMargins(10, 10, 10, 0)
        img_layout.setSpacing(6)

        # 顶部：编号 + 模式切换
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        num_label = QLabel(str(number))
        num_label.setFixedSize(28, 28)
        num_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        num_label.setStyleSheet(
            f"background:{number_color}; color:white; font-weight:700; "
            "border-radius:14px; font-size:14px;"
        )
        top_row.addWidget(num_label)
        top_row.addStretch()

        self.mode_switcher = ModeSwitcher(image_frame)
        top_row.addWidget(self.mode_switcher)
        img_layout.addLayout(top_row)

        # 摄像头预览（占满剩余空间）
        self.preview = CameraPreviewWidget(image_frame)
        img_layout.addWidget(self.preview, 1)

        # 底部说明
        cap = QLabel(image_caption)
        cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cap.setStyleSheet("color:#9ca3af; font-size:12px; padding:4px 0;")
        img_layout.addWidget(cap)

        layout.addWidget(image_frame, 1)

        # ---- 标题 ----
        t = QLabel(title)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"color:{TEXT}; font-size:18px; font-weight:700;")
        layout.addWidget(t)

        # ---- 按钮 ----
        self._button_text = button_text
        self.button = QPushButton(button_text)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setStyleSheet(
            f"QPushButton {{ background:{PINK}; color:white; font-weight:600; "
            f"border:none; border-radius:3px; min-height:40px; font-size:15px; }}"
            f"QPushButton:hover {{ background:#d94459; }}"
        )
        self.button.clicked.connect(lambda: self.start_clicked.emit(self.scan_key))
        layout.addWidget(self.button)

        # 连接模式切换
        self.mode_switcher.mode_changed.connect(self.preview.set_mode)

    def set_completed(self, done: bool) -> None:
        self.button.setText("重新检测" if done else self._button_text)
        self.button.setEnabled(True)

    def start_camera(self) -> bool:
        return self.preview.start()

    def stop_camera(self) -> None:
        self.preview.stop()


class SpineCollectionPage(QWidget):
    """脊柱深度采集页面。"""

    start_standing_scan = Signal()
    start_adams_scan = Signal()
    start_reconstruction = Signal()
    back_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.user: User | None = None
        self.assessment: AssessmentSession | None = None
        self._completed: dict[str, bool] = {"standing": False, "adams": False}
        self._camera: Optional[AzureKinectCamera | CameraSimulator] = None
        self._build_ui()
        self._init_camera()

    # ---- 摄像头初始化（不自检，等页面显示时再检测） ----
    def _init_camera(self) -> None:
        if KINECT_AVAILABLE:
            self._camera = AzureKinectCamera()
        else:
            self._camera = CameraSimulator()
            logger.info("Azure Kinect DK 不可用，使用模拟摄像头。")

        self.standing_card.preview.set_camera(self._camera)
        self.adams_card.preview.set_camera(self._camera)

    def _do_camera_check(self) -> bool:
        if self._camera is None:
            return False
        try:
            ok = self._camera.open()
            if ok:
                self._camera.close()
                logger.info("摄像头自检通过。")
            else:
                logger.warning("摄像头自检失败：无法打开。")
            return ok
        except Exception as e:
            logger.warning("摄像头自检异常: %s", e)
            return False

    def do_showEvent(self) -> None:
        """页面被显示时重新自检摄像头。"""
        result = self._do_camera_check()
        if result:
            self.standing_card.preview._status = "ready"
            self.adams_card.preview._status = "ready"
        else:
            self.standing_card.preview._status = "no_camera"
            self.adams_card.preview._status = "no_camera"
        self.standing_card.preview.update()
        self.adams_card.preview.update()

    # ---- UI 构建 ----
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(18)

        # 信息栏
        info_bar = QFrame()
        info_bar.setStyleSheet(f"background:{BACKGROUND}; border-radius:3px;")
        info_lay = QHBoxLayout(info_bar)
        info_lay.setContentsMargins(14, 10, 14, 10)

        self.info_label = QLabel(
            "当前检测对象：-- / --    检测模块：脊柱评估"
        )
        self.info_label.setStyleSheet(f"color:{TEXT}; font-size:14px;")
        info_lay.addWidget(self.info_label)
        info_lay.addStretch()

        self.progress_label = QLabel("0 / 2")
        self.progress_label.setStyleSheet(
            f"color:{MUTED}; font-size:14px; font-weight:600;"
        )
        info_lay.addWidget(self.progress_label)
        root.addWidget(info_bar)

        # 标题
        header = QVBoxLayout()
        header.setSpacing(6)
        title = QLabel("脊柱深度采集")
        title.setObjectName("pageTitle")
        subtitle = QLabel("仅采集站立位与 Adams 前屈；不设置坐位脊柱采集。")
        subtitle.setStyleSheet(f"color:{MUTED}; font-size:14px;")
        header.addWidget(title)
        header.addWidget(subtitle)
        root.addLayout(header)

        # 两个扫描卡片
        cards = QHBoxLayout()
        cards.setSpacing(24)

        self.standing_card = ScanCard(
            number=1,
            number_color=PINK,
            pose="standing",
            image_caption="背面 + 双侧深度",
            title="站立位脊柱体表扫描",
            button_text="开始站立位检测",
        )
        self.standing_card.start_clicked.connect(self._on_standing_start)
        cards.addWidget(self.standing_card, 1)

        self.adams_card = ScanCard(
            number=2,
            number_color="#9ca3af",
            pose="adams",
            image_caption="横断面高度差",
            title="Adams 前屈扫描",
            button_text="开始Adams检测",
        )
        self.adams_card.start_clicked.connect(self._on_adams_start)
        cards.addWidget(self.adams_card, 1)

        root.addLayout(cards, 1)

        # 底部说明
        footer = QLabel(
            "单台 Azure Kinect DK 使用深度点云拟合背部体表；全程不贴物理标记点。"
        )
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setStyleSheet(f"color:{MUTED}; font-size:13px; padding:8px 0;")
        root.addWidget(footer)

    # ---- 上下文 ----
    def set_context(self, user: User | None, assessment: AssessmentSession | None) -> None:
        self.user = user
        self.assessment = assessment
        if user and assessment:
            self.info_label.setText(
                f"当前检测对象：{user.patient_no} / {user.name}    "
                f"检测模块：脊柱评估    站立位 / Adams 前屈"
            )
        else:
            self.info_label.setText(
                "当前检测对象：-- / --    检测模块：脊柱评估"
            )
        self._update_progress()

    def _update_progress(self) -> None:
        count = sum(self._completed.values())
        self.progress_label.setText(f"{count} / 2")

    # ---- 按钮处理 ----
    def _on_standing_start(self, key: str) -> None:
        self._completed[key] = True
        self.standing_card.set_completed(True)
        self._update_progress()
        self.standing_card.start_camera()
        self.start_standing_scan.emit()
        self._check_all_done()

    def _on_adams_start(self, key: str) -> None:
        self._completed[key] = True
        self.adams_card.set_completed(True)
        self._update_progress()
        self.adams_card.start_camera()
        self.start_adams_scan.emit()
        self._check_all_done()

    def _check_all_done(self) -> None:
        """两个都完成时自动跳转到三维重建。"""
        if all(self._completed.values()):
            self.start_reconstruction.emit()

    def do_hideEvent(self) -> None:
        """页面被隐藏时释放摄像头。"""
        self.standing_card.stop_camera()
        self.adams_card.stop_camera()
        if self._camera and self._camera.is_open:
            self._camera.close()

    # ---- 资源释放 ----
    def closeEvent(self, event) -> None:
        self.standing_card.stop_camera()
        self.adams_card.stop_camera()
        if self._camera:
            self._camera.close()
        super().closeEvent(event)
