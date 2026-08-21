# -*- coding: utf-8 -*-
"""计时器内核：活动/喝水倒计时 + 听音累计 + 合并与放弃/升级逻辑。"""

import datetime
import time

from PySide6.QtCore import QObject, QTimer, Signal

import recommendations
import sysinfo
import config as configmod
import i18n


MERGE_WINDOW = 20 * 60          # 另一个倒计时剩余 <=20 分钟则同时弹出
RESKIP_SEC = 10 * 60            # 放弃后 10 分钟再次提醒
FULLSCREEN_THRESHOLD = 3        # 放弃次数 > 3 触发全屏强制提醒
AUDIO_POLL_EVERY = 5            # 每 5 秒检测一次耳机


def _in_range(m, start_min, end_min):
    """判断一天中的分钟数 m 是否落在 [start, end) 区间。"""
    if end_min <= start_min:   # 视为全天
        return True
    return start_min <= m < end_min


class Engine(QObject):
    reminder = Signal(dict)        # 弹出提醒事件（负载见 _check_due）
    audio_changed = Signal(bool)   # 耳机插拔变化（参数为是否处于连接状态）

    def __init__(self, store):
        super().__init__()
        self.store = store

        # 倒计时剩余秒数
        self.activity_remaining = self._activity_interval_sec()
        self.water_remaining = self._water_interval_sec()
        # 弹窗是否正在展示（展示期暂停该类型倒计时）
        self.activity_pending = False
        self.water_pending = False

        # 听音累计
        self.listen_session_seconds = 0
        self._was_connected = False
        self._was_playing = False
        self._last_audio_time = datetime.datetime.now()
        self._tick_counter = 0
        self._audio_save_acc = 0.0    # 累计到 60 秒就落盘一次每日听音数据

        # 倒计时墙钟基准（用于无漂移计时）
        self._countdown_base = None

        self.active = True  # 是否处于工作/非午休有效时段

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    # ---- 配置便捷函数 ----
    def _activity_interval_sec(self):
        return int(self.store.get("activity_interval_min", 50)) * 60

    def _water_interval_sec(self):
        return int(self.store.get("water_interval_min", 60)) * 60

    def _gender(self):
        return self.store.get("gender", "male")

    def base_water_ml(self):
        c = self.store.get("water_amount_ml", -1)
        if c and c > 0:
            return int(c)
        return recommendations.get_recommendation(self._gender())["water_amount_ml"]

    def base_activity_min(self):
        return recommendations.get_recommendation(self._gender())["activity_duration_min"]

    def suggested_water_ml(self):
        skip = self.store.stat("skip_water", 0)
        mult = min(2.0, 1.0 + 0.5 * skip)
        return round(min(500, self.base_water_ml() * mult))

    def suggested_activity_min(self):
        skip = self.store.stat("skip_activity", 0)
        mult = min(2.0, 1.0 + 0.5 * skip)
        return round(min(10, self.base_activity_min() * mult))

    def audio_safe_sec(self):
        return int(self.store.get("audio_safe_min", 60)) * 60

    def hearing_enabled(self):
        """听力保护开关；关闭时耳机检测与听音累计全部停用。"""
        return bool(self.store.get("hearing_protection_enabled", True))

    # ---- 主循环 ----
    def _tick(self):
        self._refresh_active()
        self._tick_audio()
        self._tick_countdown()
        self._check_due()

    def _refresh_active(self):
        if not self.store.get("dnd_enabled", True):
            self.active = True
            return
        t = datetime.datetime.now()
        ws = configmod.parse_hhmm(self.store.get("work_start"), (8, 30))
        we = configmod.parse_hhmm(self.store.get("work_end"), (18, 0))
        ns = configmod.parse_hhmm(self.store.get("nap_start"), (12, 0))
        ne = configmod.parse_hhmm(self.store.get("nap_end"), (13, 30))
        m = t.hour * 60 + t.minute
        in_work = _in_range(m, ws[0] * 60 + ws[1], we[0] * 60 + we[1])
        in_nap = _in_range(m, ns[0] * 60 + ns[1], ne[0] * 60 + ne[1])
        self.active = in_work and not in_nap

    def _tick_countdown(self):
        if not self.active:
            self._countdown_base = None
            return
        # 用墙钟做无漂移计时；非活跃段切回时先建基准，避免一次扣掉整段未活跃时间
        now = time.monotonic()
        if self._countdown_base is None:
            self._countdown_base = now
            return
        dt = int(now - self._countdown_base)
        self._countdown_base = now
        if dt <= 0:
            return
        if not self.activity_pending:
            self.activity_remaining -= dt
        if not self.water_pending:
            self.water_remaining -= dt

    def _tick_audio(self):
        self._tick_counter += 1
        if self._tick_counter % AUDIO_POLL_EVERY != 0:
            return
        self._check_audio_once()

    def check_audio_now(self):
        """外部事件（如系统设备插拔消息）触发，立即重查一次耳机状态。"""
        self._check_audio_once()

    def _check_audio_once(self):
        if not self.hearing_enabled():
            return
        now = datetime.datetime.now()
        connected = sysinfo.is_headphone_connected()
        playing = self._is_playing(connected)
        if playing:
            if not self._was_playing:
                self.listen_session_seconds = 0
            elapsed = (now - self._last_audio_time).total_seconds()
            # 防止系统睡眠/挂起后第一次检测把整段睡眠计入听音
            elapsed = min(elapsed, AUDIO_POLL_EVERY * 2)
            if elapsed > 0:
                self.listen_session_seconds += elapsed
                self.store.stats["listen_seconds"] = self.store.stat("listen_seconds") + elapsed
                # 记录每日听音数据（时长 + 估算音量），供统计柱状图与专业分析
                vol_pct = sysinfo.headphone_volume()
                self.store.record_listening(elapsed, vol_pct)
                self._audio_save_acc += elapsed
                if self._audio_save_acc >= 60:
                    self.store.save()
                    self._audio_save_acc = 0.0
        else:
            if self._was_playing:
                self.store.bump("listen_sessions", 1)
                self.store.save()
        changed = self._was_connected != connected
        self._was_connected = connected
        self._was_playing = playing
        self._last_audio_time = now
        if changed:
            self.audio_changed.emit(connected)

    def _is_playing(self, connected):
        """耳机已连接且真的在放声才计为「在听」。pycaw 不可用时退化为连接即算。"""
        if not connected:
            return False
        state = sysinfo.headphone_playing_state()
        return True if state is None else bool(state)

    def listen_minutes(self):
        return int(self.listen_session_seconds // 60)

    def listen_over(self):
        return self.listen_session_seconds > self.audio_safe_sec()

    def rest_text(self):
        """听音超过健康值后给出休息建议文本。"""
        if not self.listen_over():
            return ""
        over = self.listen_session_seconds - self.audio_safe_sec()
        rest_min = max(30, int(over // 60))
        if rest_min >= 60:
            h = rest_min / 60.0
            h = round(h * 2) / 2
            if h == int(h):
                return i18n.tr("建议休息 {} 小时后再使用耳机").format(int(h))
            return i18n.tr("建议休息 {} 小时后再使用耳机").format(h)
        return i18n.tr("建议休息 {} 分钟后再使用耳机").format(rest_min)

    # ---- 到期判定与提醒 ----
    def _check_due(self):
        if not self.active:
            return
        a_due = (not self.activity_pending) and self.activity_remaining <= 0
        w_due = (not self.water_pending) and self.water_remaining <= 0
        if not a_due and not w_due:
            return

        show_a = a_due
        show_w = w_due
        if a_due and (not self.water_pending) and self.water_remaining <= MERGE_WINDOW:
            show_w = True
        if w_due and (not self.activity_pending) and self.activity_remaining <= MERGE_WINDOW:
            show_a = True

        full = ((show_a and self.store.stat("skip_activity") > FULLSCREEN_THRESHOLD)
                or (show_w and self.store.stat("skip_water") > FULLSCREEN_THRESHOLD))
        if full:
            self.activity_pending = True
            self.water_pending = True
            self.reminder.emit({"fullscreen": True})
            return

        if show_a:
            self.activity_pending = True
        if show_w:
            self.water_pending = True
        self.reminder.emit({
            "activity": show_a,
            "water": show_w,
            "activity_min": self.suggested_activity_min(),
            "water_ml": self.suggested_water_ml(),
            "skip_activity": self.store.stat("skip_activity"),
            "skip_water": self.store.stat("skip_water"),
            "fullscreen": False,
        })

    # ---- 处理用户选择 ----
    def resolve(self, kind, action):
        """kind: 'activity' / 'water'; action: 'agree' / 'skip'"""
        if kind == "activity":
            if action == "agree":
                self.store.stats["skip_activity"] = 0
                self.store.bump("activity_count", 1)
                self.activity_remaining = self._activity_interval_sec()
            else:
                self.store.bump("skip_activity", 1)
                self.activity_remaining = RESKIP_SEC
            self.activity_pending = False
        else:
            if action == "agree":
                self.store.stats["skip_water"] = 0
                self.store.stats["water_ml"] = self.store.stat("water_ml") + self.suggested_water_ml()
                self.water_remaining = self._water_interval_sec()
            else:
                self.store.bump("skip_water", 1)
                self.water_remaining = RESKIP_SEC
            self.water_pending = False
        self.store.save()

    def resolve_fullscreen(self):
        """全屏强制提醒：用户点击「好的/已完成」，恢复原始设置。"""
        self.store.stats["skip_activity"] = 0
        self.store.stats["skip_water"] = 0
        self.store.bump("activity_count", 1)
        self.store.stats["water_ml"] = self.store.stat("water_ml") + self.suggested_water_ml()
        self.activity_remaining = self._activity_interval_sec()
        self.water_remaining = self._water_interval_sec()
        self.activity_pending = False
        self.water_pending = False
        self.store.save()

    def reset_timers(self):
        """设置变化后重置倒计时。"""
        self.activity_remaining = self._activity_interval_sec()
        self.water_remaining = self._water_interval_sec()
        self.activity_pending = False
        self.water_pending = False