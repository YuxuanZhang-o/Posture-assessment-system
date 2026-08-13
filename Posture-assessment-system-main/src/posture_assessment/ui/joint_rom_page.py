"""关节活动度检测页面 —— 含相机自检 + 实时画面。"""

from __future__ import annotations

import logging
import math
from typing import Optional

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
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

# ---------- 颜色 ----------
_BG_DARK = QColor("#0b0f12")
_TEXT_DIM = QColor("#3a4a5a")
_TEXT_OK = QColor("#48bb78")
_TEXT_ERR = QColor("#e53e3e")

# ============================================================
#  常量
# ============================================================

_ROM_ITEMS = [
    "颈部前屈", "颈部后伸", "颈椎侧屈",
    "肩关节外展", "肩关节前屈",
    "胸腰椎前屈", "胸腰椎后伸",
    "躯干侧屈",
    "髋关节外展", "髋关节前屈",
    "膝关节屈伸",
    "颈椎旋转",
    "肩关节后伸", "肩关节内旋/外旋",
    "胸腰椎旋转",
    "髋关节后伸", "髋关节内收",
    "踝关节背屈/跖屈",
]

_ITEM_GUIDANCE: dict[str, str] = {
    "颈部前屈": "受试者保持躯干直立，下颌缓慢靠近胸骨。达到最大活动度后保持 1 秒。",
    "颈部后伸": "受试者保持躯干直立，头部缓慢后仰至最大角度。达到最大活动度后保持 1 秒。",
    "颈椎侧屈": "受试者保持躯干直立，耳朵缓慢靠近同侧肩膀。达到最大活动度后保持 1 秒。",
    "肩关节外展": "手臂从体侧向外缓慢抬起至最大角度。达到最大活动度后保持 1 秒。",
    "肩关节前屈": "手臂从体前缓慢上举至最大角度。达到最大活动度后保持 1 秒。",
    "胸腰椎前屈": "双腿伸直，躯干缓慢前屈，双手尽量靠近脚尖。达到最大活动度后保持 1 秒。",
    "胸腰椎后伸": "双手放于体侧，躯干缓慢后仰至最大角度。达到最大活动度后保持 1 秒。",
    "躯干侧屈": "双脚与肩同宽，躯干缓慢向一侧弯曲至最大角度。达到最大活动度后保持 1 秒。",
    "髋关节外展": "保持骨盆稳定，下肢向外侧缓慢展开至最大角度。达到最大活动度后保持 1 秒。",
    "髋关节前屈": "仰卧位，一侧下肢缓慢抬起至最大角度。达到最大活动度后保持 1 秒。",
    "膝关节屈伸": "坐位，小腿缓慢屈伸至最大角度。达到最大活动度后保持 1 秒。",
    "颈椎旋转": "保持双肩不动，头部缓慢转向一侧至最大角度。达到最大活动度后保持 1 秒。",
    "肩关节后伸": "手臂从体后缓慢抬起至最大角度。达到最大活动度后保持 1 秒。",
    "肩关节内旋/外旋": "肩关节外展 90°，前臂缓慢内外旋转至最大角度。达到最大活动度后保持 1 秒。",
    "胸腰椎旋转": "双手交叉放于胸前，躯干缓慢转向一侧至最大角度。达到最大活动度后保持 1 秒。",
    "髋关节后伸": "保持骨盆稳定，下肢向后缓慢伸展至最大角度。达到最大活动度后保持 1 秒。",
    "髋关节内收": "下肢从外展位缓慢向内侧并拢至最大角度。达到最大活动度后保持 1 秒。",
    "踝关节背屈/跖屈": "坐位，足部缓慢上下活动至最大角度。达到最大活动度后保持 1 秒。",
}


# ============================================================
#  组件
# ============================================================

