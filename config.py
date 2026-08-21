# -*- coding: utf-8 -*-
"""配置与用户/每日统计数据的持久化（data.json）。"""

import os
import sys
import json
import datetime


def app_dir():
    """用户数据目录：Windows 用 %APPDATA%\\海怪，确保安装到系统盘也能写。"""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "海怪")
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            d = os.path.dirname(os.path.abspath(__file__))
    else:
        d = os.path.dirname(os.path.abspath(__file__))
    return d


DATA_PATH = os.path.join(app_dir(), "data.json")

DEFAULT_CONFIG = {
    "activity_interval_min": 50,   # 活动倒计时间隔（分钟）
    "water_interval_min": 60,      # 喝水倒计时间隔（分钟）
    "audio_safe_min": 60,          # 听音健康值（分钟）
    "gender": "male",              # male / female
    "work_start": "08:30",         # 上班时间
    "work_end": "18:00",           # 下班时间
    "nap_start": "12:00",          # 午休开始
    "nap_end": "13:30",            # 午休结束
    "autostart": False,            # 是否开机自启动
    "dnd_enabled": True,           # 休息期间免打扰
    "hearing_protection_enabled": True,  # 听力保护（耳机检测与听音计时）开关
    "water_amount_ml": -1,         # 单次饮水量；-1 表示跟随性别推荐
    "language": "system",          # 语言偏好：system（跟随系统）/ zh / en
}

DEFAULT_STATS = {
    "date": "",                    # 统计所属日期 YYYY-MM-DD
    "water_ml": 0,                 # 今天喝水量（毫升）
    "activity_count": 0,           # 今天活动（休息）次数
    "listen_seconds": 0,           # 累计听音秒数
    "listen_sessions": 0,          # 听音次数（用于平均）
    "skip_activity": 0,            # 活动放弃次数
    "skip_water": 0,               # 喝水放弃次数
}


class Store:
    """加载/保存 JSON，带默认值合并与每日重置。"""

    def __init__(self, path=DATA_PATH):
        self.path = path
        self.config = dict(DEFAULT_CONFIG)
        self.stats = dict(DEFAULT_STATS)
        self.listening = {}      # 每日听音历史 {date: {"seconds":.., "vol_weighted":..}}
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        cfg = data.get("config", {})
        st = data.get("stats", {})
        ls = data.get("listening", {})
        for k, v in DEFAULT_CONFIG.items():
            self.config[k] = cfg.get(k, v)
        for k, v in DEFAULT_STATS.items():
            self.stats[k] = st.get(k, v)
        self.listening = {}
        for d, e in (ls.items() if isinstance(ls, dict) else []):
            if isinstance(e, dict):
                self.listening[str(d)] = {
                    "seconds": float(e.get("seconds", 0) or 0),
                    "vol_weighted": float(e.get("vol_weighted", 0) or 0),
                    "vol_seconds": float(e.get("vol_seconds", 0) or 0),
                }
        self._rollover_if_new_day()

    def _rollover_if_new_day(self):
        today = datetime.date.today().strftime("%Y-%m-%d")
        if self.stats.get("date") != today:
            self.stats = dict(DEFAULT_STATS)
            self.stats["date"] = today
            # 放弃次数跨天清空
            self.stats["skip_activity"] = 0
            self.stats["skip_water"] = 0

    def save(self):
        self._rollover_if_new_day()
        self._prune_listening()
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"config": self.config, "stats": self.stats,
                           "listening": self.listening},
                          f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    # ---- 每日听音数据 ----
    def record_listening(self, seconds, volume_percent):
        """累计今日听音时长（秒）与「音量百分比 × 秒」加权值。

        volume_percent: 0-100 的当前估算音量百分比；为 None 表示读不到，
        此时只累计时长，不累计音量（平均音量按有音量数据的时段计算）。
        """
        self._rollover_if_new_day()
        day = datetime.date.today().strftime("%Y-%m-%d")
        entry = self.listening.setdefault(day, {"seconds": 0.0, "vol_weighted": 0.0, "vol_seconds": 0.0})
        sec = float(seconds)
        entry["seconds"] += sec
        if volume_percent is not None:
            entry["vol_weighted"] += float(volume_percent) * sec
            entry["vol_seconds"] += sec

    def _prune_listening(self, keep=30):
        """只保留最近 keep 天，防止数据文件无限膨胀。"""
        if len(self.listening) <= keep:
            return
        for k in sorted(self.listening.keys())[:-keep]:
            self.listening.pop(k, None)

    def listening_history(self, days=14):
        """返回最近 days 天（含今天）的听音历史，按日期升序。

        每项：{"date","seconds","volume_percent"}；volume_percent 为 None
        表示当天无有效音量数据。
        """
        today = datetime.date.today()
        out = []
        for i in range(days - 1, -1, -1):
            d = (today - datetime.timedelta(days=i)).strftime("%Y-%m-%d")
            e = self.listening.get(d, {"seconds": 0.0, "vol_weighted": 0.0, "vol_seconds": 0.0})
            sec = e.get("seconds", 0.0) or 0.0
            vw = e.get("vol_weighted", 0.0) or 0.0
            vs = e.get("vol_seconds", 0.0) or 0.0
            vol = round(vw / vs, 1) if vs > 0 else None
            out.append({"date": d, "seconds": sec, "volume_percent": vol})
        return out

    # ---- 便捷读写 ----
    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value

    def stat(self, key, default=0):
        return self.stats.get(key, default)

    def bump(self, key, amount=1):
        self.stats[key] = self.stats.get(key, 0) + amount


def parse_hhmm(text, default=None):
    """'08:30' -> (8, 30)；解析失败返回 default。"""
    try:
        h, m = text.strip().split(":")
        return int(h), int(m)
    except Exception:
        return default