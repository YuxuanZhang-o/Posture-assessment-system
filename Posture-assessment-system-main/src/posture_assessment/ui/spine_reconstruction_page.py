"""脊柱三维重建与分析页面 —— 5 个标签页：三维表面 / 深度热图 / 等高线 / 横断面 / 旋转。"""

from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from posture_assessment.models import AssessmentSession, User
from posture_assessment.ui.theme import BACKGROUND, BORDER, MUTED, PINK, TEXT


# ============================================================
#  工具组件
# ============================================================

_TAB_NAMES = ["三维表面", "深度热图", "等高线", "横断面", "旋转"]


class TabBar(QWidget):
    """自定义标签栏，匹配截图样式。"""

    tab_changed = Signal(int)

    def __init__(self, names: list[str], parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self._buttons: list[QPushButton] = []
        self._current = 0
        for i, name in enumerate(names):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setChecked(i == 0)
            btn.setFixedHeight(34)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._style(True if i == 0 else False))
            btn.clicked.connect(lambda _, idx=i: self._select(idx))
            self._buttons.append(btn)
            layout.addWidget(btn)
        layout.addStretch()

    def _style(self, active: bool) -> str:
        if active:
            return (
                "QPushButton { background:#ea5064; color:white; border:none; "
                "border-radius:3px; font-size:13px; padding:6px 18px; font-weight:600; }"
            )
        return (
            "QPushButton { background:white; color:#555; border:1px solid #cfd3d5; "
            "border-radius:3px; font-size:13px; padding:6px 18px; }"
            "QPushButton:hover { background:#f2f3f4; }"
        )

    def _select(self, idx: int) -> None:
        if idx == self._current:
            return
        self._current = idx
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == idx)
            btn.setStyleSheet(self._style(i == idx))
        self.tab_changed.emit(idx)

    @property
    def current(self) -> int:
        return self._current


