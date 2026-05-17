"""
NavWidget —— 导航罗盘。

圆形刻度盘 + CRS/HDG 指针 + 方位箭头 + 偏航偏差条。
"""

import math
from PyQt5.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsLineItem, QGraphicsTextItem,
)
from PyQt5.QtGui import QPen, QColor, QFont, QPainter, QPolygonF, QBrush
from PyQt5.QtCore import Qt, QPointF


class NavWidget(QGraphicsView):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setSceneRect(-270, -270, 540, 540)
        self.setBackgroundBrush(QColor("black"))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)

        self._radius = 216
        self._heading = 0
        self._heading_bug = 0
        self._bearing = 0

        self._draw_compass()
        self._draw_labels()
        self._draw_pointer()
        self._draw_crs_arrow()
        self._draw_heading_bug()
        self._draw_bearing_arrow()
        self._draw_deviation_bar()
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    # ─── 罗盘刻度 ───

    def _draw_compass(self):
        r = self._radius
        for deg in range(0, 360, 3):
            rad = math.radians(deg - 90)
            xo = math.cos(rad) * r
            yo = math.sin(rad) * r
            is_major = (deg % 30 == 0)
            ratio = 0.88 if is_major else 0.95
            xi, yi = ratio * xo, ratio * yo
            pen = QPen(Qt.white, 2 if is_major else 1)
            line = QGraphicsLineItem(xi, yi, xo, yo)
            line.setPen(pen)
            self.scene.addItem(line)

            if is_major:
                lbl = QGraphicsTextItem(str(deg if deg else 0))
                lbl.setDefaultTextColor(Qt.white)
                lbl.setFont(QFont("Arial", 10))
                lbl.setPos(0.7 * xo - 10, 0.7 * yo - 10)
                self.scene.addItem(lbl)

        # 内圈虚线
        self.scene.addEllipse(
            -r * 0.6, -r * 0.6, r * 1.2, r * 1.2,
            QPen(Qt.white, 1, Qt.DashLine),
        )

    # ─── 标签 ───

    def _draw_labels(self):
        self._crs_text = QGraphicsTextItem("CRS 000")
        self._crs_text.setDefaultTextColor(QColor("lime"))
        self._crs_text.setFont(QFont("Courier", 16, QFont.Bold))
        self._crs_text.setPos(-240, -240)
        self.scene.addItem(self._crs_text)

        self._hdg_text = QGraphicsTextItem("HDG 000")
        self._hdg_text.setDefaultTextColor(QColor("magenta"))
        self._hdg_text.setFont(QFont("Courier", 16, QFont.Bold))
        self._hdg_text.setPos(120, -240)
        self.scene.addItem(self._hdg_text)

    # ─── 指针 / 箭头 ───

    def _draw_pointer(self):
        r = self._radius
        self._pointer = QGraphicsLineItem(0, -r, 0, r)
        self._pointer.setPen(QPen(QColor("lime"), 3))
        self._pointer.setZValue(1)
        self.scene.addItem(self._pointer)

    def _draw_crs_arrow(self):
        r = self._radius
        poly = QPolygonF([
            QPointF(0, -r), QPointF(-10, -r + 20), QPointF(10, -r + 20),
        ])
        self._crs_arrow = self.scene.addPolygon(poly, QPen(QColor("lime"), 2), QBrush(Qt.NoBrush))
        self._crs_arrow.setZValue(2)

    def _draw_heading_bug(self):
        r = self._radius
        bug = r * 0.95
        self._hdg_line = QGraphicsLineItem(0, -bug, 0, -bug + 25)
        self._hdg_line.setPen(QPen(QColor("magenta"), 2))
        self._hdg_line.setZValue(3)
        self.scene.addItem(self._hdg_line)

        tri = QPolygonF([
            QPointF(0, -bug), QPointF(-6, -bug + 10), QPointF(6, -bug + 10),
        ])
        self._hdg_arrow = self.scene.addPolygon(
            tri, QPen(QColor("magenta")), QBrush(QColor("magenta")),
        )
        self._hdg_arrow.setZValue(3)

    def _draw_bearing_arrow(self):
        r = self._radius
        length = r * 0.95
        self._brg_lines = []
        for dx in (-4, 4):
            line = QGraphicsLineItem(dx, -length, dx, -length + 35)
            line.setPen(QPen(Qt.white, 2))
            line.setZValue(4)
            self.scene.addItem(line)
            self._brg_lines.append(line)

        tri = QPolygonF([
            QPointF(0, -length), QPointF(-6, -length + 12), QPointF(6, -length + 12),
        ])
        self._brg_arrow = self.scene.addPolygon(tri, QPen(Qt.white), QBrush(Qt.white))
        self._brg_arrow.setZValue(4)

    def _draw_deviation_bar(self):
        self._dev_bar = QGraphicsLineItem(-30, 0, 30, 0)
        self._dev_bar.setPen(QPen(QColor("lime"), 4))
        self._dev_bar.setZValue(5)
        self.scene.addItem(self._dev_bar)

    # ─── 外部接口 ───

    def set_heading(self, angle):
        self._heading = angle % 360
        self._crs_text.setPlainText(f"CRS {int(self._heading):03d}")
        self._pointer.setRotation(self._heading)
        self._crs_arrow.setRotation(self._heading)
        self._update_arrows()

    def set_heading_bug(self, angle):
        self._heading_bug = angle % 360
        self._hdg_text.setPlainText(f"HDG {int(angle):03d}")
        self._update_arrows()

    def set_bearing(self, angle):
        self._bearing = angle % 360
        self._update_arrows()

    def set_deviation(self, value):
        self._dev_bar.setPos(max(-1.0, min(1.0, value)) * 30, 0)

    def set_distance(self, dme):
        pass  # DME 文字已移除

    def _update_arrows(self):
        diff_hdg = self._heading - self._heading_bug
        diff_brg = self._heading - self._bearing
        self._hdg_line.setRotation(diff_hdg)
        self._hdg_arrow.setRotation(diff_hdg)
        for line in self._brg_lines:
            line.setRotation(diff_brg)
        self._brg_arrow.setRotation(diff_brg)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)
