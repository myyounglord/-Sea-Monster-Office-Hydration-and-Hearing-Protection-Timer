# -*- coding: utf-8 -*-
"""国际化：中 / 英切换，默认跟随系统语言。

- 代码内仍旧使用中文原文，通过 tr() 包裹。
- 英文模式下，从 _EN 字典查找对应译文；中文模式下原样返回。
- 语言来源：store「language」配置，取值 system / zh / en。
"""

from PySide6.QtCore import QLocale

_LANG = "zh"            # 运行时语言：zh / en
_STORE_LANG = "system"  # 用户偏好：system / zh / en


def detect_system_lang():
    """检测系统语言：中文返回 zh，其余返回 en。"""
    try:
        lang = QLocale.system().language()
        return "zh" if lang == QLocale.Language.Chinese else "en"
    except Exception:
        return "zh"


def apply(store_lang, system_lang=None):
    """应用语言偏好，返回实际生效语言（zh / en）。"""
    global _LANG, _STORE_LANG
    _STORE_LANG = store_lang or "system"
    if _STORE_LANG == "zh":
        _LANG = "zh"
    elif _STORE_LANG == "en":
        _LANG = "en"
    else:
        _LANG = detect_system_lang() if system_lang is None else system_lang
    return _LANG


def language():
    """当前生效语言：'zh' 或 'en'。"""
    return _LANG


def is_en():
    return _LANG == "en"


def tr(text):
    """翻译：英文模式下返回译文，否则返回原文。"""
    if _LANG == "en":
        return _EN.get(text, text)
    return text


