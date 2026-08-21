# -*- coding: utf-8 -*-
"""Apple 风格设计 token：颜色 / 字体 / 圆角 / 阴影 / 间距。

参考 Apple Human Interface Guidelines 与本地 Apple 设计库 token。
所有界面组件统一从这里取色、取字号，保证一致性。
支持随系统切换深色模式：启动时调用 refresh()。
"""

from PySide6.QtGui import QColor, QFont

# ---- 圆角 ----
RADIUS_CARD = 16        # 卡片圆角
RADIUS_CONTROL = 10     # 输入框 / 按钮圆角
RADIUS_PILL = 999       # 胶囊

# ---- 间距（8pt 网格）----
SP_XS = 4
SP_SM = 8
SP_MD = 12
SP_LG = 16
SP_XL = 24
SP_2XL = 32

# ---- 字体 ----
FONT_FAMILY = "Microsoft YaHei UI"

# ---- 浅色 / 深色 两套色板 ----
_LIGHT = {
    "BACKGROUND": "#f2f2f7",   # 页面底色（浅灰）
    "CARD": "#ffffff",         # 卡片背景
    "CARD_BORDER": "#e5e5ea",  # 卡片描边
    "FOREGROUND": "#1d1d1f",   # 主文字
    "SECONDARY_TEXT": "#8e8e93",
    "TERTIARY_TEXT": "#aeaeb2",
    "PRIMARY": "#007aff",
    "PRIMARY_PRESSED": "#0064d6",
    "PRIMARY_SURFACE": "#e8f2ff",   # 蓝色图标底
    "SUCCESS": "#34c759",
    "SUCCESS_SURFACE": "#e9f9ee",   # 绿色图标底
    "DESTRUCTIVE": "#ff3b30",
    "DESTRUCTIVE_SURFACE": "#ffecea",
    "SEPARATOR": "#e5e5ea",
    "INPUT_BG": "#f2f2f7",
    "CONTROL_BG": "#e5e5ea",        # 关闭按钮等小控件底
    "WHITE": "#ffffff",
    "SMOKE": "#c7c7cc",             # 火箭尾烟
    "VEIL": (250, 251, 253, 150),   # 全屏半透明纱
    "SCROLL_HANDLE": "#2e000000",   # 半透明黑（约 18%）
}
_DARK = {
    "BACKGROUND": "#000000",
    "CARD": "#1c1c1e",
    "CARD_BORDER": "#3a3a3c",
    "FOREGROUND": "#f5f5f7",
    "SECONDARY_TEXT": "#98989d",
    "TERTIARY_TEXT": "#636366",
    "PRIMARY": "#0a84ff",
    "PRIMARY_PRESSED": "#0064d6",
    "PRIMARY_SURFACE": "#12314f",
    "SUCCESS": "#30d158",
    "SUCCESS_SURFACE": "#123524",
    "DESTRUCTIVE": "#ff453a",
    "DESTRUCTIVE_SURFACE": "#3d1513",
    "SEPARATOR": "#3a3a3c",
    "INPUT_BG": "#2c2c2e",
    "CONTROL_BG": "#3a3a3c",
    "WHITE": "#ffffff",
    "SMOKE": "#48484a",
    "VEIL": (10, 10, 12, 170),
    "SCROLL_HANDLE": "#40ffffff",   # 半透明白（约 25%）
}

DARK = False


def _hex(v):
    return QColor(v)


def _apply(table):
    g = globals()
    for k, v in table.items():
        if k == "VEIL":
            g[k] = QColor(*v)
        else:
            g[k] = QColor(v)


def is_system_dark():
    """读取 Windows 系统深色模式设置。"""
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        try:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return val == 0
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False


def refresh():
    """按系统设置切换色板。"""
    global DARK
    DARK = is_system_dark()
    _apply(_DARK if DARK else _LIGHT)


# 初始为浅色
_apply(_LIGHT)


