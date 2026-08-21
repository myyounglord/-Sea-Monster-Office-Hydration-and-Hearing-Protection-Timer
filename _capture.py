# -*- coding: utf-8 -*-
"""截图验证设置界面和安装器界面。"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.makedirs("_shots", exist_ok=True)

# 1) 截图设置界面
import config as configmod
from settings_window import SettingsWindow

app = QApplication(sys.argv)
store = configmod.Store()
sw = SettingsWindow(store, None)
sw.show()
sw.raise_()
app.processEvents()
QTimer.singleShot(800, lambda: (
    sw.grab().save("_shots/settings_ui.png"),
    sw.close(),
    app.quit()
))
app.exec()

# 2) 截图安装器欢迎页
import installer
app2 = QApplication(sys.argv)
w = installer.Installer()
w.show()
app2.processEvents()
QTimer.singleShot(800, lambda: (
    w.grab().save("_shots/installer_welcome.png"),
    w.close(),
    app2.quit()
))
app2.exec()

print("CAPTURE DONE")
