"""
共享自绘组件 —— 深色 HUD 风格。
导弹图标、发动机仪表、雷达、进度条等。
"""

import math
from PyQt5.QtWidgets import QWidget, QSizePolicy
from PyQt5.QtGui import QPainter, QPen, QBrush, QPolygonF, QColor, QRadialGradient
from PyQt5.QtCore import Qt, QPointF, QRect


# ─── HUD 配色 ───
_BG       = QColor("#0a0e14")
_BG_DARK  = QColor("#060a0f")
_BORDER   = QColor("#2a3a4a")
_CYAN     = QColor("#00e5ff")
_GREEN    = QColor("#00ff88")
_RED      = QColor("#ff2d55")
_BLUE     = QColor("#4da6ff")
_AMBER    = QColor("#ffc107")
_DIM      = QColor("#3a4a5a")
_TEXT     = QColor("#d0d8e8")


# ──────────────────────────────────────────────
#  导弹图标
# ──────────────────────────────────────────────
class MissileIcon(QWidget):
    """导弹图标，loaded=True 时填充青色发光，否则暗灰轮廓。"""

    def __init__(self, loaded=True, parent=None):
        super().__init__(parent)
        self._loaded = loaded
        self.setMinimumSize(36, 72)

    def setLoaded(self, loaded: bool):
        self._loaded = loaded
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, 0)

        if self._loaded:
            pen_color = _CYAN
            fill = QBrush(_CYAN.darker(150))
        else:
            pen_color = _DIM
            fill = QBrush(Qt.transparent)

        p.setPen(QPen(pen_color, 2))
        p.setBrush(fill)

        # 弹头
        p.drawPolygon(QPolygonF([
            QPointF(0, 5), QPointF(8, 20), QPointF(6, 25),
            QPointF(-6, 25), QPointF(-8, 20),
        ]))
        # 弹体
        p.drawRect(-6, 25, 12, 50)
        for y in (35, 45, 55):
            p.drawLine(-6, y, 6, y)
        # 尾翼
        p.drawPolygon(QPolygonF([
            QPointF(-6, 75), QPointF(-12, 85), QPointF(-8, 88),
            QPointF(-6, 82), QPointF(6, 82), QPointF(8, 88),
            QPointF(12, 85), QPointF(6, 75),
        ]))
        # 推进器
        p.setPen(QPen(_DIM, 1))
        p.drawEllipse(-3, 88, 6, 8)


# ──────────────────────────────────────────────
#  发动机仪表
# ──────────────────────────────────────────────
class ThrottleGauge(QWidget):
    """0~100 深色表盘仪表。"""

    ANGLE_START = -135
    ANGLE_SWEEP = 270

    def __init__(self, label="油门", parent=None):
        super().__init__(parent)
        self._value = 0
        self._label = label

    def setValue(self, value):
        self._value = max(0, min(100, value))
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        r = int((min(w, h) // 2 - 10) * 0.875)
        cx, cy = w / 2, h / 2

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(cx, cy)

        # 深色背景盘 + 渐变
        grad = QRadialGradient(0, 0, r)
        grad.setColorAt(0, QColor("#1a2030"))
        grad.setColorAt(1, QColor("#0a0e14"))
        p.setPen(QPen(_BORDER, 2))
        p.setBrush(QBrush(grad))
        p.drawEllipse(QPointF(0, 0), r, r)

        # 刻度
        for i in range(0, 101, 10):
            angle_rad = math.radians(self.ANGLE_START + i * self.ANGLE_SWEEP / 100)
            outer = QPointF(r * math.cos(angle_rad), r * math.sin(angle_rad))
            inner = QPointF((r - 10) * math.cos(angle_rad), (r - 10) * math.sin(angle_rad))
            color = _RED if i >= 80 else (_AMBER if i >= 60 else _CYAN)
            p.setPen(QPen(color, 2))
            p.drawLine(inner, outer)

        # 指针
        angle_rad = math.radians(self.ANGLE_START + self._value * self.ANGLE_SWEEP / 100)
        needle = QPointF(0.8 * r * math.cos(angle_rad), 0.8 * r * math.sin(angle_rad))
        needle_color = _RED if self._value >= 80 else (_AMBER if self._value >= 60 else _GREEN)
        p.setPen(QPen(needle_color, 3))
        p.drawLine(QPointF(0, 0), needle)

        # 中心圆点
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(_CYAN))
        p.drawEllipse(QPointF(0, 0), 4, 4)

        # 数值显示
        p.resetTransform()
        p.setPen(QPen(_CYAN))
        font = p.font()
        font.setPointSize(12)
        font.setFamily("Menlo")
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, f"{self._value:.0f}%")

        # 标签
        font.setPointSize(11)
        p.setFont(font)
        p.setPen(QPen(_TEXT))
        if "1" in self._label:
            align = Qt.AlignBottom | Qt.AlignLeft
        elif "2" in self._label:
            align = Qt.AlignBottom | Qt.AlignRight
        else:
            align = Qt.AlignBottom | Qt.AlignHCenter
        p.drawText(self.rect(), align, self._label)


