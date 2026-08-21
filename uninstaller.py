# -*- coding: utf-8 -*-
"""海怪 · 一键卸载程序（单文件 卸载海怪.exe）。

安装时被复制到海怪安装目录内，双击即可彻底卸载：
  1. 结束正在运行的海怪
  2. 移除开机自启动（注册表）
  3. 删除桌面 / 开始菜单快捷方式
  4. 删除程序文件与图标
  5. 可选删除用户数据（%APPDATA%\\海怪）
  6. 卸载完成后删除自身及安装目录
"""

import os
import shutil
import subprocess
import sys
import tempfile
import winreg

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QProgressBar, QStackedWidget, QFrame, QMessageBox,
)

# ---- 设计 token ----
BG = QColor("#f2f2f7")
FG = QColor("#1d1d1f")
SUB = QColor("#8e8e93")
PRIMARY = QColor("#007aff")
BORDER = QColor("#e5e5ea")
DESTRUCTIVE = QColor("#ff3b30")
SUCCESS = QColor("#34c759")

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_KEY = "SeaMonster"
EXE_NAME = "海怪.exe"


def install_dir():
    """安装目录：打包时为卸载器 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def desktop_dir():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion"
                             r"\Explorer\Shell Folders")
        val, _ = winreg.QueryValueEx(key, "Desktop")
        return val
    except OSError:
        return os.path.join(os.path.expanduser("~"), "Desktop")


def start_menu_dir():
    return os.path.join(os.environ.get("APPDATA", ""),
                        r"Microsoft\Windows\Start Menu\Programs\海怪")


def user_data_dir():
    return os.path.join(os.environ.get("APPDATA", ""), "海怪")


def remove_autostart():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                             winreg.KEY_SET_VALUE)
        try:
            winreg.DeleteValue(key, APP_KEY)
        except OSError:
            pass
        winreg.CloseKey(key)
    except OSError:
        pass


def kill_process(name):
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq {}".format(name)],
            capture_output=True, text=True, timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW).stdout
        if name in out:
            subprocess.run(["taskkill", "/F", "/IM", name],
                           capture_output=True, timeout=10,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    except Exception:
        pass


def schedule_self_delete(folder):
    """写一个临时批处理，等待卸载器退出后删除安装目录与自身。"""
    exe = os.path.abspath(sys.executable) if getattr(sys, "frozen", False) else ""
    bat = os.path.join(tempfile.gettempdir(), "sea_uninst_cleanup.bat")
    lines = ["@echo off", 'cd /d "%TEMP%"']
    if exe:
        lines += [
            ":loop",
            'del /f /q "{}" >nul 2>&1'.format(exe),
            'if exist "{}" ('.format(exe),
            "  ping 127.0.0.1 -n 1 >nul",
            "  goto loop",
            ")",
        ]
    lines += [
        'rd /s /q "{}"'.format(folder),
        'del "%~f0"',
    ]
    try:
        with open(bat, "w", encoding="gbk") as f:
            f.write("\r\n".join(lines))
        flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        subprocess.Popen(["cmd", "/c", bat], shell=False, creationflags=flags)
    except Exception:
        pass


class UninstallWorker(QThread):
    """后台执行卸载。"""
    progress = Signal(str, int)
    failed = Signal(str)
    done = Signal()

    def __init__(self, remove_data):
        super().__init__()
        self.remove_data = remove_data

    def run(self):
        try:
            self._run()
        except Exception as e:
            self.failed.emit(str(e))

    def _run(self):
        d = install_dir()

        # 1) 关闭正在运行的海怪
        self.progress.emit("正在关闭海怪…", 8)
        kill_process(EXE_NAME)

        # 2) 移除开机自启动
        self.progress.emit("正在移除开机自启动…", 25)
        remove_autostart()

        # 3) 删除桌面快捷方式
        self.progress.emit("正在删除桌面快捷方式…", 45)
        for lnk in ("海怪.lnk", "海怪 - 设置.lnk"):
            p = os.path.join(desktop_dir(), lnk)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass

        # 4) 删除开始菜单快捷方式（含“卸载 海怪”）
        self.progress.emit("正在删除开始菜单快捷方式…", 60)
        sm = start_menu_dir()
        if os.path.isdir(sm):
            shutil.rmtree(sm, ignore_errors=True)

        # 5) 用户数据（可选）
        if self.remove_data:
            self.progress.emit("正在删除用户数据…", 75)
            ud = user_data_dir()
            if os.path.isdir(ud):
                shutil.rmtree(ud, ignore_errors=True)

        # 6) 删除程序文件（保留卸载器自身，最后清理）
        self.progress.emit("正在删除程序文件…", 90)
        for name in (EXE_NAME, "海怪 - 设置.lnk"):
            p = os.path.join(d, name)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        icon_dir = os.path.join(d, "icon")
        if os.path.isdir(icon_dir):
            shutil.rmtree(icon_dir, ignore_errors=True)

        # 7) 安排删除卸载器自身与安装目录
        self.progress.emit("正在清理卸载程序…", 96)
        schedule_self_delete(d)

        self.progress.emit("卸载完成", 100)
        self.done.emit()


class Uninstaller(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("海怪 卸载程序")
        self.setFixedSize(520, 420)
        self.worker = None
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QWidget { background: %s; font-family: "Microsoft YaHei UI"; }
            QLabel#Title { font-size: 22px; font-weight: 600; color: %s; }
            QLabel#SubTitle { font-size: 13px; color: %s; }
            QLabel#Hint { font-size: 12px; color: %s; }
            QLabel#Status { font-size: 13px; color: %s; }
            QPushButton#Primary {
                background: %s; color: white; border: none;
                border-radius: 10px; font-size: 13px; font-weight: 600;
                padding: 10px 0; min-width: 110px;
            }
            QPushButton#Primary:hover { background: #ff5a4f; }
            QPushButton#Primary:pressed { background: #d63027; }
            QPushButton#Primary:disabled { background: #f3a8a3; }
            QPushButton#Secondary {
                background: %s; color: %s; border: none;
                border-radius: 10px; font-size: 13px; font-weight: 600;
                padding: 10px 0; min-width: 90px;
            }
            QPushButton#Secondary:hover { background: #d9d9de; }
            QCheckBox { color: %s; font-size: 13px; }
            QProgressBar {
                background: %s; border: none; border-radius: 4px;
                height: 10px; text-align: center;
            }
            QProgressBar::chunk { background: %s; border-radius: 4px; }
        """ % (BG.name(), FG.name(), SUB.name(), SUB.name(), SUB.name(),
               DESTRUCTIVE.name(), "#e5e5ea", FG.name(), FG.name(),
               "#e5e5ea", PRIMARY.name()))

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(0)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # ---- 页 0：确认 ----
        p0 = QWidget()
        l0 = QVBoxLayout(p0)
        l0.setContentsMargins(0, 0, 0, 0)
        l0.setSpacing(0)
        l0.addStretch(1)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(self._minus_icon(96))
        icon_lbl.setAlignment(Qt.AlignCenter)
        l0.addWidget(icon_lbl)
        l0.addSpacing(18)

        t0 = QLabel("卸载 海怪")
        t0.setObjectName("Title")
        t0.setAlignment(Qt.AlignCenter)
        l0.addWidget(t0)
        l0.addSpacing(12)

        s0 = QLabel("即将从这台电脑上移除海怪。\n"
                    "桌面、开始菜单快捷方式与开机自启动也会一并清除。")
        s0.setObjectName("SubTitle")
        s0.setAlignment(Qt.AlignCenter)
        l0.addWidget(s0)
        l0.addSpacing(18)

        self.cb_data = QCheckBox("同时删除用户数据（饮水 / 活动记录与偏好设置）")
        self.cb_data.setChecked(False)
        self.cb_data.setStyleSheet("color: %s;" % SUB.name())
        l0.addWidget(self.cb_data)
        l0.addStretch(1)
        self.stack.addWidget(p0)

        # ---- 页 1：卸载中 ----
        p1 = QWidget()
        l1 = QVBoxLayout(p1)
        l1.setContentsMargins(0, 20, 0, 0)
        l1.setSpacing(0)
        l1.addStretch(1)

        t1 = QLabel("正在卸载")
        t1.setObjectName("Title")
        t1.setAlignment(Qt.AlignCenter)
        l1.addWidget(t1)
        l1.addSpacing(10)

        self.status_lbl = QLabel("准备卸载…")
        self.status_lbl.setObjectName("Status")
        self.status_lbl.setAlignment(Qt.AlignCenter)
        l1.addWidget(self.status_lbl)
        l1.addSpacing(24)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(True)
        self.bar.setFormat("%p%")
        l1.addWidget(self.bar)
        l1.addStretch(1)
        self.stack.addWidget(p1)

        # ---- 页 2：完成 ----
        p2 = QWidget()
        l2 = QVBoxLayout(p2)
        l2.setContentsMargins(0, 20, 0, 0)
        l2.setSpacing(0)
        l2.addStretch(1)

        ok_lbl = QLabel()
        ok_lbl.setPixmap(self._check_icon(72))
        ok_lbl.setAlignment(Qt.AlignCenter)
        l2.addWidget(ok_lbl)
        l2.addSpacing(16)

        t2 = QLabel("卸载完成")
        t2.setObjectName("Title")
        t2.setAlignment(Qt.AlignCenter)
        l2.addWidget(t2)
        l2.addSpacing(10)

        s2 = QLabel("海怪已从这台电脑上移除。")
        s2.setObjectName("SubTitle")
        s2.setAlignment(Qt.AlignCenter)
        l2.addWidget(s2)
        l2.addStretch(1)
        self.stack.addWidget(p2)

        # 底部按钮
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("Secondary")
        self.btn_cancel.clicked.connect(self.close)
        btn_row.addWidget(self.btn_cancel)
        self.btn_uninstall = QPushButton("卸载")
        self.btn_uninstall.setObjectName("Primary")
        self.btn_uninstall.clicked.connect(self._start)
        btn_row.addWidget(self.btn_uninstall)
        self.btn_finish = QPushButton("完成")
        self.btn_finish.setObjectName("Primary")
        self.btn_finish.setStyleSheet(
            "QPushButton#Primary { background: %s; }"
            "QPushButton#Primary:hover { background: #2e8dff; }"
            "QPushButton#Primary:pressed { background: #005ecb; }"
            % PRIMARY.name())
        self.btn_finish.clicked.connect(self.close)
        self.btn_finish.setVisible(False)
        btn_row.addWidget(self.btn_finish)
        root.addLayout(btn_row)

    # ---- 图标 ----
    def _minus_icon(self, size):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(DESTRUCTIVE)
        p.drawEllipse(0, 0, size, size)
        p.setPen(QPen(QColor("white"), 10, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(int(size * 0.25), size // 2, int(size * 0.75), size // 2)
        p.end()
        return pm

    def _check_icon(self, size):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(SUCCESS)
        p.drawEllipse(0, 0, size, size)
        p.setPen(QPen(QColor("white"), 6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(int(size * 0.28), int(size * 0.52),
                   int(size * 0.45), int(size * 0.68))
        p.drawLine(int(size * 0.45), int(size * 0.68),
                   int(size * 0.74), int(size * 0.32))
        p.end()
        return pm

    # ---- 流程 ----
    @staticmethod
    def _message_box(title, text, icon=QMessageBox.NoIcon,
                     buttons=QMessageBox.Ok, default=QMessageBox.Ok):
        """带深色文字样式的消息框，避免继承主窗口白色文字样式。"""
        box = QMessageBox()
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(icon)
        box.setStandardButtons(buttons)
        box.setDefaultButton(default)
        box.setStyleSheet(
            "QMessageBox { background: #ffffff; }"
            "QLabel { color: #1d1d1f; font-size: 13px; }"
            "QPushButton { color: #1d1d1f; background: #e5e5ea;"
            " border: none; border-radius: 6px; padding: 6px 16px;"
            " min-width: 60px; }"
            "QPushButton:hover { background: #d9d9de; }"
        )
        return box

    def _start(self):
        if not getattr(sys, "frozen", False):
            self._message_box("开发模式",
                              "卸载程序需以打包后的“卸载海怪.exe”运行。",
                              QMessageBox.Warning).exec()
            return

        d = install_dir()
        if not os.path.exists(os.path.join(d, EXE_NAME)):
            self._message_box(
                "无法卸载",
                "未在当前目录找到海怪程序。\n"
                "请将“卸载海怪.exe”放到海怪安装目录内运行。",
                QMessageBox.Warning).exec()
            return

        confirm = self._message_box(
            "确认卸载", "确定要卸载海怪吗？此操作不可撤销。",
            QMessageBox.Question,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No).exec()
        if confirm != QMessageBox.Yes:
            return

        self.btn_cancel.setVisible(False)
        self.btn_uninstall.setVisible(False)
        self.stack.setCurrentIndex(1)

        self.worker = UninstallWorker(self.cb_data.isChecked())
        self.worker.progress.connect(self._on_progress)
        self.worker.failed.connect(self._on_failed)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_progress(self, text, pct):
        self.status_lbl.setText(text)
        self.bar.setValue(pct)

    def _on_failed(self, msg):
        self.status_lbl.setText("卸载失败：{}".format(msg))
        self.btn_cancel.setVisible(True)
        self.btn_uninstall.setText("重试")
        self.btn_uninstall.setVisible(True)

    def _on_done(self):
        self.stack.setCurrentIndex(2)
        self.btn_finish.setVisible(True)


def main():
    app = QApplication(sys.argv)
    if getattr(sys, "frozen", False):
        app.setWindowIcon(QIcon(sys.executable))
    w = Uninstaller()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()