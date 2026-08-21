# -*- coding: utf-8 -*-
"""海怪 · 图形安装器（单文件 setup.exe）。

向导页：欢迎 → 选项 → 安装中 → 完成
"""

import os
import shutil
import subprocess
import sys
import tempfile
import winreg

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QProgressBar, QFileDialog, QStackedWidget,
    QFrame, QSizePolicy, QMessageBox,
)

# ---- 设计 token ----
BG = QColor("#f2f2f7")
CARD = QColor("#ffffff")
FG = QColor("#1d1d1f")
SUB = QColor("#8e8e93")
PRIMARY = QColor("#007aff")
BORDER = QColor("#e5e5ea")
SUCCESS = QColor("#34c759")

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_KEY = "SeaMonster"


def resource(name):
    """单文件运行时从 _MEIPASS 取内嵌资源。"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


def desktop_dir():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion"
                             r"\Explorer\Shell Folders")
        val, _ = winreg.QueryValueEx(key, "Desktop")
        return val
    except OSError:
        return os.path.join(os.path.expanduser("~"), "Desktop")


def make_shortcut(target, lnk_path, icon_path, args="", tmp_dir=None):
    """VBScript 创建快捷方式。tmp_dir 指定临时 VBS 文件目录。"""
    vbs = (
        'Set ws = CreateObject("WScript.Shell")\n'
        'Set s = ws.CreateShortcut("{lnk}")\n'
        's.TargetPath = "{tgt}"\n'
        's.Arguments = "{arg}"\n'
        's.WorkingDirectory = "{wd}"\n'
        '{icon_line}'
        's.Save\n'
    ).format(
        lnk=lnk_path.replace('"', '""'),
        tgt=target.replace('"', '""'),
        arg=args.replace('"', '""'),
        wd=os.path.dirname(target).replace('"', '""'),
        icon_line=('s.IconLocation = "{}"\n'.format(icon_path.replace('"', '""'))
                   if icon_path and os.path.exists(icon_path) else ""),
    )
    try:
        if tmp_dir:
            fd, vbs_path = tempfile.mkstemp(suffix=".vbs", dir=tmp_dir)
        else:
            fd, vbs_path = tempfile.mkstemp(suffix=".vbs")
        os.close(fd)
    except OSError:
        # 回退：直接在目标目录创建
        fd, vbs_path = tempfile.mkstemp(suffix=".vbs",
                                        dir=os.path.dirname(lnk_path) or os.getcwd())
        os.close(fd)
    try:
        with open(vbs_path, "w", encoding="gbk") as f:
            f.write(vbs)
        subprocess.run(["cscript", "//Nologo", vbs_path],
                       check=True, capture_output=True, timeout=20,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except Exception:
        return False
    finally:
        try:
            os.remove(vbs_path)
        except OSError:
            pass


def remove_autostart():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                             winreg.KEY_SET_VALUE)
        try:
            winreg.DeleteValue(key, APP_KEY)
        except OSError:
            pass
    except OSError:
        pass


def set_autostart(exe):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                             winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_KEY, 0, winreg.REG_SZ, '"{}"'.format(exe))
        return True
    except OSError:
        return False


class InstallWorker(QThread):
    """后台执行安装，信号：进度文字、百分比、完成/失败。"""
    progress = Signal(str, int)
    failed = Signal(str)
    done = Signal(str)

    def __init__(self, dest, desktop, autostart):
        super().__init__()
        self.dest = dest
        self.desktop = desktop
        self.autostart = autostart

    def run(self):
        try:
            self._run()
        except Exception as e:
            self.failed.emit(str(e))

    def _run(self):
        dest = self.dest
        exe = os.path.join(dest, "海怪.exe")
        icon_dir = os.path.join(dest, "icon")
        os.makedirs(icon_dir, exist_ok=True)
        app_ico = os.path.join(icon_dir, "app.ico")
        set_ico = os.path.join(icon_dir, "settings.ico")

        # 1) 清理旧版
        self.progress.emit("正在准备安装…", 5)
        remove_autostart()
        for lnk in ("海怪.lnk", "海怪 - 设置.lnk"):
            p = os.path.join(desktop_dir(), lnk)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        sm = os.path.join(os.environ.get("APPDATA", ""),
                          r"Microsoft\Windows\Start Menu\Programs\海怪")
        if os.path.isdir(sm):
            shutil.rmtree(sm, ignore_errors=True)

        # 2) 复制文件
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        os.makedirs(icon_dir, exist_ok=True)

        files = [("海怪.exe", 58), ("卸载海怪.exe", 3),
                 ("icon/app.ico", 5), ("icon/settings.ico", 5)]
        done = 10
        for name, weight in files:
            self.progress.emit("正在复制 {}…".format(name), done)
            src = resource(name.replace("/", os.sep))
            dst = os.path.join(dest, name.replace("/", os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            done += weight

        # 3) 快捷方式（桌面 + 安装目录内各一份）
        if self.desktop:
            self.progress.emit("正在创建桌面快捷方式…", 85)
            dsk = desktop_dir()
            make_shortcut(exe, os.path.join(dsk, "海怪.lnk"),
                          app_ico, "", tmp_dir=dsk)
            make_shortcut(exe, os.path.join(dsk, "海怪 - 设置.lnk"),
                          set_ico, "--settings", tmp_dir=dsk)

        # 安装目录内也放一份设置快捷方式，防止用户误删桌面图标
        make_shortcut(exe, os.path.join(dest, "海怪 - 设置.lnk"),
                      set_ico, "--settings", tmp_dir=dest)

        # 4) 自启
        if self.autostart:
            self.progress.emit("正在设置开机自启动…", 96)
            set_autostart(exe)
        else:
            remove_autostart()

        self.progress.emit("安装完成", 100)
        self.done.emit(dest)


class Installer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("海怪 安装向导")
        self.setFixedSize(560, 480)
        self.worker = None
        self._dest = ""
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QWidget { background: %s; font-family: "Microsoft YaHei UI"; }
            QLabel#Title { font-size: 22px; font-weight: 600; color: %s; }
            QLabel#SubTitle { font-size: 14px; color: %s; line-height: 1.6; }
            QLabel#Hint { font-size: 12px; color: %s; }
            QLabel#StepTitle { font-size: 13px; font-weight: 600; color: %s; }
            QLabel#Status { font-size: 13px; color: %s; }
            QLineEdit {
                background: %s; color: %s; border: 1px solid %s;
                border-radius: 8px; padding: 7px 10px; font-size: 13px;
            }
            QPushButton#Primary {
                background: %s; color: white; border: none;
                border-radius: 10px; font-size: 13px; font-weight: 600;
                padding: 10px 0; min-width: 110px;
            }
            QPushButton#Primary:hover { background: #2e8dff; }
            QPushButton#Primary:pressed { background: #005ecb; }
            QPushButton#Primary:disabled { background: #b3d7ff; }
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
            QProgressBar::chunk {
                background: %s; border-radius: 4px;
            }
        """ % (BG.name(), FG.name(), SUB.name(), SUB.name(), FG.name(),
               SUB.name(), CARD.name(), FG.name(), BORDER.name(),
               PRIMARY.name(), "#e5e5ea", FG.name(), FG.name(),
               "#e5e5ea", PRIMARY.name()))

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶部步骤指示器
        self.step_bar = QFrame()
        self.step_bar.setFixedHeight(44)
        step_lay = QHBoxLayout(self.step_bar)
        step_lay.setContentsMargins(24, 0, 24, 0)
        step_lay.setSpacing(4)
        self.step_labels = []
        for i, text in enumerate(["欢迎", "选项", "安装", "完成"]):
            lbl = QLabel(text)
            lbl.setStyleSheet("font-size: 12px; color: #c7c7cc;")
            self.step_labels.append(lbl)
            step_lay.addWidget(lbl)
            if i < 3:
                step_lay.addWidget(QLabel("›"))
        step_lay.addStretch(1)
        root.addWidget(self.step_bar)

        # 分隔线
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: #e5e5ea;")
        root.addWidget(line)

        # 内容区
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # 底部分隔线
        line2 = QFrame()
        line2.setFixedHeight(1)
        line2.setStyleSheet("background: #e5e5ea;")
        root.addWidget(line2)

        # 底部按钮区
        self.btn_bar = QFrame()
        self.btn_bar.setFixedHeight(64)
        btn_lay = QHBoxLayout(self.btn_bar)
        btn_lay.setContentsMargins(24, 0, 24, 0)
        btn_lay.addStretch(1)
        self.btn_back = QPushButton("上一步")
        self.btn_back.setObjectName("Secondary")
        self.btn_back.clicked.connect(self._go_back)
        btn_lay.addWidget(self.btn_back)
        self.btn_next = QPushButton("下一步")
        self.btn_next.setObjectName("Primary")
        self.btn_next.clicked.connect(self._go_next)
        btn_lay.addWidget(self.btn_next)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("Secondary")
        self.btn_cancel.clicked.connect(self.close)
        btn_lay.addWidget(self.btn_cancel)
        root.addWidget(self.btn_bar)

        # ---- 页 0：欢迎 ----
        p0 = QWidget()
        l0 = QVBoxLayout(p0)
        l0.setContentsMargins(40, 30, 40, 30)
        l0.setSpacing(0)
        l0.addStretch(1)

        icon_lbl = QLabel()
        icon_path = resource("app.ico")
        if os.path.exists(icon_path):
            pm = QPixmap(icon_path).scaled(96, 96, Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation)
            icon_lbl.setPixmap(pm)
        icon_lbl.setAlignment(Qt.AlignCenter)
        l0.addWidget(icon_lbl)
        l0.addSpacing(20)

        t0 = QLabel("欢迎使用 海怪")
        t0.setObjectName("Title")
        t0.setAlignment(Qt.AlignCenter)
        l0.addWidget(t0)
        l0.addSpacing(10)

        s0 = QLabel("海怪是一款贴心的健康助手，会在您工作的同时\n"
                    "提醒您活动身体、补充水分、保护听力。")
        s0.setObjectName("SubTitle")
        s0.setAlignment(Qt.AlignCenter)
        l0.addWidget(s0)
        l0.addStretch(1)
        self.stack.addWidget(p0)

        # ---- 页 1：选项 ----
        p1 = QWidget()
        l1 = QVBoxLayout(p1)
        l1.setContentsMargins(36, 24, 36, 24)
        l1.setSpacing(0)

        t1 = QLabel("安装选项")
        t1.setObjectName("Title")
        l1.addWidget(t1)
        l1.addSpacing(4)
        h1 = QLabel("请选择安装位置与要创建的快捷方式。")
        h1.setObjectName("Hint")
        l1.addWidget(h1)
        l1.addSpacing(20)

        st = QLabel("安装位置")
        st.setObjectName("StepTitle")
        l1.addWidget(st)
        l1.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.path_edit = QLineEdit()
        home = os.path.expanduser("~")
        default = os.path.join(home, "海怪")
        self.path_edit.setText(default)
        row.addWidget(self.path_edit, 1)
        browse = QPushButton("浏览…")
        browse.setObjectName("Secondary")
        browse.setFixedWidth(84)
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        l1.addLayout(row)
        l1.addSpacing(20)

        st2 = QLabel("快捷方式")
        st2.setObjectName("StepTitle")
        l1.addWidget(st2)
        l1.addSpacing(6)
        self.cb_desktop = QCheckBox("创建桌面快捷方式（海怪 + 海怪 - 设置）")
        self.cb_desktop.setChecked(True)
        l1.addWidget(self.cb_desktop)
        l1.addSpacing(16)

        st3 = QLabel("其他选项")
        st3.setObjectName("StepTitle")
        l1.addWidget(st3)
        l1.addSpacing(6)
        self.cb_auto = QCheckBox("开机自动启动")
        self.cb_auto.setChecked(True)
        l1.addWidget(self.cb_auto)
        l1.addStretch(1)
        self.stack.addWidget(p1)

        # ---- 页 2：安装中 ----
        p2 = QWidget()
        l2 = QVBoxLayout(p2)
        l2.setContentsMargins(36, 30, 36, 30)
        l2.setSpacing(0)
        l2.addStretch(1)

        t2 = QLabel("正在安装")
        t2.setObjectName("Title")
        l2.addWidget(t2)
        l2.addSpacing(8)

        self.status_lbl = QLabel("准备安装…")
        self.status_lbl.setObjectName("Status")
        l2.addWidget(self.status_lbl)
        l2.addSpacing(24)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(True)
        self.bar.setFormat("%p%")
        l2.addWidget(self.bar)
        l2.addStretch(1)
        self.stack.addWidget(p2)

        # ---- 页 3：完成 ----
        p3 = QWidget()
        l3 = QVBoxLayout(p3)
        l3.setContentsMargins(36, 30, 36, 30)
        l3.setSpacing(0)
        l3.addStretch(1)

        ok_icon = QLabel()
        ok_pm = QPixmap(64, 64)
        ok_pm.fill(Qt.transparent)
        p = QPainter(ok_pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#34c759"))
        p.drawEllipse(4, 4, 56, 56)
        p.setPen(QColor("white"))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("white"), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(22, 34, 30, 42)
        p.drawLine(30, 42, 44, 26)
        p.end()
        ok_icon.setPixmap(ok_pm)
        ok_icon.setAlignment(Qt.AlignCenter)
        l3.addWidget(ok_icon)
        l3.addSpacing(16)

        t3 = QLabel("安装完成")
        t3.setObjectName("Title")
        t3.setAlignment(Qt.AlignCenter)
        l3.addWidget(t3)
        l3.addSpacing(10)

        self.done_hint = QLabel("")
        self.done_hint.setObjectName("SubTitle")
        self.done_hint.setAlignment(Qt.AlignCenter)
        self.done_hint.setWordWrap(True)
        l3.addWidget(self.done_hint)
        l3.addStretch(1)
        self.stack.addWidget(p3)

        self._page = 0
        self._update_page()

    # ---- 导航 ----
    def _update_page(self):
        self.stack.setCurrentIndex(self._page)
        for i, lbl in enumerate(self.step_labels):
            if i == self._page:
                lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #007aff;")
            elif i < self._page:
                lbl.setStyleSheet("font-size: 12px; color: #34c759;")
            else:
                lbl.setStyleSheet("font-size: 12px; color: #c7c7cc;")

        if self._page == 0:
            self.btn_back.setVisible(False)
            self.btn_next.setText("下一步")
            self.btn_cancel.setVisible(True)
        elif self._page == 1:
            self.btn_back.setVisible(True)
            self.btn_next.setText("安装")
            self.btn_cancel.setVisible(True)
        elif self._page == 2:
            self.btn_back.setVisible(False)
            self.btn_next.setVisible(False)
            self.btn_cancel.setVisible(False)
        elif self._page == 3:
            self.btn_back.setVisible(False)
            self.btn_next.setText("完成")
            self.btn_next.setVisible(True)
            self.btn_cancel.setVisible(False)

    def _go_back(self):
        if self._page > 0:
            self._page -= 1
            self._update_page()

    def _go_next(self):
        if self._page == 0:
            self._page = 1
            self._update_page()
        elif self._page == 1:
            self._start_install()
        elif self._page == 3:
            self.close()

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "选择安装位置",
                                             self.path_edit.text())
        if d:
            self.path_edit.setText(os.path.join(d, "海怪"))

    # ---- 安装 ----
    def _start_install(self):
        base = self.path_edit.text().strip()
        if not base:
            home = os.path.expanduser("~")
            base = os.path.join(home, "海怪")
            self.path_edit.setText(base)
        dest = base if base.endswith("海怪") else os.path.join(base, "海怪")

        # 预检查写入权限
        try:
            if not os.path.exists(os.path.dirname(dest)):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest),
                                       prefix=".sea_check_")
            os.close(fd)
            os.remove(tmp)
        except (PermissionError, OSError) as e:
            QMessageBox.critical(
                self, "安装位置不可写",
                "无法写入所选目录：\n\n{}\n\n"
                "请重新选择安装位置（例如桌面或文档目录）。".format(dest))
            return

        # 杀掉正在运行的海怪避免文件锁
        try:
            out = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq 海怪.exe"],
                capture_output=True, text=True, timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW).stdout
            if "海怪.exe" in out:
                subprocess.run(["taskkill", "/F", "/IM", "海怪.exe"],
                               capture_output=True, timeout=10,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception:
            pass

        self._page = 2
        self._update_page()

        self.worker = InstallWorker(dest, self.cb_desktop.isChecked(),
                                    self.cb_auto.isChecked())
        self.worker.progress.connect(self._on_progress)
        self.worker.failed.connect(self._on_failed)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_progress(self, text, pct):
        self.status_lbl.setText(text)
        self.bar.setValue(pct)

    def _on_failed(self, msg):
        self.status_lbl.setText("安装失败：{}".format(msg))
        self.btn_next.setText("重试")
        self.btn_next.setVisible(True)
        self.btn_back.setVisible(True)
        self.btn_cancel.setVisible(True)

    def _on_done(self, dest):
        self._dest = dest
        self.done_hint.setText(
            "海怪已安装到\n{}\n\n"
            "桌面已创建「海怪」和「海怪 - 设置」快捷方式。\n"
            "如需卸载，可双击安装目录内的「卸载海怪.exe」。".format(dest))
        self._page = 3
        self._update_page()

    def _launch(self):
        if self._dest:
            try:
                subprocess.Popen([os.path.join(self._dest, "海怪.exe")],
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError:
                pass
        self.close()


def main():
    app = QApplication(sys.argv)
    ico = resource("app.ico")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))
    w = Installer()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