def font(size=13, weight=400, family=FONT_FAMILY):
    f = QFont(family)
    f.setPixelSize(size)
    # PySide6 需要 QFont.Weight 枚举；400=Normal, 500=Medium, 600=DemiBold, 700=Bold
    mapping = {
        400: QFont.Weight.Normal,
        500: QFont.Weight.Medium,
        600: QFont.Weight.DemiBold,
        700: QFont.Weight.Bold,
    }
    f.setWeight(mapping.get(weight, QFont.Weight.Normal))
    return f


def font_title():
    return font(17, 600)


def font_headline():
    return font(15, 600)


def font_body():
    return font(13, 400)


def font_caption():
    return font(12, 400)


def font_caption_semibold():
    return font(12, 600)


def font_metric():
    return font(28, 700)


def font_metric_unit():
    return font(13, 500)


# ---- 全局 QSS（供设置窗口等控件型界面使用）----
def global_qss():
    return """
    * { font-family: "%s"; }
    QWidget#RootPane { background: %s; }
    QLabel { color: %s; background: transparent; }
    QLabel[role="title"] { font-size: 17px; font-weight: 600; color: %s; }
    QLabel[role="headline"] { font-size: 15px; font-weight: 600; color: %s; }
    QLabel[role="body"] { font-size: 13px; color: %s; }
    QLabel[role="caption"] { font-size: 12px; color: %s; }
    QLabel[role="section"] {
        font-size: 12px; font-weight: 600; color: %s;
        text-transform: uppercase; letter-spacing: 0.4px;
    }
    QSpinBox, QTimeEdit {
        background: %s; color: %s;
        border: 1px solid %s; border-radius: %dpx;
        font-size: 13px; padding: 5px 10px;
    }
    QLineEdit {
        background: %s; color: %s;
        border: 1px solid %s; border-radius: %dpx;
        padding: 5px 10px; font-size: 13px;
        selection-background-color: %s;
    }
    QSpinBox:focus, QTimeEdit:focus, QLineEdit:focus {
        border: 1px solid %s;
    }
    QPushButton {
        background: %s; color: %s; border: none;
        border-radius: %dpx; padding: 8px 14px;
        font-size: 13px; font-weight: 600;
    }
    QPushButton:hover { background: %s; }
    QPushButton:pressed { background: %s; }
    QPushButton[variant="secondary"] {
        background: %s; color: %s;
    }
    QPushButton[variant="secondary"]:hover { background: %s; }
    QCheckBox { color: %s; font-size: 13px; }
    QRadioButton { color: %s; font-size: 13px; }
    QScrollArea { background: transparent; border: none; }
    QScrollArea > QWidget { background: transparent; }
    QScrollArea > QWidget > QWidget { background: transparent; }
    QScrollBar:vertical {
        background: transparent; width: 8px; margin: 2px;
    }
    QScrollBar::handle:vertical {
        background: %s; border-radius: 4px; min-height: 24px;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    """ % (
        FONT_FAMILY,
        BACKGROUND.name(), FOREGROUND.name(),
        FOREGROUND.name(), FOREGROUND.name(), FOREGROUND.name(),
        SECONDARY_TEXT.name(), SECONDARY_TEXT.name(),
        INPUT_BG.name(), FOREGROUND.name(), CARD_BORDER.name(), RADIUS_CONTROL,
        # QLineEdit (separate padding)
        INPUT_BG.name(), FOREGROUND.name(), CARD_BORDER.name(), RADIUS_CONTROL,
        INPUT_BG.name(),   # selection-background-color
        # focus / button
        PRIMARY.name(),
        PRIMARY.name(),
        WHITE.name(), RADIUS_CONTROL,
        PRIMARY_PRESSED.name(), PRIMARY_PRESSED.name(),
        INPUT_BG.name(), FOREGROUND.name(), CONTROL_BG.name(),
        # QCheckBox / QRadioButton
        FOREGROUND.name(),
        FOREGROUND.name(),
        SCROLL_HANDLE,
    )


def card_qss():
    """单个卡片容器的样式（带选择器，避免级联到子控件）。"""
    return (
        "QFrame#Card { background: %s; border: 1px solid %s; border-radius: %dpx; }"
        % (CARD.name(), CARD_BORDER.name(), RADIUS_CARD)
    )
