"""
无人机控制界面 —— 继承 BaseMainWindow。

与无人车的差异：
  1. 中心显示区为 PFD + NAV (飞行仪表 + 导航罗盘)
  2. 控制面板无四轮角度项，但控件回调会联动 PFD/NAV
  3. JSON 轮询后无阿克曼计算
"""

import sys
import os

from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QSizePolicy, QLabel
from PyQt5.QtCore import Qt

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from jiemian.common.base_window import BaseMainWindow
from .pfd_widget import PFDWidget
from .nav_widget import NavWidget


class DroneMainWindow(BaseMainWindow):

    def __init__(self):
        self._pfd = None
        self._nav = None
        super().__init__(title="无人机控制面板")

        # 无人机同时显示「战斗全重」和「载荷全重」，合并到一行
        self.weight_all_label.setText("<b>战斗全重：</b>--　　<b>载荷全重：</b>--")

    # ─── 子类实现：控制项列表 ───

    def _build_control_items(self):
        config = self._load_json() or {}
        return [
            ("纬度 [°]",       -90,  90,  config.get("lat", 0.0),      self._on_lat),
            ("经度 [°]",       -180, 180,  config.get("lon", 0.0),      self._on_lon),
            ("高度 [m]",        0,   10000, 499,                         self._on_alt),
            ("方向 [°]",        0,   360,   config.get("heading", 0),    self._on_heading),
            ("速度 [km/h]",      0,   2000,  config.get("speed", 0),      self._on_speed),
            ("加速度 [m/s²]",  -10,  10,    0.0,                         self._on_accel),
            ("横滚角 [°]",     -180, 180,  -2.3,                         self._on_roll),
            ("俯仰角 [°]",     -90,  90,    1.7,                         self._on_pitch),
            ("吊舱方位角 [°]", -180, 180,   45.6,                        self._on_gimbal_yaw),
            ("吊舱俯仰角 [°]", -90,  90,  -12.4,                        self._on_gimbal_pitch),
        ]

    # ─── 子类实现：中心组件 (PFD + NAV 上下排列) ───

    def _build_center_widget(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        self._pfd = PFDWidget()
        self._nav = NavWidget()
        for w in (self._pfd, self._nav):
            w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        layout.addWidget(self._pfd)
        layout.addWidget(self._nav)
        return container, None

    # ─── 控件回调 ───

    def _on_lat(self, v):           pass
    def _on_lon(self, v):           pass

    def _on_alt(self, v):
        self._pfd.setAltitude(v)

    def _on_heading(self, v):
        v = v % 360
        self._pfd.setHeading(v)
        self._nav.set_heading(v)

    def _on_speed(self, v):
        self._pfd.setAirspeed(v)

    def _on_accel(self, v):         pass

    def _on_roll(self, v):
        self._pfd.setRoll(v)

    def _on_pitch(self, v):
        self._pfd.setPitch(v)

    def _on_gimbal_yaw(self, v):    pass
    def _on_gimbal_pitch(self, v):  pass

    # ─── JSON 轮询后更新战斗全重 + 载荷全重 ───

    def _on_json_updated(self, data):
        # 战斗全重 + 载荷全重
        w_all = data.get("weight_all")
        w_load = data.get("weight_load")
        part1 = f"<b>战斗全重：</b>{w_all} kg" if w_all is not None else "<b>战斗全重：</b>--"
        part2 = f"<b>载荷全重：</b>{w_load} kg" if w_load is not None else "<b>载荷全重：</b>--"
        self.weight_all_label.setText(f"{part1}　　{part2}")

        # 下一航向 → NAV HDG bug
        next_hdg = data.get("next_heading")
        if next_hdg is not None and self._nav:
            self._nav.set_heading_bug(float(next_hdg))


# ─── 入口 ───

if __name__ == "__main__":
    # 固定 DPI 策略，防止 macOS Retina 下分辨率跳变
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    win = DroneMainWindow()
    win.showFullScreen()
    sys.exit(app.exec_())
