"""
共享样式常量 —— 深色 HUD 军事风格。

配色体系：
  - 背景: #0a0e14 (深蓝黑) → #141a23 (面板) → #1c2333 (控件)
  - 主色: #00e5ff (青色)  用于标签、边框
  - 强调: #00ff88 (绿色)  用于正常状态
  - 警告: #ff6b35 (橙色)  用于中等警告
  - 危险: #ff2d55 (红色)  用于高威胁
  - 友方: #4da6ff (蓝色)  用于友军标识
  - 文字: #d0d8e8 (浅灰)  用于正文
"""

from PyQt5.QtCore import Qt

# ─── 配色常量 ───
BG_DEEP    = "#050810"
BG_PANEL   = "#0a0f18"
BG_WIDGET  = "#111825"
BG_INPUT   = "#080c14"
BORDER     = "#1e2d3d"
BORDER_HI  = "#00e5ff"
TEXT       = "#e0e8f0"
TEXT_DIM   = "#5a6a7a"
CYAN       = "#00e5ff"
GREEN      = "#00ff88"
ORANGE     = "#ff6b35"
RED        = "#ff2d55"
BLUE       = "#4da6ff"
YELLOW     = "#ffd700"


class Styles:
    """所有组件的 QSS 样式。"""

    # ─── 全局主题 (应用到 QApplication) ───
    GLOBAL = f"""
        * {{
            color: {TEXT};
            font-family: "Menlo", "PingFang SC", monospace;
        }}
        QMainWindow, QWidget#centralWidget {{
            background-color: {BG_DEEP};
        }}
        QWidget {{
            background-color: {BG_DEEP};
        }}
        QLabel {{
            background: transparent;
            color: {TEXT};
        }}
        QGraphicsView {{
            background-color: black;
        }}
        QDoubleSpinBox {{
            background-color: {BG_INPUT};
            color: {CYAN};
            border: 1px solid {BORDER};
            border-radius: 4px;
            padding: 4px 8px;
            font-family: "Menlo", monospace;
            font-size: 13pt;
            selection-background-color: {BORDER_HI};
        }}
        QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
            background-color: {BG_WIDGET};
            border: 1px solid {BORDER};
            width: 20px;
        }}
        QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{
            background-color: {BORDER};
        }}
        QDoubleSpinBox::up-arrow {{
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-bottom: 6px solid {CYAN};
            width: 0; height: 0;
        }}
        QDoubleSpinBox::down-arrow {{
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid {CYAN};
            width: 0; height: 0;
        }}
        QPushButton {{
            background-color: {BG_WIDGET};
            color: {TEXT};
            border: 1px solid {BORDER};
            border-radius: 4px;
            padding: 6px 12px;
            font-weight: bold;
        }}
        QPushButton:hover {{
            background-color: {BORDER};
            border-color: {CYAN};
            color: {CYAN};
        }}
        QPushButton:pressed {{
            background-color: {BORDER_HI};
            color: {BG_DEEP};
        }}
        QSplitter::handle {{
            background-color: {BORDER};
            height: 2px;
        }}
        QTextEdit {{
            background-color: {BG_INPUT};
            color: {GREEN};
            border: 1px solid {BORDER};
            border-radius: 4px;
            font-family: "Menlo", "Consolas", monospace;
            font-size: 12pt;
            padding: 6px;
        }}
        QScrollBar:vertical {{
            background: {BG_INPUT};
            width: 8px;
            border: none;
        }}
        QScrollBar::handle:vertical {{
            background: {BORDER};
            border-radius: 4px;
            min-height: 30px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
    """

    # ─── GroupBox (发光边框) ───
    GROUP_BOX = f"""
        QGroupBox {{
            margin-top: 12px;
            margin-bottom: 4px;
            font-size: 14pt;
            font-weight: bold;
            color: {CYAN};
            padding-top: 22px;
            border: 1px solid {BORDER};
            border-radius: 6px;
            background-color: rgba(20, 26, 35, 180);
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 12px;
            padding: 2px 10px;
            color: {CYAN};
            background-color: {BG_PANEL};
            border: 1px solid {BORDER_HI};
            border-radius: 4px;
        }}
    """

    # ─── 遥控使能分组 ───
    REMOTE_GROUP = GROUP_BOX + f"""
        QPushButton {{
            font-weight: bold;
            font-size: 24px;
            min-height: 40px;
            min-width: 40px;
            color: {CYAN};
            background-color: {BG_WIDGET};
            border: 1px solid {BORDER};
        }}
        QPushButton:hover {{
            border-color: {CYAN};
            color: white;
        }}
    """

    # ─── 状态输出文本框 ───
    STATUS_TEXT = f"""
        QTextEdit {{
            background-color: {BG_INPUT};
            color: {GREEN};
            font-family: "Menlo", "Consolas", monospace;
            font-size: 12pt;
            border: 1px solid {BORDER};
            border-radius: 4px;
        }}
    """

    # ─── 信息标签 ───
    INFO_LABEL = f"color: {CYAN}; font-weight: bold; font-size: 15pt;"

    # ─── 控制项标签 ───
    CONTROL_LABEL = f"font-size: 13pt; color: {TEXT};"

    # ─── 威胁等级条 ───
    THREAT_BAR = f"""
        QProgressBar {{
            border: 2px solid {BORDER};
            border-radius: 6px;
            background: {BG_INPUT};
            text-align: center;
            font-size: 11pt;
            font-weight: bold;
            color: white;
        }}
        QProgressBar::chunk {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #ff6666, stop:0.5 #ff2d55, stop:1 #cc0022);
            border-radius: 4px;
            margin: 2px;
        }}
    """

    # ─── XYAB 按钮 (各按钮独立配色) ───
    XYAB_COLORS = {
        "X": ("#1a2a4a", "#2a4a7a", "#4da6ff"),   # 蓝：背景、边框、文字
        "Y": ("#1a3a1a", "#2a5a2a", "#00ff88"),   # 绿：背景、边框、文字
        "A": ("#3a3a1a", "#5a5a2a", "#ffd700"),   # 黄：背景、边框、文字
        "B": ("#3a1a1a", "#5a2a2a", "#ff2d55"),   # 红：背景、边框、文字
    }

    # pressed=True 时的亮色
    XYAB_COLORS_BRIGHT = {
        "X": ("#2a4a8a", "#4da6ff", "#ffffff"),
        "Y": ("#2a6a2a", "#00ff88", "#ffffff"),
        "A": ("#6a6a2a", "#ffd700", "#ffffff"),
        "B": ("#6a2a2a", "#ff2d55", "#ffffff"),
    }

    @staticmethod
    def xyab_button(letter: str, pressed: bool = False) -> str:
        table = Styles.XYAB_COLORS_BRIGHT if pressed else Styles.XYAB_COLORS
        bg, border, color = table.get(letter, (BG_WIDGET, BORDER, TEXT))
        return f"""
            font-size: 32px;
            font-weight: bold;
            color: {color};
            background-color: {bg};
            border: 2px solid {border};
            border-radius: 6px;
        """

    # 方向键激活样式
    DIR_BTN_NORMAL = f"""
        font-weight: bold; font-size: 24px; min-height: 40px; min-width: 40px;
        color: {CYAN}; background-color: {BG_WIDGET}; border: 1px solid {BORDER};
    """
    DIR_BTN_ACTIVE = f"""
        font-weight: bold; font-size: 24px; min-height: 40px; min-width: 40px;
        color: white; background-color: {CYAN}; border: 1px solid {CYAN};
    """

    # ─── 日志文本框 ───
    LOG_TEXT = f"""
        QTextEdit {{
            background-color: {BG_INPUT};
            color: {TEXT};
            font-family: "Menlo", "Consolas", monospace;
            font-size: 16pt;
            border: 1px solid {BORDER};
            border-radius: 4px;
        }}
    """

    @staticmethod
    def colored_label(size_pt: int, color: str, bold: bool = True) -> str:
        weight = "bold" if bold else "normal"
        # 映射语义色名到 HUD 配色
        color_map = {
            "red": RED, "green": GREEN, "blue": BLUE,
            "orange": ORANGE, "yellow": YELLOW,
            "navy": CYAN, "cyan": CYAN,
        }
        c = color_map.get(color, color)
        return f"font-size: {size_pt}pt; color: {c}; font-weight: {weight}; background: transparent;"
