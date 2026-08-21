# -*- coding: utf-8 -*-
"""健康助手 · 主程序入口（含系统托盘与提醒调度）。"""

import sys

from PySide6.QtCore import Qt, QTimer, QSharedMemory, QAbstractNativeEventFilter
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QAction
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QWidget

import config as configmod
import sysinfo
import recommendations
import autostart
import design
import i18n
from core import Engine
from popups import ActivityPopup, WaterPopup, AudioBanner
from dialogs import StartupPopup, FullscreenPopup
from settings_window import SettingsWindow

GAP = 6

_SHM = None


def _acquire_single_instance():
    """单实例：用共享内存标记。返回 False 表示已有实例在运行。"""
    global _SHM
    shm = QSharedMemory("SeaMonster_HealthAssistant_v2")
    if shm.create(1):
        _SHM = shm   # 持有引用，防止被 GC 释放
        return True
    return shm.error() != QSharedMemory.AlreadyExists


class _DeviceNotifyFilter(QAbstractNativeEventFilter):
    """原生事件过滤器：接收 Windows WM_DEVICECHANGE（设备插拔消息）。"""

    def __init__(self, on_change):
        super().__init__()
        self._on_change = on_change

    def nativeEventFilter(self, event_type, message):
        try:
            if bytes(event_type) == b"windows_generic_MSG":
                m = sysinfo.MSG.from_address(int(message))
                if m.message == sysinfo.WM_DEVICECHANGE and m.wParam in (
                        sysinfo.DBT_DEVICEARRIVAL, sysinfo.DBT_DEVICEREMOVECOMPLETE):
                    self._on_change()
        except Exception:
            pass
        return False