class MetricRow(QFrame):
    """单行指标：标签 + 值。"""

    def __init__(self, label: str, value: str, parent: QWidget | None = None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(8)
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color:{TEXT}; font-size:13px;")
        row.addWidget(lbl)
        row.addStretch()
        val = QLabel(value)
        val.setStyleSheet(f"color:{TEXT}; font-size:13px; font-weight:600;")
        row.addWidget(val)


class InfoPanel(QFrame):
    """右侧指标面板。"""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(
            "QFrame#panel { background:white; border:1px solid #cfd3d5; border-radius:4px; }"
        )
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(18, 16, 18, 16)
        self._layout.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet(f"color:{TEXT}; font-size:16px; font-weight:700;")
        self._layout.addWidget(t)
        self._layout.addSpacing(8)

    def add_row(self, label: str, value: str) -> None:
        self._layout.addWidget(MetricRow(label, value))

    def add_section(self, title: str) -> None:
        self._layout.addSpacing(10)
        t = QLabel(title)
        t.setStyleSheet(f"color:{PINK}; font-size:13px; font-weight:700;")
        self._layout.addWidget(t)

    def add_note(self, text: str) -> None:
        self._layout.addSpacing(8)
        note = QLabel(text)
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{MUTED}; font-size:12px;")
        self._layout.addWidget(note)

    def add_stretch(self) -> None:
        self._layout.addStretch()

# ============================================================
#  Tab 1 — 三维表面
# ============================================================


class _SurfaceCanvas(QWidget):
    """三维表面模拟渲染。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0b0f12"))

        plot_l = int(w * 0.08)
        plot_r = int(w * 0.72)
        plot_t = int(h * 0.06)
        plot_b = int(h * 0.90)
        plot_w = plot_r - plot_l
        plot_h = plot_b - plot_t

        p.setPen(QPen(QColor("#1a2228"), 1))
        for i in range(6):
            y = plot_t + int(plot_h * i / 5)
            p.drawLine(plot_l, y, plot_r, y)
        for i in range(8):
            x = plot_l + int(plot_w * i / 7)
            p.drawLine(x, plot_t, x, plot_b)

        p.setPen(QColor("#7a8a9a"))
        font = p.font()
        font.setPointSize(8)
        p.setFont(font)
        for i, lbl in enumerate(["0", "100", "200", "300", "400", "500"]):
            y = plot_b - int(plot_h * i / 5)
            p.drawText(plot_l - 30, y + 4, lbl)
        p.drawText(plot_l - 42, plot_t + int(plot_h * 0.5), "Z")
        for i, lbl in enumerate(["0", "50", "100", "150", "200", "250", "300", "350"]):
            x = plot_l + int(plot_w * i / 7)
            p.drawText(x - 8, plot_b + 16, lbl)
        for i, lbl in enumerate(["0", "100", "200", "300", "400", "500"]):
            y = plot_b - int(plot_h * i / 5)
            p.drawText(plot_r + 6, y + 4, lbl)
        p.drawText(plot_r + 22, plot_t + int(plot_h * 0.5), "Y")

        cx = (plot_l + plot_r) * 0.5
        shoulder_w = plot_w * 0.22
        waist_w = plot_w * 0.14
        body_top = plot_t + plot_h * 0.08
        body_bot = plot_t + plot_h * 0.92

        body = QPainterPath()
        body.moveTo(cx - shoulder_w, body_top)
        body.cubicTo(cx - shoulder_w, body_top + plot_h * 0.25,
                     cx - waist_w, body_top + plot_h * 0.50,
                     cx - waist_w, body_bot)
        body.lineTo(cx + waist_w, body_bot)
        body.cubicTo(cx + waist_w, body_top + plot_h * 0.50,
                     cx + shoulder_w, body_top + plot_h * 0.25,
                     cx + shoulder_w, body_top)
        body.closeSubpath()
        p.fillPath(body, QBrush(QColor(30, 80, 120, 70)))
        p.setPen(QPen(QColor("#3a8aaa"), 1))
        p.drawPath(body)

        p.setPen(QPen(QColor("#3a8aaa"), 0.5))
        for i in range(1, 20):
            frac = i / 20
            y = body_top + (body_bot - body_top) * frac
            hw = shoulder_w - (shoulder_w - waist_w) * frac * 0.8
            p.drawLine(int(cx - hw), int(y), int(cx + hw), int(y))

        sym_left_pts = []
        sym_right_pts = []
        for i in range(100):
            frac = i / 99
            y = body_top + (body_bot - body_top) * frac
            hw = shoulder_w - (shoulder_w - waist_w) * frac * 0.8
            offset_x = math.sin(frac * math.pi * 1.5) * waist_w * 0.15
            sym_left_pts.append((cx - hw * 0.35 + offset_x, y))
            sym_right_pts.append((cx + hw * 0.35 + offset_x, y))

        p.setPen(QPen(QColor("#3a9adf"), 2))
        path_l = QPainterPath()
        for i, (x, y) in enumerate(sym_left_pts):
            if i == 0:
                path_l.moveTo(x, y)
            else:
                path_l.lineTo(x, y)
        p.drawPath(path_l)

        p.setPen(QPen(QColor("#e8903a"), 2))
        path_r = QPainterPath()
        for i, (x, y) in enumerate(sym_right_pts):
            if i == 0:
                path_r.moveTo(x, y)
            else:
                path_r.lineTo(x, y)
        p.drawPath(path_r)

        fit_left_pts = []
        fit_right_pts = []
        for i in range(100):
            frac = i / 99
            y = body_top + (body_bot - body_top) * frac
            hw = shoulder_w - (shoulder_w - waist_w) * frac * 0.8
            offset_x = math.sin(frac * math.pi * 1.5) * waist_w * 0.15
            dx = math.sin(frac * math.pi * 2) * waist_w * 0.08
            fit_left_pts.append((cx - hw * 0.35 + offset_x + dx, y))
            fit_right_pts.append((cx + hw * 0.35 + offset_x - dx, y))

        dash_pen = QPen(QColor("#3a9adf"), 1.5)
        dash_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(dash_pen)
        path_fl = QPainterPath()
        for i, (x, y) in enumerate(fit_left_pts):
            if i == 0:
                path_fl.moveTo(x, y)
            else:
                path_fl.lineTo(x, y)
        p.drawPath(path_fl)

        dash_pen2 = QPen(QColor("#e8903a"), 1.5)
        dash_pen2.setStyle(Qt.PenStyle.DashLine)
        p.setPen(dash_pen2)
        path_fr = QPainterPath()
        for i, (x, y) in enumerate(fit_right_pts):
            if i == 0:
                path_fr.moveTo(x, y)
            else:
                path_fr.lineTo(x, y)
        p.drawPath(path_fr)

        lx, ly = plot_l + 8, plot_b - 80
        p.setPen(QColor("#bbb"))
        font.setPointSize(8)
        p.setFont(font)
        entries = [
            ("对称线-左", QColor("#3a9adf"), False),
            ("对称线-右", QColor("#e8903a"), False),
            ("拟合曲线-左", QColor("#3a9adf"), True),
            ("拟合曲线-右", QColor("#e8903a"), True),
        ]
        for i, (name, col, dashed) in enumerate(entries):
            y = ly + i * 18
            pen = QPen(col, 2)
            if dashed:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(lx, y, lx + 24, y)
            p.setPen(QColor("#ccc"))
            p.drawText(lx + 30, y + 4, name)

        p.end()


class SurfaceTab(QWidget):
    """三维表面标签页。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        self.canvas = _SurfaceCanvas()
        root.addWidget(self.canvas, 3)

        panel = InfoPanel("分析指标")
        panel.add_row("偏差角", "2.4°")
        panel.add_row("脊柱弯曲度", "12.8 mm")
        panel.add_row("表面旋转角", "3.1°")
        panel.add_row("冠状面Cobb角", "8.6°")
        panel.add_row("矢状面Cobb角", "15.2°")
        panel.add_row("表面偏移量", "4.3 mm")
        panel.add_stretch()
        root.addWidget(panel, 1)

# ============================================================
#  Tab 2 — 深度热图
# ============================================================


class _HeatmapCanvas(QWidget):
    """深度热图模拟渲染。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0b0f12"))

        cx, top = w * 0.40, h * 0.08
        torso_h = h * 0.78
        shoulder_w = w * 0.26
        waist_w = w * 0.14

        path = QPainterPath()
        path.moveTo(cx - shoulder_w, top + h * 0.08)
        path.cubicTo(cx - shoulder_w, top + h * 0.22, cx - waist_w, top + h * 0.38,
                     cx - waist_w, top + torso_h)
        path.lineTo(cx + waist_w, top + torso_h)
        path.cubicTo(cx + waist_w, top + h * 0.38, cx + shoulder_w, top + h * 0.22,
                     cx + shoulder_w, top + h * 0.08)
        path.closeSubpath()
        p.setPen(QPen(QColor("#2a3a4a"), 1))
        p.setClipPath(path)

        body_top_y = top + h * 0.08
        body_bot_y = top + torso_h
        grad = QLinearGradient(0, body_top_y, 0, body_bot_y)
        grad.setColorAt(0.0, QColor("#0044cc"))
        grad.setColorAt(0.15, QColor("#0088dd"))
        grad.setColorAt(0.3, QColor("#00bbcc"))
        grad.setColorAt(0.45, QColor("#22cc44"))
        grad.setColorAt(0.6, QColor("#88cc00"))
        grad.setColorAt(0.75, QColor("#cccc00"))
        grad.setColorAt(0.88, QColor("#ee8800"))
        grad.setColorAt(1.0, QColor("#ee2200"))
        p.fillRect(int(cx - shoulder_w), int(body_top_y),
                    int(shoulder_w * 2), int(body_bot_y - body_top_y), QBrush(grad))

        p.setClipping(False)
        p.setPen(QPen(QColor("#2a4a5a"), 1.2))
        p.drawPath(path)

        spine = QPainterPath()
        spine.moveTo(cx, top + h * 0.18)
        spine.cubicTo(cx + w * 0.008, top + h * 0.35,
                      cx - w * 0.008, top + h * 0.55,
                      cx, top + h * 0.78)
        p.setPen(QPen(QColor("white"), 2))
        p.drawPath(spine)

        bar_x = int(w * 0.78)
        bar_y = int(h * 0.10)
        bar_w = 28
        bar_h = int(h * 0.55)
        bar_grad = QLinearGradient(0, bar_y + bar_h, 0, bar_y)
        bar_grad.setColorAt(0.0, QColor("#0000ff"))
        bar_grad.setColorAt(0.2, QColor("#00ccff"))
        bar_grad.setColorAt(0.4, QColor("#00ff00"))
        bar_grad.setColorAt(0.6, QColor("#ffff00"))
        bar_grad.setColorAt(0.8, QColor("#ff8800"))
        bar_grad.setColorAt(1.0, QColor("#ff0000"))
        p.setPen(QPen(QColor("#555"), 1))
        p.setBrush(QBrush(bar_grad))
        p.drawRect(bar_x, bar_y, bar_w, bar_h)

        p.setPen(QColor("#ccc"))
        font = p.font()
        font.setPointSize(9)
        p.setFont(font)
        p.drawText(bar_x - 4, bar_y - 8, "深度热图")

        font.setPointSize(8)
        p.setFont(font)
        for i, val in enumerate(["600", "500", "400", "300", "200", "100", "0"]):
            y = bar_y + int(bar_h * i / 6)
            p.drawText(bar_x + bar_w + 6, y + 4, val)

        p.end()


class HeatmapTab(QWidget):
    """深度热图标签页。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        self.canvas = _HeatmapCanvas()
        root.addWidget(self.canvas, 3)

        panel = InfoPanel("分析指标")
        panel.add_row("偏差角", "2.4°")
        panel.add_row("脊柱弯曲度", "12.8 mm")
        panel.add_row("表面旋转角", "3.1°")
        panel.add_row("冠状面Cobb角", "8.6°")
        panel.add_row("矢状面Cobb角", "15.2°")
        panel.add_row("表面偏移量", "4.3 mm")
        panel.add_stretch()
        root.addWidget(panel, 1)

# ============================================================
#  Tab 3 — 等高线
# ============================================================


class _ContourCanvas(QWidget):
    """等高线模拟渲染。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0b0f12"))

        cx, top = w * 0.40, h * 0.08
        torso_h = h * 0.78
        shoulder_w = w * 0.26
        waist_w = w * 0.14

        body_path = QPainterPath()
        body_path.moveTo(cx - shoulder_w, top + h * 0.08)
        body_path.cubicTo(cx - shoulder_w, top + h * 0.22, cx - waist_w, top + h * 0.38,
                          cx - waist_w, top + torso_h)
        body_path.lineTo(cx + waist_w, top + torso_h)
        body_path.cubicTo(cx + waist_w, top + h * 0.38, cx + shoulder_w, top + h * 0.22,
                          cx + shoulder_w, top + h * 0.08)
        body_path.closeSubpath()

        grad = QLinearGradient(cx - shoulder_w, 0, cx + shoulder_w, 0)
        grad.setColorAt(0.0, QColor("#0a1e3a"))
        grad.setColorAt(0.3, QColor("#102844"))
        grad.setColorAt(0.5, QColor("#163050"))
        grad.setColorAt(0.7, QColor("#102844"))
        grad.setColorAt(1.0, QColor("#0a1e3a"))
        p.fillPath(body_path, QBrush(grad))
        p.setPen(QPen(QColor("#2a5a7a"), 1))
        p.drawPath(body_path)

        contour_depths = [15, 20, 25, 30, 35, 40]
        body_top_y = top + h * 0.08
        body_bot_y = top + torso_h
        body_h = body_bot_y - body_top_y

        p.setClipPath(body_path)
        for idx, depth in enumerate(contour_depths):
            ratio = idx / (len(contour_depths) - 1)
            y = body_top_y + body_h * (0.08 + ratio * 0.84)

            hw_at_y = shoulder_w
            frac_from_top = (y - body_top_y) / body_h
            if frac_from_top > 0.3:
                t = (frac_from_top - 0.3) / 0.7
                hw_at_y = shoulder_w - (shoulder_w - waist_w) * t

            blue_val = 160 + idx * 18
            green_val = 100 + idx * 22
            red_val = 40 + idx * 15
            pen = QPen(QColor(red_val, green_val, blue_val), 1.2)
            p.setPen(pen)

            contour_path = QPainterPath()
            for ix in range(0, 200):
                t_x = ix / 199
                x = cx - hw_at_y + hw_at_y * 2 * t_x
                wave = math.sin(t_x * math.pi * 3 + idx * 0.5) * 2
                if ix == 0:
                    contour_path.moveTo(x, y + wave)
                else:
                    contour_path.lineTo(x, y + wave)
            p.drawPath(contour_path)

        p.setClipping(False)

        for idx, depth in enumerate(contour_depths):
            ratio = idx / (len(contour_depths) - 1)
            y = body_top_y + body_h * (0.08 + ratio * 0.84)
            hw_at_y = shoulder_w
            frac_from_top = (y - body_top_y) / body_h
            if frac_from_top > 0.3:
                t = (frac_from_top - 0.3) / 0.7
                hw_at_y = shoulder_w - (shoulder_w - waist_w) * t

            font = p.font()
            font.setPointSize(8)
            p.setFont(font)
            p.setPen(QColor("#aabbcc"))
            p.drawText(int(cx + hw_at_y + 6), int(y + 4), str(depth))

        p.setPen(QPen(QColor("#ea5064"), 2))
        p.drawLine(int(cx), int(body_top_y), int(cx), int(body_bot_y))

        p.end()


class ContourTab(QWidget):
    """等高线标签页。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        self.canvas = _ContourCanvas()
        root.addWidget(self.canvas, 3)

        panel = InfoPanel("分析指标")
        panel.add_row("偏差角", "2.4°")
        panel.add_row("脊柱弯曲度", "12.8 mm")
        panel.add_row("表面旋转角", "3.1°")
        panel.add_row("冠状面Cobb角", "8.6°")
        panel.add_row("矢状面Cobb角", "15.2°")
        panel.add_row("表面偏移量", "4.3 mm")
        panel.add_stretch()
        root.addWidget(panel, 1)

# ============================================================
#  Tab 4 — 横断面
# ============================================================


class _CrossSectionCanvas(QWidget):
    """横断面模拟渲染。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(400, 350)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0b0f12"))

        lw = w * 0.38
        cx_l = lw * 0.5
        top_l = h * 0.08
        torso_h_l = h * 0.72
        sw = lw * 0.35
        ww = lw * 0.18

        body = QPainterPath()
        body.moveTo(cx_l - sw, top_l + h * 0.08)
        body.cubicTo(cx_l - sw, top_l + h * 0.22, cx_l - ww, top_l + h * 0.38,
                     cx_l - ww, top_l + torso_h_l)
        body.lineTo(cx_l + ww, top_l + torso_h_l)
        body.cubicTo(cx_l + ww, top_l + h * 0.38, cx_l + sw, top_l + h * 0.22,
                     cx_l + sw, top_l + h * 0.08)
        body.closeSubpath()
        grad = QLinearGradient(cx_l - sw, 0, cx_l + sw, 0)
        grad.setColorAt(0.0, QColor("#1a3a5a"))
        grad.setColorAt(0.5, QColor("#2a6a8a"))
        grad.setColorAt(1.0, QColor("#1a3a5a"))
        p.fillPath(body, QBrush(grad))
        p.setPen(QPen(QColor("#4a9aba"), 1))
        p.drawPath(body)

        t8_y = top_l + h * 0.35
        p.setPen(QPen(QColor("#ea5064"), 2))
        p.drawLine(int(cx_l - sw - 10), int(t8_y), int(cx_l + sw + 10), int(t8_y))
        p.setPen(QColor("white"))
        font = p.font()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        p.drawText(int(cx_l - 25), int(t8_y - 12), "T8 层位")

        chart_l = lw + w * 0.06
        chart_r = w - w * 0.04
        chart_t = h * 0.08
        chart_b = h * 0.82
        chart_w = chart_r - chart_l
        chart_h = chart_b - chart_t

        p.setPen(QPen(QColor("#2a3a4a"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(int(chart_l), int(chart_t), int(chart_w), int(chart_h))

        p.setPen(QPen(QColor("#1a2a3a"), 1))
        for i in range(1, 4):
            y = chart_t + chart_h * i / 4
            p.drawLine(int(chart_l), int(y), int(chart_r), int(y))
        for i in range(1, 6):
            x = chart_l + chart_w * i / 6
            p.drawLine(int(x), int(chart_t), int(x), int(chart_b))

        p.setPen(QColor("#888"))
        font.setPointSize(8)
        font.setBold(False)
        p.setFont(font)
        for i, lbl in enumerate(["-180", "-120", "-60", "0", "60", "120", "180"]):
            x = chart_l + chart_w * i / 6
            p.drawText(int(x - 12), int(chart_b + 16), lbl)

        for i, lbl in enumerate(["0", "20", "40", "60"]):
            y = chart_b - chart_h * i / 3
            p.drawText(int(chart_l - 30), int(y + 4), lbl)

        blue_path = QPainterPath()
        for i in range(120):
            t = i / 119
            x = chart_l + chart_w * t
            angle = (t - 0.5) * 2 * math.pi
            y_val = chart_b - chart_h * (0.20 + 0.55 * math.exp(-((angle - 0.3) ** 2) / 0.7))
            if i == 0:
                blue_path.moveTo(x, y_val)
            else:
                blue_path.lineTo(x, y_val)
        p.setPen(QPen(QColor("#3a9adf"), 2))
        p.drawPath(blue_path)

        orange_path = QPainterPath()
        for i in range(120):
            t = i / 119
            x = chart_l + chart_w * t
            angle = (t - 0.5) * 2 * math.pi
            y_val = chart_b - chart_h * (0.20 + 0.55 * math.exp(-((angle + 0.3) ** 2) / 0.7))
            if i == 0:
                orange_path.moveTo(x, y_val)
            else:
                orange_path.lineTo(x, y_val)
        p.setPen(QPen(QColor("#f6a04a"), 2))
        p.drawPath(orange_path)

        p.setPen(QColor("#ea5064"))
        font.setPointSize(9)
        font.setBold(True)
        p.setFont(font)
        p.drawText(int(chart_l + chart_w * 0.55), int(chart_t + chart_h * 0.15),
                   "左右峰值差 6.2 mm")

        lx_legend = int(chart_l + chart_w * 0.55)
        ly_legend = int(chart_t + chart_h * 0.25)
        p.setPen(QPen(QColor("#3a9adf"), 2))
        p.drawLine(lx_legend, ly_legend, lx_legend + 20, ly_legend)
        p.setPen(QColor("#ccc"))
        font.setPointSize(8)
        font.setBold(False)
        p.setFont(font)
        p.drawText(lx_legend + 26, ly_legend + 4, "实测轮廓")

        p.setPen(QPen(QColor("#f6a04a"), 2))
        p.drawLine(lx_legend, ly_legend + 18, lx_legend + 20, ly_legend + 18)
        p.setPen(QColor("#ccc"))
        p.drawText(lx_legend + 26, ly_legend + 22, "镜像参考")

        p.end()


class CrossSectionTab(QWidget):
    """横断面标签页。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(10)
        self.canvas = _CrossSectionCanvas()
        left.addWidget(self.canvas, 1)

        level_row = QHBoxLayout()
        level_row.addStretch()
        self._level_buttons: list[QPushButton] = []
        for name in ["C7", "T4", "T8", "T12", "L3", "S1"]:
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setChecked(name == "T8")
            btn.setFixedHeight(30)
            btn.setStyleSheet(self._level_style(name == "T8"))
            btn.clicked.connect(lambda _, n=name: self._select_level(n))
            self._level_buttons.append(btn)
            level_row.addWidget(btn)
        level_row.addStretch()
        left.addLayout(level_row)
        root.addLayout(left, 2)

        panel = InfoPanel("横断面结果")
        panel.add_row("当前层位", "T8")
        panel.add_row("左右峰值差", "6.2 mm")
        panel.add_row("ATR体表代理", "3.4°")
        panel.add_row("截面宽度", "356 mm")
        panel.add_row("截面有效率", "96.8%")
        panel.add_row("层位定位置信", "0.88")
        panel.add_stretch()
        root.addWidget(panel, 1)

    def _level_style(self, active: bool) -> str:
        if active:
            return (
                "QPushButton { background:#ea5064; color:white; border:none; "
                "border-radius:3px; font-size:12px; padding:4px 12px; font-weight:600; }"
            )
        return (
            "QPushButton { background:white; color:#555; border:1px solid #cfd3d5; "
            "border-radius:3px; font-size:12px; padding:4px 12px; }"
            "QPushButton:hover { background:#f2f3f4; }"
        )

    def _select_level(self, name: str) -> None:
        for btn in self._level_buttons:
            is_active = btn.text() == name
            btn.setChecked(is_active)
            btn.setStyleSheet(self._level_style(is_active))

# ============================================================
#  Tab 5 — 旋转
# ============================================================


class _RotationCanvas(QWidget):
    """三维旋转模拟渲染。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0b0f12"))

        cx, top = w * 0.40, h * 0.08
        torso_h = h * 0.78
        shoulder_w = w * 0.26
        waist_w = w * 0.14

        path = QPainterPath()
        path.moveTo(cx - shoulder_w, top + h * 0.08)
        path.cubicTo(cx - shoulder_w, top + h * 0.22, cx - waist_w, top + h * 0.38,
                     cx - waist_w, top + torso_h)
        path.lineTo(cx + waist_w, top + torso_h)
        path.cubicTo(cx + waist_w, top + h * 0.38, cx + shoulder_w, top + h * 0.22,
                     cx + shoulder_w, top + h * 0.08)
        path.closeSubpath()
        grad = QLinearGradient(cx - shoulder_w, 0, cx + shoulder_w, 0)
        grad.setColorAt(0.0, QColor("#1a3a5a"))
        grad.setColorAt(0.5, QColor("#2a6a8a"))
        grad.setColorAt(1.0, QColor("#1a3a5a"))
        p.fillPath(path, QBrush(grad))
        p.setPen(QPen(QColor("#4a9aba"), 1))
        p.drawPath(path)

        spine = QPainterPath()
        spine.moveTo(cx, top + h * 0.18)
        spine.cubicTo(cx + w * 0.01, top + h * 0.35, cx - w * 0.01, top + h * 0.55,
                      cx, top + h * 0.78)
        p.setPen(QPen(QColor("#f6e05e"), 2.5))
        p.drawPath(spine)

        arc_cx = cx
        arc_cy = int(top + h * 0.45)
        arc_r = int(shoulder_w * 0.8)
        p.setPen(QPen(QColor("#f6a04a"), 2))
        p.drawArc(arc_cx - arc_r, arc_cy - arc_r, arc_r * 2, arc_r * 2,
                  30 * 16, 120 * 16)

        p.setPen(QPen(QColor("#4adac0"), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(int(cx), int(top + h * 0.15), int(cx), int(top + torso_h + h * 0.02))

        p.setPen(QColor("#ddd"))
        font = p.font()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        p.drawText(int(cx - 30), int(top + h * 0.40), "拖拽旋转")

        p.setPen(QColor("#9ca3af"))
        font.setPointSize(9)
        font.setBold(False)
        p.setFont(font)
        p.drawText(self.rect().adjusted(10, 0, -10, -10),
                   Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignCenter,
                   "背面 + 双侧深度")

        p.end()


class RotationTab(QWidget):
    """三维旋转标签页。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        self.canvas = _RotationCanvas()
        root.addWidget(self.canvas, 3)

        panel = InfoPanel("旋转视图状态")
        panel.add_row("当前预设", "自由视角")
        panel.add_row("Yaw", "-18°")
        panel.add_row("Pitch", "+6°")
        panel.add_row("Zoom", "125%")
        panel.add_row("网格精度", "2.3 mm")
        panel.add_row("模型质量", "94%")
        panel.add_stretch()
        root.addWidget(panel, 1)

# ============================================================
#  主页面
# ============================================================


class SpineReconstructionPage(QWidget):
    """脊柱三维重建与分析页面。"""

    back_to_collection = Signal()
    view_results = Signal()
    generate_report = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.user: User | None = None
        self.assessment: AssessmentSession | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(14)

        info_bar = QFrame()
        info_bar.setStyleSheet(f"background:{BACKGROUND}; border-radius:3px;")
        info_lay = QHBoxLayout(info_bar)
        info_lay.setContentsMargins(14, 10, 14, 10)
        self.info_label = QLabel("当前检测对象：-- / --    检测模块：脊柱评估")
        self.info_label.setStyleSheet(f"color:{TEXT}; font-size:14px;")
        info_lay.addWidget(self.info_label)
        info_lay.addStretch()
        self.status_label = QLabel("三维分析")
        self.status_label.setStyleSheet(f"color:{PINK}; font-size:14px; font-weight:600;")
        info_lay.addWidget(self.status_label)
        root.addWidget(info_bar)

        header = QHBoxLayout()
        title = QLabel("背部体表三维重建与对称线拟合")
        title.setObjectName("pageTitle")
        header.addWidget(title)
        header.addStretch()
        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet(f"color:{PINK}; font-size:14px; font-weight:600;")
        header.addWidget(self.progress_label)
        root.addLayout(header)

        subtitle = QLabel("点云去噪 → 局部表面拟合 → 18层对称分析 → 三次样条")
        subtitle.setStyleSheet(f"color:{MUTED}; font-size:14px;")
        root.addWidget(subtitle)

        self.tab_bar = TabBar(_TAB_NAMES)
        self.tab_bar.tab_changed.connect(self._switch_tab)
        root.addWidget(self.tab_bar)

        self.stack = QStackedWidget()
        self.stack.addWidget(SurfaceTab())    # 0
        self.stack.addWidget(HeatmapTab())    # 1
        self.stack.addWidget(ContourTab())    # 2
        self.stack.addWidget(CrossSectionTab())  # 3
        self.stack.addWidget(RotationTab())   # 4
        root.addWidget(self.stack, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        back_btn = QPushButton("返回采集")
        back_btn.setStyleSheet(
            "QPushButton { background:white; color:#555; border:1px solid #cfd3d5; "
            "border-radius:3px; min-height:40px; font-size:14px; padding:0 30px; }"
            "QPushButton:hover { background:#f2f3f4; }"
        )
        back_btn.clicked.connect(self.back_to_collection.emit)
        btn_row.addWidget(back_btn)

        report_btn = QPushButton("生成脊柱报告")
        report_btn.setStyleSheet(
            f"QPushButton {{ background:{PINK}; color:white; font-weight:600; "
            f"border:none; border-radius:3px; min-height:40px; font-size:14px; padding:0 30px; }}"
            f"QPushButton:hover {{ background:#d94459; }}"
        )
        report_btn.clicked.connect(self.generate_report.emit)
        btn_row.addWidget(report_btn)
        root.addLayout(btn_row)

    def _switch_tab(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)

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

    def set_progress(self, pct: int) -> None:
        """更新处理进度。"""
        if pct >= 100:
            self.progress_label.setText("")
            self.status_label.setText("三维分析")
        else:
            self.progress_label.setText(f"处理进度 {pct}%")
            self.status_label.setText("三维重建中")
