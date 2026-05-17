"""
无人车控制界面 —— 继承 BaseMainWindow。

与无人机的差异：
  1. 中心显示区为车体俯视图 (CarDisplayWidget)
  2. 控制面板额外包含四轮角度 SpinBox
  3. JSON 轮询时通过阿克曼模型计算轮角/轮速
"""

import math
import sys

from PyQt5.QtWidgets import QApplication, QSizePolicy
from PyQt5.QtCore import Qt

# 把项目根目录加入 sys.path，使 jiemian 包可被导入
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from jiemian.common.base_window import BaseMainWindow
from .car_display import CarDisplayWidget
from .ackermann_model import AckermannModel


class CarMainWindow(BaseMainWindow):
    MISSILE_COUNT = 4

    def __init__(self):
        self._car_display = None          # 先置空，_build_center_widget 会填充
        self._ackermann = AckermannModel(L=0.6, W=0.4)
        super().__init__(title="无人车控制面板")

    # ─── 子类实现：控制项列表 ───

    def _build_control_items(self):
        config = self._load_json() or {}
        return [
            ("纬度 [°]",      -90,  90,  config.get("lat", 40.0),     self._on_lat),
            ("经度 [°]",      -180, 180,  config.get("lon", 116.0),    self._on_lon),
            ("高度 [m]",       0,   10000, 500,                         self._on_alt),
            ("方向 [°]",       0,   360,   config.get("heading", 0),    self._on_heading),
            ("速度 [km/h]",     0,   2000,  config.get("speed", 20),     self._on_speed),
            ("加速度 [m/s²]", -10,  10,    0.0,                         self._on_accel),
            ("横滚角 [°]",    -180, 180,   0.0,                         self._on_roll),
            ("俯仰角 [°]",    -90,  90,    0.0,                         self._on_pitch),
            ("吊舱方位角 [°]",-180, 180,   0.0,                         self._on_gimbal_yaw),
            ("吊舱俯仰角 [°]",-90, 90,    0.0,                         self._on_gimbal_pitch),
            ("前左轮角度 [°]", -45, 45,    3.2,                         self._on_whl_fl),
            ("前右轮角度 [°]", -45, 45,    2.8,                         self._on_whl_fr),
            ("后左轮角度 [°]", -45, 45,   -0.5,                         self._on_whl_rl),
            ("后右轮角度 [°]", -45, 45,   -0.3,                         self._on_whl_rr),
        ]

    # ─── 子类实现：中心组件 ───

    def _build_center_widget(self):
        self._car_display = CarDisplayWidget()
        self._car_display.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._car_display.setMinimumSize(350, 280)
        return self._car_display, None

    # ─── 子类实现：JSON 更新后的阿克曼计算 ───

    def _on_json_updated(self, data):
        try:
            v = float(data.get("speed", 0))
            theta_curr = math.radians(float(data.get("heading", 0)))
            theta_next = math.radians(float(data.get("next_heading",
                                                       data.get("heading", 0))))
        except (TypeError, ValueError):
            return

        res = self._ackermann.calculate_outputs(v, theta_curr, theta_next, dt=1.0)

        steer_fl = math.degrees(res["steer_angles"]["left_front"]) / 2
        steer_fr = math.degrees(res["steer_angles"]["right_front"]) / 2
        # 后轮：标准阿克曼转向下，后轮角度为 0
        steer_rl = 0.0
        steer_rr = 0.0

        # 同步 SpinBox
        for label, val in [("前左轮角度 [°]", steer_fl), ("前右轮角度 [°]", steer_fr),
                           ("后左轮角度 [°]", steer_rl), ("后右轮角度 [°]", steer_rr)]:
            if label in self.controls:
                self.controls[label].setValue(val)

        # 同步车体显示
        self._car_display.set_wheel_angle(0, steer_fl)
        self._car_display.set_wheel_angle(1, steer_fr)
        self._car_display.set_wheel_angle(2, steer_rl)
        self._car_display.set_wheel_angle(3, steer_rr)
        for i, key in enumerate(["left_front", "right_front", "left_rear", "right_rear"]):
            self._car_display.set_wheel_speed(i, res["wheel_speeds"][key])
            
        # 同步底部发动机仪表 (基于左右侧车轮的平均线速度，假设最高约100m/s，映射为0~110%)
        left_speed = (res["wheel_speeds"]["left_front"] + res["wheel_speeds"]["left_rear"]) / 2
        right_speed = (res["wheel_speeds"]["right_front"] + res["wheel_speeds"]["right_rear"]) / 2
        self.throttle1.setValue(min(110.0, max(0.0, left_speed)))
        self.throttle2.setValue(min(110.0, max(0.0, right_speed)))

    # ─── 控件回调 ───

    def _on_lat(self, v):           pass
    def _on_lon(self, v):           pass
    def _on_alt(self, v):           pass
    def _on_heading(self, v):       pass
    def _on_speed(self, v):         pass
    def _on_accel(self, v):         pass
    def _on_roll(self, v):          pass
    def _on_pitch(self, v):         pass
    def _on_gimbal_yaw(self, v):    pass
    def _on_gimbal_pitch(self, v):  pass

    def _on_whl_fl(self, v):
        if self._car_display:
            self._car_display.set_wheel_angle(0, v)

    def _on_whl_fr(self, v):
        if self._car_display:
            self._car_display.set_wheel_angle(1, v)

    def _on_whl_rl(self, v):
        if self._car_display:
            self._car_display.set_wheel_angle(2, v)

    def _on_whl_rr(self, v):
        if self._car_display:
            self._car_display.set_wheel_angle(3, v)


# ─── 入口 ───

if __name__ == "__main__":
    # 固定 DPI 策略，防止 macOS Retina 下分辨率跳变
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    win = CarMainWindow()
    win.showFullScreen()
    sys.exit(app.exec_())
