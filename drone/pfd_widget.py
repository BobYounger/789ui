"""
PFDWidget —— 主飞行显示器 (Primary Flight Display)。

基于 QGraphicsView/Scene 实现，包含：
  - ADI (姿态指示器): 蓝天/棕地 + 俯仰刻度 + 横滚旋转
  - 空速条 (左侧): 滚动刻度 + 中央数字窗
  - 高度条 (右侧): 滚动刻度 + 中央数字窗
  - 航向指示 (底部): 数字显示
"""

import math
from PyQt5.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsRectItem,
    QGraphicsLineItem, QGraphicsTextItem, QGraphicsItemGroup,
    QGraphicsPathItem,
)
from PyQt5.QtGui import QBrush, QColor, QPen, QTransform, QFont, QPainter, QPolygonF
from PyQt5.QtCore import Qt, QPointF


class PFDWidget(QGraphicsView):

    # ─── 布局参数 ───
    ADI_CENTER     = (0, 0)
    AIRSPEED_CENTER = (-250, 0)
    ALTITUDE_CENTER = (250, 0)
    HEADING_CENTER  = (0, 150)
    HEADING_RADIUS  = 150
    ADI_W, ADI_H    = 300, 338
    TAPE_W, TAPE_H  = 144, 400

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHints(QPainter.Antialiasing)
        self.setSceneRect(-225, -225, 450, 450)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setBackgroundBrush(QColor("black"))
        for policy in (Qt.ScrollBarAlwaysOff,):
            self.setHorizontalScrollBarPolicy(policy)
            self.setVerticalScrollBarPolicy(policy)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)

        self._pitch = 0
        self._roll = 0

        self._init_adi()
        self._init_airspeed()
        self._init_altitude()
        self._init_heading()
        self.setHeading(0)
        self._add_masks()
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    # ═══════════════════════════════════════════
    #  ADI (Attitude Director Indicator)
    # ═══════════════════════════════════════════

    def _init_adi(self):
        cx, cy = self.ADI_CENTER
        w, h = self.ADI_W, self.ADI_H
        scale = 3.75  # 像素/度

        # 裁剪矩形
        clip = QGraphicsRectItem(cx - w // 2, cy - h // 2, w, h)
        clip.setPen(QPen(Qt.NoPen))
        clip.setBrush(QBrush(Qt.black))
        self.scene.addItem(clip)

        self._adi_group = self.scene.createItemGroup([])
        self._adi_group.setParentItem(clip)

        # 天空 / 地面
        sky = QGraphicsRectItem(cx - w // 2, cy - h, w, h)
        sky.setBrush(QBrush(QColor("#3399ff")))
        self._adi_group.addToGroup(sky)

        ground = QGraphicsRectItem(cx - w // 2, cy, w, h)
        ground.setBrush(QBrush(QColor("#996633")))
        self._adi_group.addToGroup(ground)

        # 地平线
        horizon = QGraphicsLineItem(cx - w // 2, cy, cx + w // 2, cy)
        horizon.setPen(QPen(Qt.magenta, 2))
        self._adi_group.addToGroup(horizon)

        # 俯仰刻度
        pitch_grp = self.scene.createItemGroup([])
        pitch_grp.setParentItem(self._adi_group)
        for i in range(-16, 17):
            angle = i * 2.5
            if angle == 0:
                continue
            y = cy - angle * scale
            if i % 4 == 0:
                length, is_major = 180, True
            elif i % 2 == 0:
                length, is_major = 120, False
            else:
                length, is_major = 60, False

            line = QGraphicsLineItem(cx - length / 2, y, cx + length / 2, y)
            line.setPen(QPen(Qt.white, 2.25))
            pitch_grp.addToGroup(line)

            if is_major:
                for dx, _ in [(-length / 2 - 24, Qt.AlignRight),
                              (length / 2 + 3, Qt.AlignLeft)]:
                    txt = QGraphicsTextItem(f"{int(abs(angle))}")
                    txt.setFont(QFont("Courier", 15))
                    txt.setDefaultTextColor(Qt.white)
                    txt.setPos(cx + dx, y - 7.5)
                    pitch_grp.addToGroup(txt)

        # 十字线
        for args in [(cx, cy - 30, cx, cy + 30), (cx - 30, cy, cx + 30, cy)]:
            line = QGraphicsLineItem(*args)
            line.setPen(QPen(Qt.magenta, 3))
            self.scene.addItem(line)

        # 边框
        frame = QGraphicsRectItem(cx - w // 2, cy - h // 2, w, h)
        frame.setPen(QPen(Qt.white, 2.25))
        frame.setBrush(QBrush(Qt.NoBrush))
        self.scene.addItem(frame)

    # ═══════════════════════════════════════════
    #  空速条
    # ═══════════════════════════════════════════

    def _init_airspeed(self):
        cx, cy = self.AIRSPEED_CENTER
        major, minor, ppk = 30, 6, 2.0
        rng_px = 1200
        rng_kt = int(rng_px / ppk / 2)

        # 背景
        self.scene.addItem(self._gray_bg(cx - 80, cy - 200, self.TAPE_W, self.TAPE_H))

        self._as_group = self.scene.createItemGroup([])
        self._as_major = []
        self._as_all = []

        for i in range(-rng_kt, rng_kt + 1, minor):
            y = cy - i * ppk
            if i % major == 0:
                line = QGraphicsLineItem(cx - 40, y, cx - 10, y)
                line.setPen(QPen(Qt.white, 3))
                txt = QGraphicsTextItem()
                txt.setFont(QFont("Courier", 16))
                txt.setDefaultTextColor(Qt.white)
                txt.setPos(cx - 85, y - 10)
                self._as_group.addToGroup(line)
                self._as_group.addToGroup(txt)
                self._as_major.append((i, txt, line))
                self._as_all.append((i, line, txt))
            else:
                line = QGraphicsLineItem(cx - 30, y, cx - 10, y)
                line.setPen(QPen(Qt.gray, 2))
                self._as_group.addToGroup(line)
                self._as_all.append((i, line, None))

        # 中央数字
        self._as_text = QGraphicsTextItem("000")
        self._as_text.setFont(QFont("Courier", 16, QFont.Bold))
        self._as_text.setDefaultTextColor(Qt.white)
        self._as_text.setPos(cx + 5, cy - 10)
        self.scene.addItem(self._as_text)

        # 箭头
        arrow = QPolygonF([
            QPointF(cx - 10, cy), QPointF(cx + 5, cy - 8), QPointF(cx + 5, cy + 8),
        ])
        self.scene.addPolygon(arrow, QPen(Qt.yellow, 2), QBrush(Qt.yellow)).setZValue(10)

    def setAirspeed(self, val):
        major, ppk = 30, 2.0
        self._as_text.setPlainText(f"{int(val):03d}")
        self._as_group.setTransform(QTransform().translate(0, (val % major) * ppk))
        base = int(val // major) * major
        for rel, txt, line in self._as_major:
            dv = base + rel
            txt.setPlainText(f"{max(0, dv):03d}")
        for rel, line, txt in self._as_all:
            dv = base + rel
            vis = abs(dv - val) <= 80 and dv >= 0
            line.setVisible(vis)
            if txt:
                txt.setVisible(vis)

    # ═══════════════════════════════════════════
    #  高度条
    # ═══════════════════════════════════════════

    def _init_altitude(self):
        cx, cy = self.ALTITUDE_CENTER
        major, minor, ppf = 20, 4, 2.0
        rng_px = 800
        rng_ft = int(rng_px / ppf / 2)

        self.scene.addItem(self._gray_bg(cx - 60, cy - 200, self.TAPE_W, self.TAPE_H))

        self._alt_group = self.scene.createItemGroup([])
        self._alt_major = []
        self._alt_all = []

        for i in range(-rng_ft, rng_ft + 1, minor):
            y = cy - i * ppf
            if i % major == 0:
                line = QGraphicsLineItem(cx + 10, y, cx + 40, y)
                line.setPen(QPen(Qt.white, 3))
                txt = QGraphicsTextItem()
                txt.setFont(QFont("Courier", 16))
                txt.setDefaultTextColor(Qt.white)
                txt.setPos(cx + 45, y - 10)
                self._alt_group.addToGroup(line)
                self._alt_group.addToGroup(txt)
                self._alt_major.append((i, txt, line))
                self._alt_all.append((i, line, txt))
            else:
                line = QGraphicsLineItem(cx + 10, y, cx + 30, y)
                line.setPen(QPen(Qt.gray, 2))
                self._alt_group.addToGroup(line)
                self._alt_all.append((i, line, None))

        self._alt_text = QGraphicsTextItem("000")
        self._alt_text.setFont(QFont("Courier", 16, QFont.Bold))
        self._alt_text.setDefaultTextColor(Qt.white)
        self._alt_text.setPos(cx - 50, cy - 10)
        self.scene.addItem(self._alt_text)

        arrow = QPolygonF([
            QPointF(cx + 10, cy), QPointF(cx - 5, cy - 8), QPointF(cx - 5, cy + 8),
        ])
        self.scene.addPolygon(arrow, QPen(Qt.yellow, 2), QBrush(Qt.yellow)).setZValue(10)

    def setAltitude(self, val):
        major, ppf = 20, 2.0
        self._alt_text.setPlainText(f"{int(val):02d}")
        self._alt_group.setTransform(QTransform().translate(0, (val % major) * ppf))
        base = int(val // major) * major
        for rel, txt, line in self._alt_major:
            dv = base + rel
            txt.setPlainText(f"{max(0, dv):03d}")
        for rel, line, txt in self._alt_all:
            dv = base + rel
            vis = abs(dv - val) <= 80 and dv >= 0
            line.setVisible(vis)
            if txt:
                txt.setVisible(vis)

    # ═══════════════════════════════════════════
    #  航向
    # ═══════════════════════════════════════════

    def _init_heading(self):
        cx, cy = self.HEADING_CENTER
        r = self.HEADING_RADIUS

        self._hdg_marks = QGraphicsItemGroup()
        self.scene.addItem(self._hdg_marks)
        self._hdg_marks.setPos(cx, cy)

        self._hdg_text = QGraphicsTextItem("000")
        self._hdg_text.setFont(QFont("Courier", 16, QFont.Bold))
        self._hdg_text.setDefaultTextColor(Qt.white)
        self._hdg_text.setPos(cx - 20, cy - 30)
        self.scene.addItem(self._hdg_text)

        pointer = QGraphicsLineItem(cx, cy - r + 5, cx, cy - r + 25)
        pointer.setPen(QPen(Qt.red, 4))
        self.scene.addItem(pointer)

    def setHeading(self, val):
        val = int(val) % 360
        self._hdg_text.setPlainText(f"{val:03d}")

    # ═══════════════════════════════════════════
    #  姿态更新
    # ═══════════════════════════════════════════

    def setPitch(self, pitch):
        self._pitch = pitch
        self._update_adi()

    def setRoll(self, roll):
        self._roll = roll
        self._update_adi()

    def _update_adi(self):
        cx, cy = self.ADI_CENTER
        t = QTransform()
        t.translate(cx, cy)
        t.rotate(-self._roll)
        t.translate(0, -self._pitch * 3.75)
        t.translate(-cx, -cy)
        self._adi_group.setTransform(t)

    # ═══════════════════════════════════════════
    #  遮罩
    # ═══════════════════════════════════════════

    def _add_masks(self):
        adi_cx, adi_cy = self.ADI_CENTER
        adi_l = adi_cx - self.ADI_W // 2
        adi_r = adi_cx + self.ADI_W // 2
        adi_t = adi_cy - self.ADI_H // 2
        adi_b = adi_cy + self.ADI_H // 2

        as_cx, as_cy = self.AIRSPEED_CENTER
        as_text_l = as_cx - 85 - 50
        as_bg_r = as_cx - 80 + self.TAPE_W

        al_cx, al_cy = self.ALTITUDE_CENTER
        al_bg_l = al_cx - 60
        al_text_r = al_cx + 45 + 50

        hd_cx, hd_cy = self.HEADING_CENTER
        hd_b = hd_cy + self.HEADING_RADIUS

        sr = self.sceneRect()

        def _mask(x, y, w, h):
            m = QGraphicsRectItem(x, y, w, h)
            m.setBrush(QBrush(QColor("black")))
            m.setPen(QPen(Qt.NoPen))
            m.setZValue(1000)
            self.scene.addItem(m)

        # 顶部遮罩
        _mask(as_text_l, sr.top(), al_text_r - as_text_l, adi_t - sr.top())

        # 空速条与 ADI 之间
        if as_bg_r < adi_l:
            _mask(as_bg_r, adi_t, adi_l - as_bg_r, adi_b - adi_t)

        # ADI 与高度条之间
        if adi_r < al_bg_l:
            _mask(adi_r, adi_t, al_bg_l - adi_r, adi_b - adi_t)

        # ADI 底部到航向底部
        overall_l = min(as_text_l, adi_l)
        overall_r = max(al_text_r, adi_r)
        _mask(overall_l, adi_b, overall_r - overall_l, hd_b - adi_b)

        # 底部遮罩
        _mask(sr.left(), hd_b, sr.width(), sr.bottom() - hd_b)

    # ─── 工具 ───

    @staticmethod
    def _gray_bg(x, y, w, h):
        bg = QGraphicsRectItem(x, y, w, h)
        bg.setBrush(QBrush(QColor("#555555")))
        return bg

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)