class ItemButton(QPushButton):
    """检测项目按钮。"""

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(36)
        self.setStyleSheet(self._style(False))

    def _style(self, active: bool) -> str:
        if active:
            return (
                "QPushButton { background:#ea5064; color:white; border:none; "
                "border-radius:3px; font-size:13px; padding:0 14px; text-align:left; font-weight:600; }"
            )
        return (
            "QPushButton { background:white; color:#303437; border:1px solid #e8e8e8; "
            "border-radius:3px; font-size:13px; padding:0 14px; text-align:left; }"
            "QPushButton:hover { background:#f2f3f4; }"
        )

    def set_active(self, active: bool) -> None:
        self.setChecked(active)
        self.setStyleSheet(self._style(active))


class CameraPreviewWidget(QWidget):
    """摄像头预览区域，支持模式切换和静态预览。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(400, 380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._camera: Optional[AzureKinectCamera | CameraSimulator] = None
        self._frame = None
        self._streaming = False
        self._mode = "depth"
        self._status: str = "idle"  # idle | ready | no_camera | streaming
        self._item_name = "颈部前屈"
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_camera(self, camera: AzureKinectCamera | CameraSimulator) -> None:
        self._camera = camera

    def set_mode(self, mode: str) -> None:
        self._mode = mode

    def set_item(self, name: str) -> None:
        self._item_name = name
        self.update()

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
            # 静态预览：画人体示意图
            self._paint_body(p, w, h)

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

    def _paint_body(self, p: QPainter, w: int, h: int) -> None:
        """未启动相机时画人体侧面示意图。"""
        cx = w * 0.48
        top = h * 0.05
        body_h = h * 0.80

        # 头部
        head_r = body_h * 0.10
        head_cy = top + head_r
        p.setPen(QPen(QColor("#4a9aba"), 1))
        grad = QLinearGradient(int(cx - head_r), 0, int(cx + head_r), 0)
        grad.setColorAt(0.0, QColor("#1a3a5a"))
        grad.setColorAt(0.5, QColor("#2a6a9a"))
        grad.setColorAt(1.0, QColor("#1a3a5a"))
        p.setBrush(QBrush(grad))
        p.drawEllipse(int(cx - head_r), int(head_cy - head_r), int(head_r * 2), int(head_r * 2))

        # 躯干
        neck_top = head_cy + head_r
        neck_bottom = neck_top + body_h * 0.06
        torso_top = neck_bottom
        torso_bottom = torso_top + body_h * 0.40
        shoulder_w = body_h * 0.15
        waist_w = body_h * 0.12

        path = QPainterPath()
        path.moveTo(cx - shoulder_w, torso_top)
        path.cubicTo(cx - shoulder_w, torso_top + body_h * 0.08,
                     cx - waist_w, torso_top + body_h * 0.20,
                     cx - waist_w, torso_bottom)
        path.lineTo(cx + waist_w, torso_bottom)
        path.cubicTo(cx + waist_w, torso_top + body_h * 0.20,
                     cx + shoulder_w, torso_top + body_h * 0.08,
                     cx + shoulder_w, torso_top)
        path.closeSubpath()
        p.fillPath(path, QBrush(grad))
        p.setPen(QPen(QColor("#4a9aba"), 1))
        p.drawPath(path)

        # 脊柱线
        spine = QPainterPath()
        spine.moveTo(cx, neck_bottom + body_h * 0.01)
        spine.cubicTo(cx + body_h * 0.005, torso_top + body_h * 0.12,
                      cx - body_h * 0.005, torso_top + body_h * 0.28,
                      cx, torso_bottom - body_h * 0.02)
        p.setPen(QPen(QColor("#f6e05e"), 2))
        p.drawPath(spine)

        # 椎骨点
        p.setBrush(QBrush(QColor("#f6e05e")))
        for i in range(10):
            sy = neck_bottom + body_h * 0.02 + i * (body_h * 0.035)
            sx = cx + math.sin(i * 0.3) * (body_h * 0.005)
            p.drawEllipse(int(sx) - 2, int(sy) - 2, 4, 4)

        # 角度弧线
        arc_cx = int(cx)
        arc_cy = int(neck_bottom + body_h * 0.02)
        arc_r = int(body_h * 0.12)
        p.setPen(QPen(QColor("#ea5064"), 2))
        p.drawArc(arc_cx - arc_r, arc_cy - arc_r, arc_r * 2, arc_r * 2, -30 * 16, -60 * 16)

        # 角度标注
        p.setPen(QColor("white"))
        font = p.font()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        p.drawText(arc_cx + arc_r + 8, arc_cy - arc_r // 2, "0° → 最大主动角度")

        # C7 标注
        c7_y = int(neck_bottom + body_h * 0.02)
        p.setPen(QPen(QColor("#ea5064"), 2))
        p.drawEllipse(cx - 4, c7_y - 4, 8, 8)
        p.setPen(QColor("white"))
        font.setPointSize(9)
        p.setFont(font)
        p.drawText(cx + 12, c7_y + 4, "C7 体表代理点")

        # 蓝色竖线参考
        p.setPen(QPen(QColor("#3a9adf"), 1))
        p.drawLine(int(cx), int(head_cy - head_r * 1.5), int(cx), int(torso_bottom + body_h * 0.05))


class StatusDot(QWidget):
    """绿色/灰色状态圆点。"""

    def __init__(self, color: str = "#48bb78", parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(12, 12)
        self._color = QColor(color)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QBrush(self._color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(1, 1, 10, 10)
        p.end()


# ============================================================
#  主页面
# ============================================================

class JointRomPage(QWidget):
    """关节活动度检测页面。"""

    start_detection = Signal()
    back_to_previous = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.user: User | None = None
        self.assessment: AssessmentSession | None = None
        self._current_idx = 0
        self._item_buttons: list[ItemButton] = []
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
        self.preview.set_camera(self._camera)

    def _do_camera_check(self) -> bool:
        if self._camera is None:
            return False
        try:
            ok = self._camera.open()
            if ok:
                self._camera.close()
            return ok
        except Exception as e:
            logger.warning("关节活动度摄像头自检异常: %s", e)
            return False

    def do_showEvent(self) -> None:
        """页面被显示时自检摄像头。"""
        result = self._do_camera_check()
        if result:
            self.preview._status = "ready"
            self.cam_dot.set_color("#48bb78")
            self.cam_status_label.setText("相机已连接")
            self.cam_status_label.setStyleSheet(f"color:#48bb78; font-size:13px; font-weight:600;")
        else:
            self.preview._status = "no_camera"
            self.cam_dot.set_color("#e53e3e")
            self.cam_status_label.setText("相机未连接")
            self.cam_status_label.setStyleSheet(f"color:#e53e3e; font-size:13px; font-weight:600;")
        self.preview.update()

    def do_hideEvent(self) -> None:
        """页面被隐藏时释放摄像头。"""
        self.preview.stop()
        if self._camera and self._camera.is_open:
            self._camera.close()

    # ---- UI 构建 ----
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 16, 28, 16)
        root.setSpacing(12)

        # ---- 信息栏 ----
        info_bar = QFrame()
        info_bar.setStyleSheet(f"background:{BACKGROUND}; border-radius:3px;")
        info_lay = QHBoxLayout(info_bar)
        info_lay.setContentsMargins(14, 10, 14, 10)

        self.info_label = QLabel("当前检测对象：-- / --    检测模块：关节活动度")
        self.info_label.setStyleSheet(f"color:{TEXT}; font-size:14px;")
        info_lay.addWidget(self.info_label)
        info_lay.addStretch()

        self.progress_label = QLabel("已完成 0 / 18")
        self.progress_label.setStyleSheet(f"color:{TEXT}; font-size:14px;")
        info_lay.addWidget(self.progress_label)
        info_lay.addSpacing(20)

        self.save_label = QLabel("未保存")
        self.save_label.setStyleSheet(f"color:{PINK}; font-size:14px; font-weight:600;")
        info_lay.addWidget(self.save_label)

        root.addWidget(info_bar)

        # ---- 三栏布局 ----
        body = QHBoxLayout()
        body.setSpacing(16)

        body.addWidget(self._build_item_list(), 2)
        body.addWidget(self._build_center(), 4)
        body.addWidget(self._build_settings(), 2)

        root.addLayout(body, 1)

    # ---- 左栏 ----
    def _build_item_list(self) -> QWidget:
        frame = QFrame()
        frame.setStyleSheet(
            "QFrame { background:white; border:1px solid #e8e8e8; border-radius:6px; }"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(6)

        title = QLabel("检测项目")
        title.setStyleSheet(f"color:{TEXT}; font-size:16px; font-weight:700;")
        layout.addWidget(title)

        hint = QLabel("共18项 · 向下滚动查看全部项目")
        hint.setStyleSheet(
            "background:#fff8e6; color:#b8860b; border:1px solid #f0e0a0; "
            "border-radius:3px; font-size:11px; padding:4px 8px;"
        )
        layout.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { border:none; background:transparent; }"
            "QScrollBar:vertical { width:6px; background:#f5f5f5; }"
            "QScrollBar::handle:vertical { background:#ccc; border-radius:3px; min-height:20px; }"
        )
        list_widget = QWidget()
        list_layout = QVBoxLayout(list_widget)
        list_layout.setContentsMargins(0, 4, 0, 4)
        list_layout.setSpacing(3)

        for i, name in enumerate(_ROM_ITEMS):
            btn = ItemButton(f"  {name}")
            btn.clicked.connect(lambda _, idx=i: self._select_item(idx))
            self._item_buttons.append(btn)
            list_layout.addWidget(btn)
        list_layout.addStretch()

        scroll.setWidget(list_widget)
        layout.addWidget(scroll, 1)
        return frame

    # ---- 中栏 ----
    def _build_center(self) -> QWidget:
        frame = QFrame()
        frame.setStyleSheet(
            "QFrame { background:white; border:1px solid #e8e8e8; border-radius:6px; }"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.item_title = QLabel(_ROM_ITEMS[0])
        self.item_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.item_title.setStyleSheet(f"color:{TEXT}; font-size:20px; font-weight:700;")
        layout.addWidget(self.item_title)

        self.preview = CameraPreviewWidget(frame)
        layout.addWidget(self.preview, 1)

        self.guidance = QLabel(_ITEM_GUIDANCE[_ROM_ITEMS[0]])
        self.guidance.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.guidance.setStyleSheet(
            f"color:{TEXT}; font-size:13px; "
            f"background:#f8f9fa; border-radius:4px; padding:10px;"
        )
        self.guidance.setWordWrap(True)
        layout.addWidget(self.guidance)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.start_btn = QPushButton("开始检测")
        self.start_btn.setFixedSize(140, 44)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setStyleSheet(
            "QPushButton { background:#ea5064; color:white; font-weight:700; "
            "border:none; border-radius:6px; font-size:16px; }"
            "QPushButton:hover { background:#d94459; }"
        )
        self.start_btn.clicked.connect(self._on_start)
        btn_row.addWidget(self.start_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        return frame

    # ---- 右栏 ----
    def _build_settings(self) -> QWidget:
        frame = QFrame()
        frame.setStyleSheet(
            "QFrame { background:white; border:1px solid #e8e8e8; border-radius:6px; }"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("本次设置")
        title.setStyleSheet(f"color:{TEXT}; font-size:16px; font-weight:700;")
        layout.addWidget(title)

        # 侧别
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        lbl1 = QLabel("侧别")
        lbl1.setFixedWidth(60)
        lbl1.setStyleSheet(f"color:{TEXT}; font-size:13px;")
        row1.addWidget(lbl1)
        self.side_combo = QComboBox()
        self.side_combo.addItems(["不分侧", "左侧", "右侧"])
        self.side_combo.setFixedHeight(34)
        self.side_combo.setStyleSheet(self._combo_style())
        row1.addWidget(self.side_combo, 1)
        layout.addLayout(row1)

        # 重复次数
        row2 = QHBoxLayout()
        row2.setSpacing(10)
        lbl2 = QLabel("重复次数")
        lbl2.setFixedWidth(60)
        lbl2.setStyleSheet(f"color:{TEXT}; font-size:13px;")
        row2.addWidget(lbl2)
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["3次", "1次", "2次", "5次"])
        self.repeat_combo.setFixedHeight(34)
        self.repeat_combo.setStyleSheet(self._combo_style())
        row2.addWidget(self.repeat_combo, 1)
        layout.addLayout(row2)

        # 取值方式
        row3 = QHBoxLayout()
        row3.setSpacing(10)
        lbl3 = QLabel("取值方式")
        lbl3.setFixedWidth(60)
        lbl3.setStyleSheet(f"color:{TEXT}; font-size:13px;")
        row3.addWidget(lbl3)
        self.value_combo = QComboBox()
        self.value_combo.addItems(["最大值", "平均值", "中位数"])
        self.value_combo.setFixedHeight(34)
        self.value_combo.setStyleSheet(self._combo_style())
        row3.addWidget(self.value_combo, 1)
        layout.addLayout(row3)

        layout.addSpacing(8)

        # 相机状态（动态更新）
        cam_row = QHBoxLayout()
        cam_row.setSpacing(8)
        self.cam_dot = StatusDot("#ccc")
        cam_row.addWidget(self.cam_dot)
        self.cam_status_label = QLabel("尚未检测")
        self.cam_status_label.setStyleSheet(f"color:{MUTED}; font-size:13px;")
        cam_row.addWidget(self.cam_status_label)
        cam_row.addStretch()
        layout.addLayout(cam_row)

        # 采集状态
        collect_row = QHBoxLayout()
        collect_row.setSpacing(8)
        collect_dot = StatusDot("#ccc")
        collect_row.addWidget(collect_dot)
        collect_label = QLabel("尚未采集")
        collect_label.setStyleSheet(f"color:{MUTED}; font-size:13px;")
        collect_row.addWidget(collect_label)
        collect_row.addStretch()
        layout.addLayout(collect_row)

        layout.addSpacing(10)

        note = QLabel("角度范围 0°~180°，显示值按四舍五入取整；原始值需保留。")
        note.setWordWrap(True)
        note.setStyleSheet(
            f"color:{MUTED}; font-size:12px; background:#f8f9fa; "
            f"border-radius:4px; padding:8px 10px;"
        )
        layout.addWidget(note)

        layout.addStretch()
        return frame

    def _combo_style(self) -> str:
        return (
            "QComboBox { background:white; border:1px solid #d0d0d0; border-radius:4px; "
            "padding:0 10px; font-size:13px; color:#303437; }"
            "QComboBox:focus { border:1px solid #ea5064; }"
            "QComboBox::drop-down { border:none; width:24px; }"
            "QComboBox::down-arrow { image:none; border-left:4px solid transparent; "
            "border-right:4px solid transparent; border-top:5px solid #888; }"
        )

    # ---- 交互 ----
    def _select_item(self, idx: int) -> None:
        if idx < 0 or idx >= len(_ROM_ITEMS):
            return
        self._current_idx = idx
        name = _ROM_ITEMS[idx]
        for i, btn in enumerate(self._item_buttons):
            btn.set_active(i == idx)
        self.item_title.setText(name)
        self.guidance.setText(_ITEM_GUIDANCE.get(name, ""))
        self.preview.set_item(name)

    def _on_start(self) -> None:
        """点击开始检测 → 启动相机画面。"""
        ok = self.preview.start()
        if ok:
            self.cam_dot.set_color("#48bb78")
            self.cam_status_label.setText("采集中…")
            self.cam_status_label.setStyleSheet(f"color:#48bb78; font-size:13px; font-weight:600;")
        self.start_detection.emit()

    def set_context(self, user: User | None, assessment: AssessmentSession | None) -> None:
        self.user = user
        self.assessment = assessment
        if user and assessment:
            self.info_label.setText(
                f"当前检测对象：{user.patient_no} / {user.name}    "
                f"检测模块：关节活动度"
            )
        else:
            self.info_label.setText(
                "当前检测对象：-- / --    检测模块：关节活动度"
            )
