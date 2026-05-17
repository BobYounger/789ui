"""
阿克曼转向几何模型。
根据车辆速度与航向角变化，计算四轮转角和速度。
"""

import math


class AckermannModel:
    """阿克曼转向计算器。

    Parameters
    ----------
    L : float  轴距 (wheelbase), 单位 m
    W : float  轮距 (track width), 单位 m
    """

    def __init__(self, L: float, W: float):
        self.L = L
        self.W = W

    def calculate_outputs(self, v: float, theta_curr: float,
                          theta_next: float, dt: float) -> dict:
        """根据当前速度和航向角变化计算四轮输出。

        Parameters
        ----------
        v          : 中心线速度 (m/s)
        theta_curr : 当前航向角 (rad)
        theta_next : 下一时刻航向角 (rad)
        dt         : 时间间隔 (s)

        Returns
        -------
        dict 包含 steer_angles, wheel_speeds, ideal_inner_radius
        """
        # 将航向差转换为目标方向盘（中心）转角，采用比例控制让车轮显著转向
        delta = (theta_next - theta_curr + math.pi) % (2 * math.pi) - math.pi
        
        # 比例系数，让转角清晰可见（比如 18度的航向差映射出明显的方向盘打角）
        kp = 1.5
        steer_target = max(-0.7, min(0.7, delta * kp))  # 约 +-40 度的机械极限
        
        # 直线或静止
        if abs(steer_target) < 1e-4:
            return {
                "steer_angles": {"left_front": 0.0, "right_front": 0.0},
                "wheel_speeds": {
                    "left_front": v, "right_front": v,
                    "left_rear": v, "right_rear": v,
                },
            }

        # 根据给定的方向盘转角反推转弯半径 R
        # R > 0 代表向右转
        R = self.L / math.tan(steer_target)

        # 修正航向角坐标系下的内外侧：
        # heading 增大代表向右转（Clockwise），此时 delta > 0, omega > 0, R > 0.
        # 右转时，右侧是内弯（半径更小，R - W/2），左侧是外弯（半径更大，R + W/2）。
        steer_l = math.atan(self.L / (R + self.W / 2))
        steer_r = math.atan(self.L / (R - self.W / 2))

        # 四轮速度（与轮子到转弯中心的距离成正比，外大内小）
        v_lr = v * abs(R + self.W / 2) / abs(R)
        v_rr = v * abs(R - self.W / 2) / abs(R)
        v_lf = v_lr / math.cos(steer_l)
        v_rf = v_rr / math.cos(steer_r)

        return {
            "steer_angles": {
                "left_front": round(steer_l, 4),
                "right_front": round(steer_r, 4),
            },
            "wheel_speeds": {
                "left_front": round(v_lf, 4),
                "right_front": round(v_rf, 4),
                "left_rear": round(v_lr, 4),
                "right_rear": round(v_rr, 4),
            },
            "ideal_inner_radius": round(R, 2),
        }
