# -*- coding: utf-8 -*-
"""离屏验证 timer 内核算法：倒计时/合并/放弃升级/免打扰/跨天重置。"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg
from core import Engine, RESKIP_SEC, FULLSCREEN_THRESHOLD

passed = 0
def check(name, cond):
    global passed
    if cond:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)

import tempfile
store = cfg.Store(path=os.path.join(tempfile.gettempdir(), "_ha_test.json"))
# 隔离：保证 skip 计数为 0，避免误触全屏分支
store.stats["skip_activity"] = 0
store.stats["skip_water"] = 0
store.save()

# 1) 免打扰与工作/午休区间判定由下方 _in_range 单测覆盖（不依赖真实时钟）
import core as coremod
check("工作内非午休返回 True", coremod._in_range(10*60, 8*60, 18*60) is True)
check("在午休区间返回 True(在区间内)", coremod._in_range(12*60+30, 11*60, 13*60) is True)
check("午休结束点不含在内", coremod._in_range(13*60, 11*60, 13*60) is False)
check("跨天(end<=start)视为全天", coremod._in_range(23*60, 22*60, 6*60) is True)

# 2) 关掉免打扰 -> 永远 active
store.set("dnd_enabled", False)
eng = Engine(store)
eng._refresh_active()
check("关闭免打扰后 active=1", eng.active is True)
store.set("dnd_enabled", True)

# 4) 无漂移倒计时：直接推进 _countdown_base
eng.activity_pending = False; eng.water_pending = False
eng.activity_remaining = 60; eng.water_remaining = 60
import time as _t
eng._countdown_base = _t.monotonic() - 5
eng._tick_countdown()
check("5 秒后活动剩余=55", eng.activity_remaining == 55)
check("5 秒后喝水剩余=55", eng.water_remaining == 55)

# 5) pending 时倒计暂停
eng.activity_pending = True
eng._countdown_base = _t.monotonic() - 3
eng._tick_countdown()
check("pending 时活动剩余不变", eng.activity_remaining == 55)
check("pending 时喝水继续=52", eng.water_remaining == 52)
eng.activity_pending = False

# 6) 到期触发合并（确保 skip=0，走非全屏分支）
eng.activity_pending = False; eng.water_pending = False
eng.store.stats["skip_activity"] = 0; eng.store.stats["skip_water"] = 0
reminders = []
eng.reminder.connect(reminders.append)
eng.activity_remaining = 0; eng.water_remaining = 5*60  # 活动到期且喝水<=merge
eng.activity_pending = False; eng.water_pending = False
eng._check_due()
check("活动到期且喝水临近 -> 两者都弹", bool(reminders) and reminders[-1]["activity"] and reminders[-1]["water"])
eng.activity_pending = False; eng.water_pending = False

# 7) 放弃累加
reminders.clear()
for _ in range(FULLSCREEN_THRESHOLD + 1):
    eng.store.bump("skip_activity", 1)
eng.activity_remaining = 0; eng.water_remaining = 60*60
eng.activity_pending = False; eng.water_pending = False
eng._check_due()
check("放弃>阈值 -> 全屏", bool(reminders) and reminders[-1].get("fullscreen") is True)

# 8) 跳过 -> 10 分钟后再提醒
eng.resolve("activity", "skip")
check("skip 后剩余=RESKIP_SEC", eng.activity_remaining == RESKIP_SEC)

# 9) 跨天重置放弃次数
store.stats["skip_activity"] = 9; store.stats["date"] = "2000-01-01"
store._rollover_if_new_day()
check("跨天放弃次数清零", store.stat("skip_activity") == 0)

print("\n总通过:", passed)
sys.exit(0 if passed == 13 else 1)