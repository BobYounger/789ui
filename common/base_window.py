"""
BaseMainWindow —— car / drone 主窗口的公共基类。

两个界面 80% 的布局代码完全相同（左侧控制面板、右侧态势面板、
底部导弹+仪表）。差异部分通过模板方法由子类实现：
  - _build_control_items()  : 返回左侧控制项列表
  - _build_center_widget()  : 返回中间核心显示组件
  - _on_json_updated(data)  : JSON 轮询后的子类定制处理
"""

import json
import math
import os
import random
import sys
import threading
import time as _time

from datetime import datetime

import cv2

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QDoubleSpinBox,
    QHBoxLayout, QVBoxLayout, QGridLayout, QSplitter, QSizePolicy,
    QTextEdit, QGroupBox, QPushButton, QProgressBar, QShortcut,
    QStatusBar, QFrame, QListWidget, QListWidgetItem,
)
from PyQt5.QtGui import QFont, QKeySequence, QImage, QPixmap, QTextCharFormat, QColor, QTextOption
from PyQt5.QtCore import Qt, QTimer, pyqtSignal


from .widgets import (
    MissileIcon, ThrottleGauge, RadarWidget, VerticalProgressBar,
)
from .styles import Styles


class BaseMainWindow(QMainWindow):
    """两个界面的公共基类，封装了三栏布局和定时器逻辑。"""

    # 默认载弹量（无人机 6 枚，无人车可在子类覆盖为 4 枚）
    MISSILE_COUNT = 6

    # 项目根目录：从 jiemian/common/base_window.py 向上两级
    _BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    JSON_PATH = os.path.join(_BASE_DIR, "json_data.json")
    EVENT_PATH = os.path.join(_BASE_DIR, "json_data_event.json")
    TEXT_PATH = os.path.join(_BASE_DIR, "json_data_text.json")
    REMOTE_PATH = os.path.join(_BASE_DIR, "remote_flag_data.json")

    # ── 视频源配置（本地文件 或 网络流，二选一）──
    # 【本地文件】相对于项目根目录，播放结束后自动循环:
    # VIDEO_SOURCE = "./UGV1.MP4"
    # 【网络流】取消下方注释并填入实际地址，注释掉上面的本地文件行:
    VIDEO_SOURCE = "rtsp://192.168.22.12:8554/cam4"     # RTSP
    # VIDEO_SOURCE = "http://192.168.1.100:8080/video"    # HTTP
    # VIDEO_SOURCE = "udp://@0.0.0.0:5000"                # UDP

    # 帧到达信号（线程安全地更新 UI）
    _frame_signal = pyqtSignal(object)

    # ─────────────── 子类必须实现 ───────────────

    def _build_control_items(self):
        """返回 [(label_text, min, max, default, callback), ...]"""
        raise NotImplementedError

    def _build_center_widget(self):
        """返回 (QWidget, setup_callback_or_None)。
        setup_callback 会在 update_all 后被调用。"""
        raise NotImplementedError

    def _on_json_updated(self, data):
        """JSON 轮询后的子类定制处理（如阿克曼计算）。"""
        pass

    def _clear_json_files(self):
        """清空运行时的状态和日志文件，确保每次启动都有纯净状态"""
        for file_path in [self.JSON_PATH, self.EVENT_PATH, self.TEXT_PATH, self.REMOTE_PATH]:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    # JSON类文件至少给个 {} 防止 decode 报错，逐行读取的那两个文件可以直接清空
                    if file_path in [self.JSON_PATH, self.REMOTE_PATH]:
                        f.write("{}")
                    else:
                        f.write("")
            except Exception as e:
                print(f"清空文件失败 {file_path}: {e}")

    # ─────────────── 初始化 ───────────────

    def __init__(self, title="Instruments Panel"):
        super().__init__()
        
        # 启动时首先清理历史数据文件
        self._clear_json_files()
        
        self.setWindowTitle(title)
        self.setFont(QFont("PingFang SC", 14))

        # 应用全局深色主题
        QApplication.instance().setStyleSheet(Styles.GLOBAL)

        self._setup_shortcuts()

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # 三栏
        self._build_left_panel(main_layout)
        self._build_middle_panel(main_layout)
        self._build_right_panel(main_layout)

        # 底部状态栏
        self._build_status_bar()

        # 事件文件已读行数
        self._event_lines_read = 0
        # 文本状态文件已读行数
        self._text_lines_read = 0

        # 当前从 json_data 提取的时间字符串
        self._current_json_time_str = datetime.now().strftime("%H:%M:%S")

        # 初始刷新
        self._emit_all_controls()

        # 定时器
        QTimer(self, interval=2000, timeout=self._demo_update_targets).start()
        QTimer(self, interval=1000, timeout=self._demo_update_bars).start()
        self._json_timer = QTimer(self, interval=1000, timeout=self._poll_json)
        self._json_timer.start()
        # 事件轮询定时器
        self._event_timer = QTimer(self, interval=500, timeout=self._poll_events)
        self._event_timer.start()
        # 文本状态轮询定时器
        self._text_timer = QTimer(self, interval=500, timeout=self._poll_text)
        self._text_timer.start()
        # 遥控器轮询定时器
        self._remote_timer = QTimer(self, interval=200, timeout=self._poll_remote)
        self._remote_timer.start()
        # 状态栏时钟
        QTimer(self, interval=1000, timeout=self._update_status_bar).start()

    # ─────────────── 快捷键 ───────────────

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("F11"), self).activated.connect(self._toggle_fullscreen)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self._exit_fullscreen)

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()

    # ─────────────── 左栏：控制面板 ───────────────

    def _build_left_panel(self, parent_layout):
        panel = QWidget()
        layout = QGridLayout(panel)
        # 均匀分配列宽，防止小屏幕上标签被截断
        for c in range(4):
            layout.setColumnStretch(c, 1)
        parent_layout.addWidget(panel, stretch=4)

        # 信息行
        self.time_label = QLabel(f"<b>作战时间：</b>{datetime.now().strftime('%Y年%m月%d日 %H时%M分%S秒')}")
        self.time_label.setStyleSheet(Styles.INFO_LABEL)
        layout.addWidget(self.time_label, 0, 0, 1, 4)

        self.identity_label = QLabel("<b>身份信息：</b>未分配")
        self.identity_label.setStyleSheet(Styles.INFO_LABEL)
        layout.addWidget(self.identity_label, 1, 0, 1, 4)

        self.weight_all_label = QLabel("<b>战斗全重：</b>--")
        self.weight_all_label.setStyleSheet(Styles.INFO_LABEL)
        layout.addWidget(self.weight_all_label, 2, 0, 1, 4)
        base_row = 3

        # 控制项 (由子类提供)
        self.controls = {}
        items = self._build_control_items()
        for i, (text, mn, mx, dv, cb) in enumerate(items):
            row = base_row + i // 2
            col = (i % 2) * 2
            lbl = QLabel(text)
            lbl.setStyleSheet(Styles.CONTROL_LABEL)
            layout.addWidget(lbl, row, col)

            spin = QDoubleSpinBox()
            spin.setRange(mn, mx)
            spin.setDecimals(6 if ("纬度" in text or "经度" in text) else 2)
            spin.setSingleStep(0.000001 if ("纬度" in text or "经度" in text) else 1.0)
            spin.setValue(dv)
            spin.valueChanged.connect(cb)
            layout.addWidget(spin, row, col + 1)
            self.controls[text] = spin

        last_row = base_row + (len(items) - 1) // 2

        # 遥控使能
        layout.addWidget(self._build_remote_group(), last_row + 1, 0, 1, 4)

        # 指令提示区
        cmd_group = QGroupBox("指令提示区")
        cmd_group.setStyleSheet(Styles.GROUP_BOX)
        cmd_layout = QVBoxLayout(cmd_group)
        cmd_layout.setContentsMargins(15, 25, 15, 15)
        self.log_text = QTextEdit(readOnly=True, placeholderText="系统日志 / 状态输出 …")
        self.log_text.setStyleSheet(Styles.LOG_TEXT)
        cmd_layout.addWidget(self.log_text)
        layout.addWidget(cmd_group, last_row + 2, 0, 1, 4)

    def _build_remote_group(self):
        grp = QGroupBox("遥控使能")
        grp.setStyleSheet(Styles.REMOTE_GROUP)
        gl = QGridLayout(grp)
        gl.setSpacing(8)
        gl.setContentsMargins(15, 25, 15, 15)

        arrows = {"⇑": "↑", "⇓": "↓", "⇐": "←", "⇒": "→"}

        def _btn(symbol):
            b = QPushButton(arrows.get(symbol, symbol))
            b.setMinimumSize(35, 35)
            return b

        # 左右两组方向键，保存引用
        # left_dirs: up/down/left/right, right_dirs: up/down/left/right
        self._left_dirs = {}
        self._right_dirs = {}
        for idx, col_base in enumerate((0, 3)):
            store = self._left_dirs if idx == 0 else self._right_dirs
            store["up"]    = _btn("⇑"); gl.addWidget(store["up"],    0, col_base + 1)
            store["left"]  = _btn("⇐"); gl.addWidget(store["left"],  1, col_base)
            gl.addWidget(QLabel(""), 1, col_base + 1)
            store["right"] = _btn("⇒"); gl.addWidget(store["right"], 1, col_base + 2)
            store["down"]  = _btn("⇓"); gl.addWidget(store["down"],  2, col_base + 1)

        # XYAB 按钮行
        self._xyab_btns = {}
        btn_container = QWidget()
        btn_layout = QHBoxLayout(btn_container)
        btn_layout.setSpacing(0)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        for text in ("X", "Y", "A", "B"):
            btn_layout.addStretch(1)
            b = QPushButton(text)
            b.setMinimumSize(70, 50)
            b.setStyleSheet(Styles.xyab_button(text, pressed=False))
            btn_layout.addWidget(b)
            self._xyab_btns[text] = b
        btn_layout.addStretch(1)
        gl.addWidget(btn_container, 4, 0, 1, 6)

        for col in range(6):
            gl.setColumnStretch(col, 1)
        return grp

    # ─────────────── 中栏：仪表 + 导弹 ───────────────

    def _build_middle_panel(self, parent_layout):
        splitter = QSplitter(Qt.Vertical)
        parent_layout.addWidget(splitter, stretch=4)
        self._mid_splitter = splitter

        # ── 上部：竖条 + 中心组件 + 竖条 ──
        top = QWidget()
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(5)

        # 左侧竖条 (能源 + 通信)
        left_bars = QWidget()
        lb_layout = QVBoxLayout(left_bars)
        lb_layout.setContentsMargins(0, 0, 0, 0)
        lb_layout.setSpacing(5)
        self.fuel_bar = VerticalProgressBar("能源", 0, 100, 87.3, Qt.blue, Qt.black, 8)
        self.comm_bar = VerticalProgressBar("通信", 0, 5, 3.7, Qt.cyan, Qt.black, 5)
        for bar in (self.fuel_bar, self.comm_bar):
            lb_layout.addWidget(bar)
        top_layout.addWidget(left_bars)

        # 中心组件 (由子类提供)
        center_widget, _ = self._build_center_widget()
        top_layout.addWidget(center_widget, stretch=1)

        # 右侧竖条 (健康)
        self.blood_bar = VerticalProgressBar("健康", 0, 100, 92.8, Qt.red, Qt.black, 10)
        top_layout.addWidget(self.blood_bar)

        splitter.addWidget(top)

        # ── 下部：导弹 + 发动机仪表 ──
        bottom = self._build_missile_throttle_row()
        splitter.addWidget(bottom)

        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 2)

    def _build_missile_throttle_row(self):
        self.missiles = []

        def _missile_group():
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setAlignment(Qt.AlignCenter)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(5)
            # 根据当前子类的 MISSILE_COUNT 决定一侧摆几枚
            count_per_side = getattr(self, "MISSILE_COUNT", 6) // 2
            for i in range(count_per_side):
                icon = MissileIcon(loaded=(i >= 1))
                self.missiles.append(icon)
                lay.addWidget(icon)
            return w

        self.throttle1 = ThrottleGauge("发动机1")
        self.throttle2 = ThrottleGauge("发动机2")
        self.throttle1.setValue(42.8)
        self.throttle2.setValue(76.4)
        for t in (self.throttle1, self.throttle2):
            t.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        row = QWidget()
        lay = QHBoxLayout(row)
        lay.addStretch()
        lay.addWidget(_missile_group())
        lay.addSpacing(20)
        lay.addWidget(self.throttle1)
        lay.addWidget(self.throttle2)
        lay.addSpacing(20)
        lay.addWidget(_missile_group())
        lay.addStretch()
        return row

    # ─────────────── 右栏：视频 + 雷达 + 状态 ───────────────

    def _build_right_panel(self, parent_layout):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        parent_layout.addWidget(panel, stretch=4)

        # 视频区（支持网络流 / 本地文件）
        self.video_label = QLabel("视频连接中...")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setScaledContents(True)
        self.video_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.video_label.setMaximumHeight(300)
        self.video_label.setMaximumWidth(600)
        self.video_label.setStyleSheet(
            "background-color: #000; color: #888; font-size: 14px;"
        )
        layout.addWidget(self.video_label, stretch=2)

        # 视频帧到达时更新 UI（线程安全）
        self._frame_signal.connect(self._on_frame_arrived)

        # 解析视频源路径
        src = self.VIDEO_SOURCE
        if not src.startswith(("rtsp://", "http://", "https://", "udp://", "/")):
            src = os.path.join(self._BASE_DIR, src)
        self._video_source = src

        # 启动后台视频读取线程
        self._video_running = True
        self._video_thread = threading.Thread(
            target=self._video_reader_loop, daemon=True
        )
        self._video_thread.start()

        # 雷达 + 战场信息
        layout.addWidget(self._build_radar_container(), stretch=2)

        # 软件运行状态区
        status_grp = QGroupBox("软件运行状态区")
        status_grp.setStyleSheet(Styles.GROUP_BOX)
        sl = QVBoxLayout(status_grp)
        sl.setContentsMargins(15, 25, 15, 15)
        self.status_text = QListWidget()
        self.status_text.setWordWrap(True)
        self.status_text.setStyleSheet(Styles.STATUS_TEXT.replace("QTextEdit", "QListWidget"))
        self.status_text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.status_text.setResizeMode(QListWidget.Adjust)
        self.status_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sl.addWidget(self.status_text)
        layout.addWidget(status_grp, stretch=2)

    def _build_radar_container(self):
        container = QWidget()
        lay = QHBoxLayout(container)
        lay.setContentsMargins(10, 5, 10, 5)

        # 左侧：威胁等级 + 友军
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setAlignment(Qt.AlignTop)
        ll.setSpacing(8)

        lbl = QLabel("威胁等级")
        lbl.setStyleSheet(Styles.colored_label(16, "red"))
        lbl.setAlignment(Qt.AlignCenter)
        ll.addWidget(lbl)

        self.threat_bar = QProgressBar()
        self.threat_bar.setRange(0, 5)
        self.threat_bar.setValue(3)
        self.threat_bar.setOrientation(Qt.Vertical)
        self.threat_bar.setStyleSheet(Styles.THREAT_BAR)
        self.threat_bar.setMaximumWidth(40)
        self.threat_bar.setFormat("LV%v")
        ll.addWidget(self.threat_bar, alignment=Qt.AlignCenter)

        for text, color in [("友军", "blue")]:
            lbl = QLabel(text)
            lbl.setStyleSheet(Styles.colored_label(16, color))
            lbl.setAlignment(Qt.AlignCenter)
            ll.addWidget(lbl)
        self.ally_count = QLabel("8")
        self.ally_count.setStyleSheet(Styles.colored_label(28, "blue"))
        self.ally_count.setAlignment(Qt.AlignCenter)
        ll.addWidget(self.ally_count)

        for text, color in [("敌军", "red")]:
            lbl = QLabel(text)
            lbl.setStyleSheet(Styles.colored_label(16, color))
            lbl.setAlignment(Qt.AlignCenter)
            ll.addWidget(lbl)
        self.enemy_count = QLabel("12")
        self.enemy_count.setStyleSheet(Styles.colored_label(28, "red"))
        self.enemy_count.setAlignment(Qt.AlignCenter)
        ll.addWidget(self.enemy_count)

        ll.addStretch()

        # 雷达
        self.radar = RadarWidget()
        self.radar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # 右侧：任务状态 + 武器弹药
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setAlignment(Qt.AlignTop)
        rl.setSpacing(8)

        lbl = QLabel("任务状态")
        lbl.setStyleSheet(Styles.colored_label(16, "green"))
        lbl.setAlignment(Qt.AlignCenter)
        rl.addWidget(lbl)
        self.mission_status = QLabel("执行中")
        self.mission_status.setStyleSheet(Styles.colored_label(20, "green"))
        self.mission_status.setAlignment(Qt.AlignCenter)
        rl.addWidget(self.mission_status)

        lbl = QLabel("武器弹药")
        lbl.setStyleSheet(Styles.colored_label(16, "cyan"))
        lbl.setAlignment(Qt.AlignCenter)
        rl.addWidget(lbl)
        self.weapon_status = QLabel("--")
        self.weapon_status.setStyleSheet(Styles.colored_label(16, "cyan"))
        self.weapon_status.setAlignment(Qt.AlignCenter)
        rl.addWidget(self.weapon_status)

        rl.addStretch()

        lay.addWidget(left, stretch=1)
        lay.addWidget(self.radar, stretch=3)
        lay.addWidget(right, stretch=1)
        return container

    # ─────────────── 视频流读取（后台线程）───────────────

    @property
    def _is_network_stream(self):
        """判断视频源是否为网络流。"""
        return self._video_source.startswith(
            ("rtsp://", "http://", "https://", "udp://")
        )

    def _video_reader_loop(self):
        """后台线程：持续读取视频帧，断线自动重连。"""
        my_url = self._video_source
        is_net = self._is_network_stream
        
        # 优化 RTSP 延迟 (仅针对网络流进行低延迟配置)
        if hasattr(os, 'environ') and is_net:
            os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = 'rtsp_transport;udp|fflags;nobuffer|flags;low_delay'

        while self._video_running and self._video_source == my_url:
            cap = cv2.VideoCapture(my_url)
            # 配置很关键：网络流一定要限制底层拉流的缓冲队列长度，否则会积累致命延迟
            if is_net:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            if not cap.isOpened():
                if self._video_running and self._video_source == my_url:
                    self._frame_signal.emit(None)
                    _time.sleep(3)
                continue

            fps = cap.get(cv2.CAP_PROP_FPS)
            if fps <= 0:
                fps = 25
            delay = 1.0 / fps

            while self._video_running and self._video_source == my_url:
                ret, frame = cap.read()
                if not ret:
                    if is_net:
                        break  # 网络流断开 -> 跳出去重连
                    else:
                        # 本地文件 -> 循环播放
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ret, frame = cap.read()
                        if not ret:
                            break
                if self._video_running and self._video_source == my_url:
                    self._frame_signal.emit(frame)
                
                # 极其关键的Bug修复：
                # 如果是网络流，获取画面是由发包网络阻塞控制的，绝不能额外 Sleep！否则会导致OpenCV内部严重积压并卡死
                if not is_net:
                    _time.sleep(delay)

            cap.release()

            if self._is_network_stream and self._video_running:
                self._frame_signal.emit(None)
                _time.sleep(3)

    def _on_frame_arrived(self, frame):
        """在主线程中更新视频画面（槽函数）。"""
        if frame is None:
            txt = "信号中断，重连中..." if self._is_network_stream else "视频连接中..."
            self.video_label.setText(txt)
            return
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(qimg))

    def closeEvent(self, event):
        """窗口关闭时停止视频线程。"""
        self._video_running = False
        super().closeEvent(event)

    def _media_path(self, relative):
        """返回相对于子类文件所在目录的媒体路径。"""
        subclass_dir = os.path.dirname(os.path.abspath(
            sys.modules[self.__class__.__module__].__file__
        ))
        return os.path.join(subclass_dir, relative)

    # ─────────────── JSON 轮询 ───────────────

    def _load_json(self):
        try:
            with open(self.JSON_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError, OSError):
            return None

    def _poll_json(self):
        data = self._load_json()
        if not data:
            return

        # 更新时间和身份号信息
        time_str = data.get("time")
        if time_str:
            self.time_label.setText(f"<b>作战时间：</b>{time_str}")
            parts = str(time_str).split(" ")
            self._current_json_time_str = parts[-1]
            
        sfh_str = data.get("Sfh")
        if sfh_str is not None:
            self.identity_label.setText(f"<b>身份信息：</b>{sfh_str}")

        weight_all = data.get("weight_all")
        if weight_all is not None:
            self.weight_all_label.setText(f"<b>战斗全重：</b>{weight_all} kg")
        
        # 通用字段映射
        mapping = {
            "lat": "纬度 [°]",
            "lon": "经度 [°]",
            "heading": "方向 [°]",
            "speed": "速度 [km/h]",
            "altitude": "高度 [m]",
            "acceleration": "加速度 [m/s²]",
            "roll": "横滚角 [°]",
            "pitch": "俯仰角 [°]",
            "podAzimuth": "吊舱方位角 [°]",
            "podPitch": "吊舱俯仰角 [°]",
        }
        for key, label in mapping.items():
            if key not in data or label not in self.controls:
                continue
            spin = self.controls[label]
            try:
                new_val = float(data[key])
            except (TypeError, ValueError):
                continue
            if abs(spin.value() - new_val) > 1e-7:
                spin.setValue(new_val)

        # ── 解析 detect 数组，更新雷达 ──
        detect_list = data.get("detect", [])
        if True:
            my_lat = data.get("lat", 0)
            my_lon = data.get("lon", 0)
            my_heading = data.get("heading", 0)
            radar_targets = []
            enemy_count = 0
            ally_count = 0
            for det in detect_list:
                try:
                    t_lat = float(det["lat"])
                    t_lon = float(det["lon"])
                except (KeyError, TypeError, ValueError):
                    continue
                ttype = det.get("type", "enemy")
                if ttype == "enemy":
                    enemy_count += 1
                else:
                    ally_count += 1
                # 计算方位角和距离
                bearing, dist_m = self._calc_bearing_distance(
                    my_lat, my_lon, t_lat, t_lon
                )
                # 相对于本机航向的角度（雷达上方为本机前进方向）
                rel_angle = (bearing - my_heading + 360) % 360
                # 转换为数学坐标系（上=北=0度 -> 屏幕 -90 度偏移）
                screen_angle = rel_angle - 90
                radar_targets.append((screen_angle, dist_m, ttype))
            # 动态设置雷达最大距离
            if radar_targets:
                max_d = max(t[1] for t in radar_targets)
                self.radar._max_distance = max(max_d * 1.2, 100)
            self.radar.setAllTargets(radar_targets)
            self.radar.setCounts(enemy_count, ally_count)
            self.threat_bar.setValue(min(5, max(1, enemy_count // 3)))
            self.ally_count.setText(str(ally_count))
            self.enemy_count.setText(str(enemy_count))

            # ── 新增：状态、健康、油量、通信、武器 ──
            if "state" in data:
                raw_state = str(data["state"]).strip()
                state_map = {
                    "INIT": "系统初始化",
                    "TIME_SYNCHRONIZE": "系统对时",
                    "AREAS": "阵地部署",
                    "IDENTITY_MAPPING": "身份映射",
                    "START_VIDEO_PUSHING": "视频推流",
                    "SELF_CHECK": "平台自检",
                    "SELF_CHECK_REPLY": "自检回执",
                    "REPLAN_FROM_NOW": "重新规划",
                    "EXECUTE": "任务执行",
                    "REMOTE_CONTROL": "遥控接管",
                    "AFTER_REMOTE_CONTROL": "遥控后恢复",
                    "GROUP_PROCESS_PAUSE": "编组进程暂停",
                    "TERMINATE": "阵亡"
                }
                mapped = state_map.get(raw_state.upper(), raw_state)
                
                # 配色方案
                color = "green"
                if mapped in ["阵亡", "TERMINATE"]:
                    color = "red"
                elif mapped in ["系统初始化", "系统对时", "平台自检", "自检回执", "身份映射"]:
                    color = "cyan"
                elif mapped in ["遥控接管", "遥控后恢复", "视频推流", "阵地部署", "重新规划", "集群流程暂停"]:
                    color = "yellow"
                    
                self.mission_status.setText(mapped)
                self.mission_status.setStyleSheet(Styles.colored_label(20, color))
            if "fuel" in data:
                self.fuel_bar.setValue(float(data["fuel"]))
            if "health" in data:
                # 假设 JSON 中 health 最多是 10，blood_bar 最大是 100，所以乘 10
                self.blood_bar.setValue(float(data["health"]) * 10)
            if "commStrength" in data:
                # commStrength bar 最大值在初始化时是 5
                self.comm_bar.setValue(float(data["commStrength"]))
                
            weapon_data = data.get("weapon", {})
            if isinstance(weapon_data, dict):
                # 更新侧边栏文字显示
                w_str = "\n".join([f"{k}: {v.get('ammo', 0)}" for k, v in weapon_data.items()])
                self.weapon_status.setText(w_str.strip() if w_str else "--")
                
                # 更新 UI 底部的导弹图标状态（只要有“导弹”字眼就激活数量）
                missile_ammo = 0
                for k, v in weapon_data.items():
                    if "导弹" in k:
                        missile_ammo += v.get("ammo", 0)
                for i, icon in enumerate(self.missiles):
                    icon.setLoaded(i < missile_ammo)
        # ── 动态视频流更新 ──
        video_url = data.get("video_url")
        if video_url and video_url != self._video_source and str(video_url).strip() != "":
            print(f"检测到新的视频流 URL: {video_url}")
            self._video_source = video_url
            self._video_thread = threading.Thread(
                target=self._video_reader_loop, daemon=True
            )
            self._video_thread.start()

        # 子类定制处理
        self._on_json_updated(data)


    # ─────────────── 事件轮询 ───────────────

    EVENT_LABELS = {
        "platform_status": "平台状态",
        "determine_target_information": "目标信息确定",
        "areas": "区域信息",
        "battle_start": "战斗开始",
        "collaborative_power_transmission": "协同火力传输",
        "combat_plan": "作战计划",
        "cross_domain_collaboration_undo": "跨域协同撤销",
        "identity_mapping": "身份映射",
        "parameter_loading": "参数加载",
        "self_check": "自检",
        "send_collaboration_ready": "发送协同就绪",
        "send_platform_status": "发送平台状态",
        "send_self_check_reply": "发送自检应答",
        "time_sync": "时间同步",
    }

    def _poll_events(self):
        """读取 json_data_event.json 中的新事件行，显示到指令提示区。"""
        try:
            with open(self.EVENT_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except (FileNotFoundError, OSError):
            return

        new_lines = lines[self._event_lines_read:]
        if not new_lines:
            return

        for line in new_lines:
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue

            evt_type = evt.get("type", "unknown")
            ts = evt.get("timestamp", 0)
            label = self.EVENT_LABELS.get(evt_type, evt_type)
            time_str = self._current_json_time_str
            if evt.get("to"):
                direction = '<span style="color:#00ff88;">发送报文</span>'
            else:
                direction = '<span style="color:#4da6ff;">接收报文</span>'
            self.log_text.append(f"[{time_str}] [{direction}] {label}")

        self._event_lines_read = len(lines)

    # ─────────────── 文本状态轮询 ───────────────

    def _poll_text(self):
        """读取 json_data_text.json 中的新文本行，显示到软件运行状态区。"""
        try:
            with open(self.TEXT_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except (FileNotFoundError, OSError):
            return

        new_lines = lines[self._text_lines_read:]
        if not new_lines:
            return

        for line in new_lines:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            text = obj.get("text", "")
            ts = obj.get("timestamp", 0)
            color = obj.get("color", "")
            time_str = self._current_json_time_str
            # 颜色映射
            color_map = {
                "red": "#ff2d55",
                "blue": "#4da6ff",
                "green": "#00ff88",
                "yellow": "#ffd700",
                "orange": "#ff9500",
                "cyan": "#00e5ff",
                "white": "#d0d8e8",
            }
            hex_color = color_map.get(color, color if color.startswith("#") else "#d0d8e8")
            # 创建列表项
            item = QListWidgetItem(f"[{time_str}] {text}")
            # 设置颜色（默认或指定颜色）
            item.setForeground(QColor(hex_color))
            self.status_text.addItem(item)
            self.status_text.scrollToBottom()

        self._text_lines_read = len(lines)

    # ─────────────── 遥控器轮询 ───────────────

    def _poll_remote(self):
        """读取 remote_flag_data.json，更新方向键和 XYAB 按钮样式。"""
        try:
            with open(self.REMOTE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError, OSError):
            return

        # 左摇杆: left_x_flag (-1=左, 1=右), left_y_flag (-1=下, 1=上)
        lx = data.get("left_x_flag", 0)
        ly = data.get("left_y_flag", 0)
        self._set_dir_active(self._left_dirs, "left",  lx == -1)
        self._set_dir_active(self._left_dirs, "right", lx == 1)
        self._set_dir_active(self._left_dirs, "up",    ly == 1)
        self._set_dir_active(self._left_dirs, "down",  ly == -1)

        # 右摇杆: right_x_flag, right_y_flag
        rx = data.get("right_x_flag", 0)
        ry = data.get("right_y_flag", 0)
        self._set_dir_active(self._right_dirs, "left",  rx == -1)
        self._set_dir_active(self._right_dirs, "right", rx == 1)
        self._set_dir_active(self._right_dirs, "up",    ry == 1)
        self._set_dir_active(self._right_dirs, "down",  ry == -1)

        # XYAB 按钮: 1=按下(亮色), 0=未按(暗色)
        btn_map = {
            "X": "button_blue",
            "Y": "button_green",
            "A": "button_yellow",
            "B": "button_red",
        }
        for letter, key in btn_map.items():
            pressed = data.get(key, 0) == 1
            self._xyab_btns[letter].setStyleSheet(Styles.xyab_button(letter, pressed))

    @staticmethod
    def _set_dir_active(dirs, direction, active):
        btn = dirs.get(direction)
        if btn:
            btn.setStyleSheet(Styles.DIR_BTN_ACTIVE if active else Styles.DIR_BTN_NORMAL)

    # ─────────────── 演示定时器 ───────────────

    def _emit_all_controls(self):
        for spin in self.controls.values():
            spin.valueChanged.emit(spin.value())
        for bar in (self.fuel_bar, self.comm_bar, self.blood_bar):
            bar.setValue(bar._current_val)

    @staticmethod
    def _calc_bearing_distance(lat1, lon1, lat2, lon2):
        """根据两点经纬度计算方位角(度)和距离(米)。"""
        R = 6371000  # 地球半径 (米)
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlam = math.radians(lon2 - lon1)
        # Haversine 距离
        a = (math.sin(dphi / 2) ** 2 +
             math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2)
        dist = R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        # 方位角
        y = math.sin(dlam) * math.cos(phi2)
        x = (math.cos(phi1) * math.sin(phi2) -
             math.sin(phi1) * math.cos(phi2) * math.cos(dlam))
        bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
        return bearing, dist

    def _demo_update_targets(self):
        # 演示功能已移除，现有数据均由 json 驱动
        pass


    def _demo_update_bars(self):
        # 现在所有条由 _poll_json 根据真实 JSON 更新
        pass

    # ─────────────── 日志工具 ───────────────

    def _log(self, msg):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.log_text.append(f"[INFO] {now} {msg}")

    # ─────────────── 状态栏 ───────────────

    def _build_status_bar(self):
        sb = QStatusBar()
        sb.setStyleSheet("""
            QStatusBar {
                background-color: #0d1117;
                border-top: 1px solid #2a3a4a;
                font-family: "Menlo", monospace;
                font-size: 11pt;
                color: #6a7a8a;
                padding: 2px 8px;
            }
            QStatusBar::item { border: none; }
        """)
        self.setStatusBar(sb)

        self._sb_time = QLabel()
        self._sb_time.setStyleSheet("color: #00e5ff;")
        self._sb_conn = QLabel("LINK: OK")
        self._sb_conn.setStyleSheet("color: #00ff88;")
        self._sb_fps = QLabel("FPS: --")
        self._sb_fps.setStyleSheet("color: #6a7a8a;")
        self._sb_mode = QLabel("MODE: AUTO")
        self._sb_mode.setStyleSheet("color: #ffd700;")

        for w in (self._sb_time, self._sb_conn, self._sb_fps, self._sb_mode):
            w.setFont(QFont("Menlo", 11))
            sb.addPermanentWidget(w)

        self._frame_count = 0
        self._update_status_bar()

    def _update_status_bar(self):
        self._sb_time.setText(datetime.now().strftime("SYS %Y-%m-%d %H:%M:%S"))
        self._frame_count += 1