# ──────────────────────────────────────────────
#  雷达显示
# ──────────────────────────────────────────────
class RadarWidget(QWidget):
    """深色圆形雷达图，支持敌军(红)和友军(蓝)目标。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._targets = []        # [(angle_deg, dist, type_str), ...]
        self._max_distance = 100.0
        self._red_count = 0
        self._blue_count = 0

    def setTargets(self, targets):
        """兼容旧接口: targets = [(angle, dist), ...] 默认 enemy"""
        self._targets = [(a, d, "enemy") for a, d in targets]
        self.update()

    def setAllTargets(self, targets):
        """新接口: targets = [(angle_deg, dist, type_str), ...]
        type_str: 'enemy' 或 'ally'"""
        self._targets = targets
        self.update()

    def setCounts(self, red: int, blue: int):
        self._red_count = red
        self._blue_count = blue
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        radius = int((min(w, h) // 2 - 10) * 1.05)
        p.translate(w / 2, h / 2)

        # 背景圆 (渐变)
        grad = QRadialGradient(0, 0, radius)
        grad.setColorAt(0, QColor("#0d1a0d"))
        grad.setColorAt(1, QColor("#050a05"))
        p.setBrush(QBrush(grad))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(0, 0), radius, radius)

        # 同心圆 (暗绿虚线)
        p.setPen(QPen(QColor("#1a3a1a"), 1, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        for frac in (1 / 3, 2 / 3):
            r = int(radius * frac)
            p.drawEllipse(QPointF(0, 0), r, r)

        # 外框
        p.setPen(QPen(_GREEN.darker(150), 2))
        p.drawEllipse(QPointF(0, 0), radius, radius)

        # 径向线
        p.setPen(QPen(QColor("#1a3a1a"), 1))
        for deg in range(0, 360, 30):
            rad = math.radians(deg)
            p.drawLine(QPointF(0, 0), QPointF(radius * math.cos(rad), radius * math.sin(rad)))

        # 主方向线
        p.setPen(QPen(QColor("#2a5a2a"), 1))
        for deg in (0, 90, 180, 270):
            rad = math.radians(deg)
            p.drawLine(QPointF(0, 0), QPointF(radius * math.cos(rad), radius * math.sin(rad)))

        # 目标点（敌军红点、友军蓝点）
        for item in self._targets:
            if len(item) == 3:
                angle_deg, dist, ttype = item
            else:
                angle_deg, dist = item
                ttype = "enemy"

            norm = min(dist, self._max_distance) / self._max_distance
            rad = math.radians(angle_deg)
            pos = QPointF(norm * radius * math.cos(rad), norm * radius * math.sin(rad))

            if ttype == "ally":
                glow_color = QColor(77, 166, 255, 60)
                dot_color = _BLUE
            else:
                glow_color = QColor(255, 45, 85, 60)
                dot_color = _RED

            # 外发光
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(glow_color))
            p.drawEllipse(pos, 8, 8)
            # 实心
            p.setBrush(QBrush(dot_color))
            p.drawEllipse(pos, 4, 4)

        # 红蓝计数
        p.resetTransform()
        font = p.font()
        font.setPointSize(13)
        font.setBold(True)
        font.setFamily("Menlo")
        p.setFont(font)
        margin = 10
        y = h - margin
        p.setPen(QPen(_RED))
        p.drawText(margin, y, f"RED {self._red_count}")
        p.setPen(QPen(_BLUE))
        text = f"BLU {self._blue_count}"
        p.drawText(w - p.fontMetrics().width(text) - margin, y, text)


# ──────────────────────────────────────────────
#  信号强度条
# ──────────────────────────────────────────────
class SignalStrengthBar(QWidget):
    """纵向能量条 (0.0 ~ 1.0)。"""

    def __init__(self, level=0.8, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(30)
        self.setMaximumWidth(40)
        self._level = level

    def setLevel(self, level):
        self._level = max(0.0, min(1.0, level))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        margin = 10
        bw = self.width() - 2 * margin
        bh = self.height() - 2 * margin

        p.setPen(QPen(_BORDER, 1))
        p.setBrush(QBrush(_BG_DARK))
        p.drawRect(margin, margin, bw, bh)

        fill_h = int(bh * self._level)
        p.setBrush(QBrush(_GREEN))
        p.drawRect(margin, margin + bh - fill_h, bw, fill_h)


# ──────────────────────────────────────────────
#  竖向分节进度条
# ──────────────────────────────────────────────
class VerticalProgressBar(QWidget):
    """分节显示的竖向进度条，深色 HUD 风格。"""

    def __init__(self, label="Progress", min_val=0, max_val=100,
                 current_val=0, bar_color=Qt.green, text_color=Qt.white,
                 segments=10, parent=None):
        super().__init__(parent)
        self._label = label
        self._min_val = min_val
        self._max_val = max_val
        self._current_val = current_val
        self._bar_color = bar_color
        self._text_color = _TEXT
        self._segments = segments
        self.setMinimumWidth(50)
        self.setMaximumWidth(90)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

    def setValue(self, value):
        self._current_val = max(self._min_val, min(self._max_val, value))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        margin, label_h, gap = 5, 22, 6

        bar_rect = QRect(
            rect.x() + margin, rect.y() + label_h + margin,
            rect.width() - 2 * margin, rect.height() - label_h - 2 * margin,
        )

        # 活跃节数
        rng = self._max_val - self._min_val
        active = 0 if rng == 0 else int(
            (self._current_val - self._min_val) / rng * self._segments
        )

        seg_h = (bar_rect.height() - (self._segments - 1) * gap) // self._segments
        for i in range(self._segments):
            seg_y = bar_rect.y() + bar_rect.height() - (i + 1) * (seg_h + gap)
            seg_rect = QRect(bar_rect.x(), seg_y, bar_rect.width(), seg_h)
            if i < active:
                p.setBrush(QBrush(QColor(self._bar_color)))
                p.setPen(QPen(QColor(self._bar_color).lighter(130), 1))
            else:
                p.setBrush(QBrush(QColor("#0d1117")))
                p.setPen(QPen(_DIM, 1))
            p.drawRoundedRect(seg_rect, 2, 2)

        # 标签
        font = p.font()
        font.setPointSize(12)
        font.setFamily("Menlo")
        font.setBold(True)
        p.setFont(font)
        p.setPen(QPen(_CYAN))
        p.drawText(QRect(rect.x(), rect.y(), rect.width(), label_h), Qt.AlignCenter, self._label)

        # 底部数值
        font.setBold(False)
        font.setPointSize(10)
        p.setFont(font)
        p.setPen(QPen(self._text_color))
        p.drawText(
            QRect(rect.x(), rect.y() + rect.height() - 18, rect.width(), 18),
            Qt.AlignCenter, f"{active}/{self._segments}",
        )


# ──────────────────────────────────────────────
#  水平进度条
# ──────────────────────────────────────────────
class CustomProgressBar(QWidget):
    """水平进度条，深色 HUD 风格。"""

    def __init__(self, label="Progress", min_val=0, max_val=100,
                 current_val=0, bar_color=Qt.green, text_color=Qt.white,
                 parent=None):
        super().__init__(parent)
        self._label = label
        self._min_val = min_val
        self._max_val = max_val
        self._current_val = current_val
        self._bar_color = bar_color
        self._text_color = _TEXT
        self.setMinimumHeight(30)
        self.setMaximumHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setValue(self, value):
        self._current_val = max(self._min_val, min(self._max_val, value))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        margin = 5
        rect = self.rect()
        bar = QRect(rect.x() + margin, rect.y() + margin,
                    rect.width() - 2 * margin, rect.height() - 2 * margin)

        # 背景
        p.setPen(QPen(_BORDER, 1))
        p.setBrush(QBrush(QColor("#0d1117")))
        p.drawRoundedRect(bar, 3, 3)

        # 填充
        rng = self._max_val - self._min_val
        ratio = 0 if rng == 0 else (self._current_val - self._min_val) / rng
        fill = QRect(bar.x(), bar.y(), int(bar.width() * ratio), bar.height())
        p.setBrush(QBrush(QColor(self._bar_color)))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(fill, 3, 3)

        # 文字
        p.setPen(QPen(self._text_color))
        font = p.font()
        font.setPointSize(10)
        font.setBold(True)
        font.setFamily("Menlo")
        p.setFont(font)
        p.drawText(bar, Qt.AlignCenter, f"{self._label}: {self._current_val:.1f}%")