# ---------------------------------------------------------------------------
# 英文翻译表（key 为代码中使用的原始中文原文）
# ---------------------------------------------------------------------------
_EN = {
    # ---- 通用 / 设置窗口 ----
    "海怪 · 设置": "SeaMonster · Settings",
    "设置": "Settings",
    "提醒间隔": "Reminder Intervals",
    "喝水提醒": "Water Reminder",
    "活动提醒": "Activity Reminder",
    "听音健康值": "Listening Limit",
    " 分钟": " min",
    "作息时间": "Daily Schedule",
    "休息期间免打扰": "Do Not Disturb During Rest",
    "上班时间": "Work Start",
    "下班时间": "Work End",
    "午睡开始": "Nap Start",
    "午睡结束": "Nap End",
    "推荐数据": "Recommended Data",
    "男性": "Male",
    "女性": "Female",
    "性别": "Gender",
    "应用推荐数据": "Apply Recommendations",
    "系统": "System",
    "开机自启动": "Launch at Startup",
    "听力保护": "Hearing Protection",
    "创建桌面快捷方式": "Create Desktop Shortcut",
    "语言": "Language",
    "跟随系统": "Follow System",
    "简体中文": "简体中文",
    "English": "English",
    "听音数据": "Listening Data",
    "🎧 查看听音统计柱状图": "🎧 View Listening Stats",
    "记录每日戴耳机时长与音量，生成柱状图与专业听力保护分析。":
        "Track daily headphone time & volume, with charts and expert hearing-protection analysis.",
    "系统时间：{}": "System Time: {}",
    "权威来源：": "Sources: ",
    "已应用{}推荐数据：单次饮水 {} ml，日饮水目标 {} L。":
        "Applied {} recommendations: {} ml per drink, {} L daily total.",
    "按 IOM 建议，{}单次饮水约 {} ml、日总水量 {} L。":
        "Per IOM guidance, {}: ~{} ml per drink, {} L daily total.",
    "已创建桌面快捷方式：海怪.lnk": "Desktop shortcut created: SeaMonster.lnk",
    "快捷方式创建失败：": "Failed to create shortcut: ",
    "提醒内核未运行，请重启程序。": "Reminder engine not running. Please restart.",
    "提醒内核运行正常。": "Reminder engine running.",
    "提醒内核已恢复运行。": "Reminder engine resumed.",
    "提醒内核异常，请重启程序。": "Reminder engine error. Please restart.",

    # ---- 听音统计窗口 ----
    "海怪 · 听音统计": "SeaMonster · Listening Stats",
    "🎧 听音统计": "🎧 Listening Stats",
    "每日听音时长 · 近 {} 天": "Daily Listening Time · Last {} Days",
    "安全 ≤60%": "Safe ≤60%",
    "偏高 60~80%": "High 60~80%",
    "过高 >80%": "Too High >80%",
    "无音量数据": "No Volume Data",
    "专业分析": "Expert Analysis",
    "风险评级：{}": "Risk Level: {}",
    "良好": "Good",
    "一般": "Moderate",
    "偏高": "High",
    "暂无数据": "No Data",
    "日均听音": "Avg Daily",
    "平均音量": "Avg Volume",
    "估算声压级": "Est. SPL",
    "今天": "Today",
    "小时": "hours",
    "（无法估算）": "(N/A)",
    "≈ {} dB SPL": "≈ {} dB SPL",
    "近 {} 天平均每天戴耳机 {:0.1f} 小时，平均音量 {}，{}。":
        "Over the last {} days: ~{:0.1f} hours/day wearing headphones, avg volume {}, {}.",
    "已记录听音时长，但未采集到有效音量数据（可能缺 pycaw 或无声段）。":
        "Listening time recorded, but no valid volume data captured (pycaw missing or silent).",
    "暂无听音数据。戴上耳机并播放声音后，这里会自动记录与生成分析。":
        "No listening data yet. Wear headphones and play audio — it will be recorded and analyzed here.",
    "平均音量约 {}%，明显偏高，强烈建议降低音量并缩短连续使用。":
        "Avg volume ~{}%, clearly too high — strongly lower the volume and shorten continuous use.",
    "平均音量约 {}%，已超过 WHO「60%」安全线，建议适度调低。":
        "Avg volume ~{}%, above the WHO 60% safe line — consider turning it down.",
    "平均音量约 {}%，处于安全区间，继续保持。":
        "Avg volume ~{}%, within the safe range — keep it up.",
    "日均戴耳机 {:0.1f} 小时，时长偏高，请增加休息间隔。":
        "~{:0.1f} hours/day wearing headphones — duration is high; add more breaks.",
    "日均戴耳机 {:0.1f} 小时，尚可，但要留意单次连续时长。":
        "~{:0.1f} hours/day — acceptable, but watch continuous session length.",
    "遵循「60-60」原则：音量不超过 60%，单次连续使用不超过 60 分钟。":
        "Follow the 60-60 rule: volume ≤60%, and no more than 60 min per session.",
    "每连续使用 1 小时，休息 5-10 分钟，让内耳毛细胞得以恢复。":
        "Every hour of use, rest 5–10 min to let inner-ear hair cells recover.",
    "环境越吵越不要盲目调高音量，优先使用降噪功能或换安静环境。":
        "Don't crank volume in noisy places — prefer noise cancelling or a quieter spot.",
    "优先用包耳式耳机；入耳式更贴近鼓膜，同样音量下损伤风险更高。":
        "Prefer over-ear headphones; in-ears sit closer to the eardrum and carry higher risk at equal volume.",
    "WHO：安全听力「60-60」建议": "WHO: safe-listening 60-60 guideline",
    "NIOSH：8 小时工作暴露限值 85 dBA（每增 3 dB，安全时长减半）":
        "NIOSH: 8-hour work exposure limit 85 dBA (halving time per +3 dB)",
    "注：分贝值由「系统音量 × 音频峰值」按常见耳机敏感度（满幅≈100 dB SPL）"
    "粗略估算，真实声压级取决于耳机自身硬件，仅供健康参考、不作医疗依据。":
        "Note: dB is roughly estimated from system volume × audio peak using a common "
        "headphone sensitivity model (full scale ≈100 dB SPL). Actual SPL depends on the "
        "hardware; for health reference only, not medical advice.",

    # ---- 托盘 & 弹窗 ----
    "海怪": "SeaMonster",
    "打开设置": "Settings",
    "测试窗口": "Test Windows",
    "立即弹出休息提醒": "Show Break Reminder",
    "退出": "Quit",
    "检测到耳机连接，开始记录听音时间":
        "Headphones connected — tracking listening time",
    "耳机已断开": "Headphones disconnected",
    "该喝水了": "Time to Drink Water",
    "建议饮用约 {} ml": "Drink ~{} ml",
    "该动一动了": "Time to Move",
    "建议活动约 {} 分钟": "Move for ~{} min",
    "跳过休息": "Skip Break",
    "听音时间: {} min": "Listening: {} min",
    "海怪 · 已启动": "SeaMonster · Started",
    "该休息一下了": "Time for a Break",
    "请起身活动约 {} 分钟，拉伸肩颈、走动几步":
        "Stand up, stretch your neck & shoulders, and walk a few steps for ~{} min",
    "并喝一杯水（约 {} ml），帮助身体恢复状态":
        "And drink a glass of water (~{} ml) to recover",
    "好的，已完成": "Done",
    "点击屏幕任意位置即可继续": "Click anywhere to continue",

    # ---- 核心建议 ----
    "建议休息 {} 小时后再使用耳机": "Rest ~{} hours before using headphones again",
    "建议休息 {} 分钟后再使用耳机": "Rest ~{} min before using headphones again",

    # ---- 推荐文案 ----
    "起身站立、绕座位走动 2-3 分钟": "Stand up and walk around your seat for 2–3 min",
    "伸展肩颈、扭动腰背 1-2 分钟": "Stretch neck & shoulders, twist your back for 1–2 min",
    "踮脚尖或抬腿各 20-30 次": "Do 20–30 calf raises or leg lifts",
    "起身去接一杯水、走动一圈": "Get up, grab a glass of water, and walk a lap",
    "做眼部远眺 + 肩部环绕放松": "Look into the distance + roll your shoulders",
    "一杯水能帮助身体保持专注与代谢": "A glass of water helps focus and metabolism",
    "定时补水可缓解久坐带来的疲劳": "Regular hydration eases fatigue from sitting",
    "喝水促进血液循环、让大脑更清醒": "Water boosts circulation and keeps your mind sharp",
    "别等口渴再喝，少量多次更利于吸收": "Drink before you're thirsty; small, frequent sips absorb better",
    "补水有助于保持精力和皮肤状态": "Hydration helps maintain energy and skin condition",
    "活动: {}\n饮水: {}\n耳机: {}": "Activity: {}\nWater: {}\nHeadphones: {}",
    "NIOSH / CDC（每30-60分钟起身）· Cornell Ergonomics（20-8-2）":
        "NIOSH / CDC (every 30-60 min) · Cornell Ergonomics (20-8-2)",
    "IOM 美国国家科学院医学研究所（男性 3.7L/天）":
        "IOM, National Academy of Medicine (male 3.7 L/day)",
    "IOM 美国国家科学院医学研究所（女性 2.7L/天）":
        "IOM, National Academy of Medicine (female 2.7 L/day)",
    "WHO 世界卫生组织（60-60 原则）": "WHO World Health Organization (60-60 rule)",
}