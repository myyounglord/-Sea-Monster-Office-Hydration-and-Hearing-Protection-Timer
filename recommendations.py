# -*- coding: utf-8 -*-
"""
推荐数据：男/女活动、喝水、耳机健康建议 + 权威来源名 + 建议文案轮换。

来源说明（联网检索到的权威机构）：
- 活动起身: NIOSH / CDC（美国国家职业安全卫生研究所）——建议每 30-60 分钟起身；
  Cornell University Ergonomics「20-8-2」原则（坐 20 / 站 8 / 走 2 分钟）。
- 饮水: IOM（美国国家科学院 · 医学研究所）——成年男性总水量 3.7L/天、女性 2.7L/天。
- 耳机: WHO（世界卫生组织）「60-60」原则——音量 ≤ 最大 60%、单次连续使用 ≤ 60 分钟。
"""

import i18n

RECOMMENDATIONS = {
    "male": {
        "label": "男性",
        "activity_interval_min": 50,   # 建议起身活动间隔（分钟）
        "activity_duration_min": 3,    # 每次活动时长（分钟）
        "water_interval_min": 60,      # 建议喝水间隔（分钟）
        "water_amount_ml": 300,        # 单次建议饮水量（毫升）
        "audio_safe_min": 60,          # 耳机单次安全时长（分钟）
        "daily_water_l": 3.7,          # 日总水量（升）
        "sources": {
            "activity": "NIOSH / CDC（每30-60分钟起身）· Cornell Ergonomics（20-8-2）",
            "water": "IOM 美国国家科学院医学研究所（男性 3.7L/天）",
            "audio": "WHO 世界卫生组织（60-60 原则）",
        },
    },
    "female": {
        "label": "女性",
        "activity_interval_min": 50,
        "activity_duration_min": 3,
        "water_interval_min": 60,
        "water_amount_ml": 250,
        "audio_safe_min": 60,
        "daily_water_l": 2.7,
        "sources": {
            "activity": "NIOSH / CDC（每30-60分钟起身）· Cornell Ergonomics（20-8-2）",
            "water": "IOM 美国国家科学院医学研究所（女性 2.7L/天）",
            "audio": "WHO 世界卫生组织（60-60 原则）",
        },
    },
}

# 活动动作建议（提醒时轮换）
ACTIVITY_ACTIONS = [
    "起身站立、绕座位走动 2-3 分钟",
    "伸展肩颈、扭动腰背 1-2 分钟",
    "踮脚尖或抬腿各 20-30 次",
    "起身去接一杯水、走动一圈",
    "做眼部远眺 + 肩部环绕放松",
]

# 喝水好处建议（提醒时轮换）
WATER_BENEFITS = [
    "一杯水能帮助身体保持专注与代谢",
    "定时补水可缓解久坐带来的疲劳",
    "喝水促进血液循环、让大脑更清醒",
    "别等口渴再喝，少量多次更利于吸收",
    "补水有助于保持精力和皮肤状态",
]

_action_idx = 0
_water_idx = 0


def next_activity_action():
    global _action_idx
    text = ACTIVITY_ACTIONS[_action_idx % len(ACTIVITY_ACTIONS)]
    _action_idx += 1
    return i18n.tr(text)


def next_water_benefit():
    global _water_idx
    text = WATER_BENEFITS[_water_idx % len(WATER_BENEFITS)]
    _water_idx += 1
    return i18n.tr(text)


def get_recommendation(gender):
    r = RECOMMENDATIONS.get(gender, RECOMMENDATIONS["male"])
    out = dict(r)
    out["label"] = i18n.tr(r["label"])
    return out


def source_text(gender):
    r = get_recommendation(gender)
    return i18n.tr("活动: {}\n饮水: {}\n耳机: {}").format(
        i18n.tr(r["sources"]["activity"]),
        i18n.tr(r["sources"]["water"]),
        i18n.tr(r["sources"]["audio"]),
    )