def make_icon(settings=False):
    ico = autostart.icon_path(settings=settings)
    if ico:
        return QIcon(ico)
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#30D158"))
    p.drawRoundedRect(8, 6, 48, 52, 14, 14)
    p.setPen(QPen(QColor("white"), 8, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(32, 22, 32, 42)
    p.drawLine(22, 32, 42, 32)
    p.end()
    return QIcon(pm)


class Controller:
    def __init__(self, app):
        self.app = app
        self.store = configmod.Store()
        self.engine = Engine(self.store)
        self.engine.reminder.connect(self._show_reminder)
        self.engine.audio_changed.connect(self._on_audio_changed)

        self._active_popups = set()
        self._banner = None
        self._settings = None

        # 预计算显示器数据（分辨率 / PPI），后续弹窗尺寸据此确定
        sysinfo.screen_info()

        self._setup_tray()
        self._setup_device_notify()
        self._startup_flow()

    # ---- 启动流程 ----
    def _startup_flow(self):
        s = StartupPopup()
        s.show_at_bottom_right()
        self._startup = s
        # 启动后立即 + 5 分钟 + 10 分钟各检查一次耳机（引擎另有 5 秒轮询兜底）
        sysinfo.is_headphone_connected()
        QTimer.singleShot(5 * 60 * 1000, sysinfo.is_headphone_connected)
        QTimer.singleShot(10 * 60 * 1000, sysinfo.is_headphone_connected)

    # ---- 托盘 ----
    def _setup_tray(self):
        self.tray = QSystemTrayIcon(make_icon(), self.app)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()
        self._rebuild_tray()

    def _rebuild_tray(self):
        self.tray.setToolTip(i18n.tr("海怪"))
        menu = QMenu()
        act_open = QAction(i18n.tr("打开设置"), menu)
        act_open.triggered.connect(self.open_settings)
        act_test = QAction(i18n.tr("测试窗口"), menu)
        act_test.triggered.connect(self._run_test_windows)
        act_now = QAction(i18n.tr("立即弹出休息提醒"), menu)
        act_now.triggered.connect(self._force_reminder)
        act_quit = QAction(i18n.tr("退出"), menu)
        act_quit.triggered.connect(self.app.quit)
        menu.addAction(act_open)
        menu.addAction(act_test)
        menu.addAction(act_now)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.open_settings()

    # ---- 耳机插拔：事件驱动（接收系统消息）+ 托盘反馈 ----
    def _setup_device_notify(self):
        """用一个隐藏窗口注册音频设备插拔通知，事件驱动、无需轮询。"""
        self._notify_host = None
        self._notify_handles = []
        self._notify_keepalive = []
        self._device_filter = None
        try:
            host = QWidget()
            host.winId()   # 强制创建原生窗口句柄以接收消息
            handles, keepalive = sysinfo.register_device_notification(int(host.winId()))
            if not handles:
                return
            self._notify_host = host
            self._notify_handles = handles
            self._notify_keepalive = keepalive
            self._device_filter = _DeviceNotifyFilter(self._on_device_change)
            self.app.installNativeEventFilter(self._device_filter)
        except Exception:
            self._notify_host = None
            self._notify_handles = []
            self._notify_keepalive = []

    def _on_device_change(self):
        # 收到系统设备插拔消息，立即重查耳机（蓝牙/USB 即时响应）
        self.engine.check_audio_now()

    def _on_audio_changed(self, connected):
        if not self.engine.hearing_enabled():
            return
        if connected:
            self.tray.showMessage(i18n.tr("海怪"), i18n.tr("检测到耳机连接，开始记录听音时间"),
                                  QSystemTrayIcon.Information, 4000)
        else:
            self.tray.showMessage(i18n.tr("海怪"), i18n.tr("耳机已断开"),
                                  QSystemTrayIcon.Information, 4000)

    def open_settings(self):
        if self._settings is None:
            self._settings = SettingsWindow(self.store, self.engine)
            self._settings.language_changed.connect(self._rebuild_tray)
        self._settings.show()
        self._settings.raise_()
        self._settings.activateWindow()

    def _run_test_windows(self):
        import test_windows
        test_windows.open_all(self)

    def _force_reminder(self):
        self._show_reminder({
            "activity": True, "water": True,
            "activity_min": self.engine.suggested_activity_min(),
            "water_ml": self.engine.suggested_water_ml(),
            "skip_activity": 0, "skip_water": 0, "fullscreen": False,
        })

    # ---- 提醒调度 ----
    def _popup_width(self):
        return max(280, sysinfo.two_coins_size()[0])

    def _show_reminder(self, payload):
        if payload.get("fullscreen"):
            self._show_fullscreen()
            return

        popups = []
        if payload.get("water"):
            w = WaterPopup(recommendations.next_water_benefit(), payload["water_ml"])
            w.resolved.connect(lambda a, k="water": self._on_resolve(k, a))
            popups.append(w)
        if payload.get("activity"):
            a = ActivityPopup(recommendations.next_activity_action(), payload["activity_min"])
            a.resolved.connect(lambda act, k="activity": self._on_resolve(k, act))
            popups.append(a)
        if not popups:
            return

        width = self._popup_width()
        for p in popups:
            p.resize(width, p.height())

        screen = self.app.primaryScreen()
        avail = screen.availableGeometry()

        # 听音横幅（最上层）
        banner = AudioBanner(width, self.engine.listen_minutes(),
                             self.engine.rest_text())
        self._banner = banner

        # 自底向上堆叠：popup(s) + banner
        items = [p.height() for p in popups] + [banner.height()]
        x = avail.right() - width - 16
        cursor = avail.bottom() - 16
        positions = []
        for h in items:
            top = cursor - h
            positions.append((x, top))
            cursor = top - GAP
        # positions 与 items 顺序一致（popups 在前，banner 最后）
        for p, pos in zip(popups, positions[:len(popups)]):
            p.start(pos)
            self._active_popups.add(p)
        banner.move(avail.right() - banner.width() - 16, positions[-1][1])
        banner.show_top()

        # 弹出时检查耳机（仅提醒时额外确认）
        sysinfo.is_headphone_connected()

    def _on_resolve(self, kind, action):
        self.engine.resolve(kind, action)
        if len(self._active_popups) <= 1:
            self._active_popups.clear()
            if self._banner:
                self._banner.hide()
                self._banner.deleteLater()
                self._banner = None
            return
        # 两个同时出现时，各自删除后统一清理
        self._active_popups = {p for p in self._active_popups if p.isVisible()}
        if not self._active_popups:
            if self._banner:
                self._banner.hide()
                self._banner.deleteLater()
                self._banner = None

    def _show_fullscreen(self):
        fs = FullscreenPopup(self.engine.suggested_activity_min(),
                             self.engine.suggested_water_ml())
        fs.agreed.connect(self._on_fullscreen_agree)
        self._fullscreen = fs
        self._fullscreen_banner = None
        fs.show_fullscreen()
        if self.engine.listen_over():
            width = self._popup_width()
            b = AudioBanner(width, self.engine.listen_minutes(),
                            self.engine.rest_text())
            screen = self.app.primaryScreen()
            g = screen.geometry()
            b.move((g.width() - b.width()) // 2, int(g.height() * 0.62))
            b.show_top()
            self._fullscreen_banner = b

    def _on_fullscreen_agree(self):
        self.engine.resolve_fullscreen()
        if self._fullscreen_banner:
            self._fullscreen_banner.hide()
            self._fullscreen_banner.deleteLater()
            self._fullscreen_banner = None


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    design.refresh()          # 随系统深浅色
    # 应用语言偏好（供托盘/设置/弹窗翻译使用）
    i18n.apply(configmod.Store().get("language", "system"))
    open_settings_only = ("--settings" in sys.argv)
    app.setWindowIcon(make_icon(settings=open_settings_only))
    if open_settings_only:
        # 仅打开设置窗口并退出（用于"设置"快捷方式入口）
        store = configmod.Store()
        sw = SettingsWindow(store, None)   # 设置模式不需要 Engine
        sw.show()
        sw.raise_()
        sw.activateWindow()
        app.setQuitOnLastWindowClosed(True)
        return app.exec()
    # 单实例：主程序模式若检测到已有实例，直接退出，避免多个托盘图标
    if not _acquire_single_instance():
        return 0
    ctrl = Controller(app)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())