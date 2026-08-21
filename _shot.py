# -*- coding: utf-8 -*-
"""临时截图脚本：逐个窗口截图保存，供视觉验证。"""
import os
import sys

from PySide6.QtWidgets import QApplication, QScrollArea

import recommendations
import sysinfo
import design
import autostart
from config import Store
from core import Engine
from popups import ActivityPopup, WaterPopup, AudioBanner
from dialogs import StartupPopup, FullscreenPopup
from settings_window import SettingsWindow

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_shots")
os.makedirs(OUT, exist_ok=True)

app = QApplication(sys.argv)
app.processEvents()


def shot(w, name):
    w.update()
    app.processEvents()
    pix = w.grab()
    path = os.path.join(OUT, name + ".png")
    pix.save(path)
    print("saved:", path, pix.width(), "x", pix.height())


# 1. 设置界面
store = Store()
engine = Engine(store)
sw = SettingsWindow(store, engine)
sw.show()
app.processEvents()
shot(sw, "settings")
# 滚动到底部截下半部分
sb = sw.findChild(QScrollArea).verticalScrollBar()
sb.setValue(sb.maximum())
app.processEvents()
shot(sw, "settings_bottom")
sw.close()

# 2. 活动弹窗
a = ActivityPopup(recommendations.next_activity_action(), 3)
a.show()
app.processEvents()
shot(a, "activity")
a._anim.stop()

# 3. 喝水弹窗
wp = WaterPopup(recommendations.next_water_benefit(), 300)
wp.show()
app.processEvents()
shot(wp, "water")
wp._anim.stop()

# 4. 听音横幅（普通）
b = AudioBanner(300, 82, "")
b.show()
app.processEvents()
shot(b, "audio_normal")

# 5. 听音横幅（带休息提示）
b2 = AudioBanner(300, 82, "建议休息 1 小时后再使用耳机")
b2.show()
app.processEvents()
shot(b2, "audio_rest")

# 6. 开机提醒
s = StartupPopup()
s.show()
app.processEvents()
shot(s, "startup")

# 7. 全屏提醒（真实全屏 + 屏幕截图，验证毛玻璃半透明效果）
f = FullscreenPopup(5, 400)
f.show_fullscreen()
app.processEvents()
screen = app.primaryScreen()
pix = screen.grabWindow(0)
pix.save(os.path.join(OUT, "fullscreen_real.png"))
print("saved fullscreen_real", pix.width(), "x", pix.height())
f.close()

# 8. 碎裂动画中间帧（活动弹窗）
a2 = ActivityPopup(recommendations.next_activity_action(), 3)
a2.show()
app.processEvents()
a2._skip_clicked = True
a2._shatter_start = __import__("time").monotonic() - 0.3
a2.update()
app.processEvents()
shot(a2, "shatter_mid")

# 9. 火箭飞出中间帧
a3 = ActivityPopup(recommendations.next_activity_action(), 3)
a3.show()
app.processEvents()
a3._t = 8.0
a3._rocket_start = __import__("time").monotonic() - 0.4
a3._rocket_base = a3.geometry()
a3._card_h = a3.height()
a3.resize(a3.width(), a3.height() + 260)
a3._frame()   # 推进一帧：计算火箭位置并移动
app.processEvents()
shot(a3, "rocket_mid")

# 10. 悬浮红波（跳过休息文字）
a4 = ActivityPopup(recommendations.next_activity_action(), 3)
a4.show()
app.processEvents()
a4._hover = True
a4._ripple_start = __import__("time").monotonic() - 0.4
a4.update()
app.processEvents()
shot(a4, "hover_red")

# 11. 设置界面（深色）
design.is_system_dark = lambda: True
sw2 = SettingsWindow(store, engine)
sw2.show()
app.processEvents()
shot(sw2, "settings_dark")
sw2.close()
design.is_system_dark = lambda: False
design.refresh()

# 13. 快捷方式创建测试
ok, msg = autostart.create_desktop_shortcut()
print("SHORTCUT:", ok, msg)

print("ALL_DONE")
