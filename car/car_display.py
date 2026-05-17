"""
CombinedDisplayPlaceholder —— 无人车车体俯视图 + 四轮旋转显示。
加载 car_body.jpg 和 wheel.jpg，根据轮角实时旋转车轮图像。
"""

import os
from PyQt5.QtWidgets import QWidget
from PyQt5.QtGui import QPixmap, QPainter
from PyQt5.QtCore import Qt, QRect


class CarDisplayWidget(QWidget):
    """车体俯视图：显示车身 + 四个可旋转车轮 + 角度/速度标注。"""

    # 四个轮子在车身图片上的相对位置 (x_ratio, y_ratio)
    WHEEL_POSITIONS = [
        (0.18, 0.25),  # 前左
        (0.82, 0.25),  # 前右
        (0.18, 0.75),  # 后左
        (0.82, 0.75),  # 后右
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 600)

        self.wheel_angles = [0.0, 0.0, 0.0, 0.0]
        self.wheel_speeds = [0.0, 0.0, 0.0, 0.0]

        # 加载图片（相对于本文件所在目录）
        _dir = os.path.dirname(os.path.abspath(__file__))
        self._car_pixmap = self._load_pixmap(os.path.join(_dir, "car_body.jpg"))
        self._wheel_pixmap = self._load_pixmap(os.path.join(_dir, "wheel.jpg"))

    @staticmethod
    def _load_pixmap(path):
        if os.path.exists(path):
            pm = QPixmap(path)
            if not pm.isNull():
                return pm
        return None

    # ─── 外部接口 ───

    def set_wheel_angle(self, index, angle):
        self.wheel_angles[index] = angle
        self.update()

    def set_wheel_speed(self, index, speed):
        self.wheel_speeds[index] = speed
        self.update()

    # ─── 绘制 ───

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()

        if not self._car_pixmap or not self._wheel_pixmap:
            p.drawText(rect, Qt.AlignCenter, "无法加载 car_body.jpg 或 wheel.jpg")
            return

        # 缩放车身
        scaled_car = self._car_pixmap.scaled(
            rect.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        car_x = (rect.width() - scaled_car.width()) // 2
        car_y = (rect.height() - scaled_car.height()) // 2

        # 缩放车轮
        ww = int(scaled_car.width() * 0.15)
        wh = int(scaled_car.height() * 0.20)
        scaled_wheel = self._wheel_pixmap.scaled(
            ww, wh, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        hw, hh = scaled_wheel.width() // 2, scaled_wheel.height() // 2

        # 绘制车轮（在车身下方）
        for i, (rx, ry) in enumerate(self.WHEEL_POSITIONS):
            cx = car_x + int(scaled_car.width() * rx)
            cy = car_y + int(scaled_car.height() * ry)
            p.save()
            p.translate(cx, cy)
            p.rotate(self.wheel_angles[i])
            p.drawPixmap(-hw, -hh, scaled_wheel)
            p.restore()

        # 绘制车身
        p.drawPixmap(car_x, car_y, scaled_car)

        # 标注文字
        p.setPen(Qt.yellow)
        font = p.font()
        font.setBold(True)
        font.setPointSize(12)
        p.setFont(font)

        tw, th = 90, 50
        for i, (rx, ry) in enumerate(self.WHEEL_POSITIONS):
            cx = car_x + int(scaled_car.width() * rx)
            cy = car_y + int(scaled_car.height() * ry)
            text = f"{self.wheel_angles[i]:.1f}°"
            if i % 2 == 0:  # 左轮 → 文字在左
                tx = cx - hw - tw - 10
                align = Qt.AlignRight | Qt.AlignVCenter
            else:            # 右轮 → 文字在右
                tx = cx + hw + 10
                align = Qt.AlignLeft | Qt.AlignVCenter
            p.drawText(QRect(tx, cy - th // 2, tw, th), align, text)
