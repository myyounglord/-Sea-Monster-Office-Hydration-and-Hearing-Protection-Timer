# -*- coding: utf-8 -*-
"""
测试文件：可单独运行，点按钮逐个打开各个窗口/弹窗，用于检查程序完成度。
    py test_windows.py
"""

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QPushButton,
                               QLabel, QHBoxLayout)

import sysinfo
import recommendations
from config import Store
from core import Engine
from popups import ActivityPopup, WaterPopup, AudioBanner
from dialogs import StartupPopup, FullscreenPopup
from settings_window import SettingsWindow

_keep = []  # 防止弹窗被垃圾回收


def _app():
    return QApplication.instance() or QApplication(sys.argv)


def _hold(w):
    _keep.append(w)
    return w


def show_activity():
    _hold(ActivityPopup(recommendations.next_activity_action(), 3)).start()


def show_water():
    _hold(WaterPopup(recommendations.next_water_benefit(), 300)).start()


def show_audio():
    screen = _app().primaryScreen().availableGeometry()
    b = AudioBanner(300, 82, "建议休息 1 小时后再使用耳机")
    b.move(screen.right() - b.width() - 16, screen.bottom() - b.height() - 16)
    b.show_top()
    _hold(b)


def show_startup():
    _hold(StartupPopup()).show_at_bottom_right()


def show_fullscreen():
    _hold(FullscreenPopup(5, 400)).show_fullscreen()


def show_settings():
    store = Store()
    engine = Engine(store)
    _hold(SettingsWindow(store, engine)).show()


def show_combined():
    """活动 + 喝水 + 听音横幅 三者堆叠显示。"""
    app = _app()
    width = max(280, sysinfo.two_coins_size()[0])
    water = _hold(WaterPopup(recommendations.next_water_benefit(), 300))
    activity = _hold(ActivityPopup(recommendations.next_activity_action(), 3))
    banner = _hold(AudioBanner(width, 45, ""))
    for w in (water, activity):
        w.resize(width, w.height())
    avail = app.primaryScreen().availableGeometry()
    items = [water.height(), activity.height(), banner.height()]
    x = avail.right() - width - 16
    cursor = avail.bottom() - 16
    positions = []
    for h in items:
        top = cursor - h
        positions.append((x, top))
        cursor = top - 6
    water.start(positions[0])
    activity.start(positions[1])
    banner.move(avail.right() - banner.width() - 16, positions[2][1])
    banner.show_top()


_fns = [
    ("活动弹窗", show_activity),
    ("喝水弹窗", show_water),
    ("听音弹窗", show_audio),
    ("开机提醒弹窗", show_startup),
    ("全屏强制提醒", show_fullscreen),
    ("设置界面", show_settings),
    ("组合弹窗(活动+喝水+听音)", show_combined),
]


def open_all(controller):
    """供主程序托盘「测试窗口」调用。"""
    controller.open_settings()
    controller._force_reminder()


def main():
    app = _app()
    win = QWidget()
    win.setWindowTitle("健康助手 · 测试面板")
    win.setStyleSheet("QPushButton{padding:8px 14px;}")
    lay = QVBoxLayout(win)
    lab = QLabel("点击按钮打开对应窗口（弹窗约 10 秒后自动关闭，可悬浮查看跳过效果）")
    lab.setWordWrap(True)
    lay.addWidget(lab)
    for name, fn in _fns:
        btn = QPushButton(name)
        btn.clicked.connect(fn)
        lay.addWidget(btn)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()