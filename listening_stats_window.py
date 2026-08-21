# -*- coding: utf-8 -*-
"""听音统计窗口：每日听音柱状图 + 专业听力保护分析。

- 柱状图：QPainter 原生自绘（直接标签、语义配色、冗余编码），无需 QtCharts 依赖。
- 分析：基于实测「时长 + 估算音量」推导平均分贝，结合 WHO「60-60」与
  NIOSH 暴露限值给出分级的专业建议。
"""

import datetime
import math

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QBitmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QLabel, QPushButton, QScrollArea, QFrame)

import design
import sysinfo
import i18n

DAYS = 7          # 柱状图展示的天数

# 语义配色（不随深浅色变化，作为柱体填充色 + 图例）
C_SAFE = QColor("#34c759")     # 安全（≤60%）
C_WARN = QColor("#ff9f0a")     # 偏高（60~80%）
C_HIGH = QColor("#ff3b30")     # 过高（>80%）
C_NONE = QColor("#c7c7cc")     # 无音量数据


def _vol_color(pct):
    if pct is None:
        return C_NONE
    if pct <= 60:
        return C_SAFE
    if pct <= 80:
        return C_WARN
    return C_HIGH


def analyze(history):
    """对最近若干天的听音历史做汇总，返回展示与建议所需的结构化数据。

    history: config.Store.listening_history() 的结果（list[dict]）。
    """
    total_sec = sum(h["seconds"] for h in history)
    days_total = max(1, len(history))
    active_days = sum(1 for h in history if h["seconds"] > 0)
    avg_sec_per_day = total_sec / days_total

    vw_total = 0.0
    vw_sec = 0.0
    for h in history:
        if h["volume_percent"] is not None:
            vw_total += h["volume_percent"] * h["seconds"]
            vw_sec += h["seconds"]
    avg_volume = round(vw_total / vw_sec, 1) if vw_sec > 0 else None
    est_spl = sysinfo.estimate_spl(avg_volume)

    avg_hours_per_day = avg_sec_per_day / 3600.0
    return {
        "total_sec": total_sec,
        "active_days": active_days,
        "avg_hours_per_day": avg_hours_per_day,
        "avg_volume": avg_volume,
        "est_spl": est_spl,
    }


def risk_level(avg_hours, avg_volume):
    """综合平均音量与日均时长给一个稳健的风险评级文本。

    音量为主（WHO 60% 安全线），时长为辅助加权。
    """
    if avg_hours <= 0:
        return i18n.tr("暂无数据")
    vol = avg_volume
    if vol is not None and vol > 60:
        base = 2            # 偏高
    elif vol is not None and vol > 40:
        base = 1            # 一般
    else:
        base = 0            # 良好
    if avg_hours >= 2.0:
        base = max(base, 2)
    elif avg_hours >= 1.0 and base == 0:
        base = 1
    return i18n.tr(["良好", "一般", "偏高"][base])


def build_advice(info):
    """返回 (摘要行, [建议列表], [来源列表])。"""
    avg_vol = info["avg_volume"]
    avg_h = info["avg_hours_per_day"]

    advice = []
    # 个性化建议（以音量百分比为主；dB 估算仅在摘要/指标中作参考）
    if avg_vol is not None and avg_vol > 80:
        advice.append(i18n.tr("平均音量约 {}%，明显偏高，强烈建议降低音量并缩短连续使用。").format(avg_vol))
    elif avg_vol is not None and avg_vol > 60:
        advice.append(i18n.tr("平均音量约 {}%，已超过 WHO「60%」安全线，建议适度调低。").format(avg_vol))
    elif avg_vol is not None and avg_vol <= 40:
        advice.append(i18n.tr("平均音量约 {}%，处于安全区间，继续保持。").format(avg_vol))
    if avg_h >= 2.0:
        advice.append(i18n.tr("日均戴耳机 {:0.1f} 小时，时长偏高，请增加休息间隔。").format(avg_h))
    elif avg_h >= 1.0:
        advice.append(i18n.tr("日均戴耳机 {:0.1f} 小时，尚可，但要留意单次连续时长。").format(avg_h))

    # 通用专业建议（始终给出）
    advice += [
        i18n.tr("遵循「60-60」原则：音量不超过 60%，单次连续使用不超过 60 分钟。"),
        i18n.tr("每连续使用 1 小时，休息 5-10 分钟，让内耳毛细胞得以恢复。"),
        i18n.tr("环境越吵越不要盲目调高音量，优先使用降噪功能或换安静环境。"),
        i18n.tr("优先用包耳式耳机；入耳式更贴近鼓膜，同样音量下损伤风险更高。"),
    ]

    sources = [
        i18n.tr("WHO：安全听力「60-60」建议"),
        i18n.tr("NIOSH：8 小时工作暴露限值 85 dBA（每增 3 dB，安全时长减半）"),
    ]

    if info["avg_volume"] is None and info["active_days"] > 0:
        summary = i18n.tr("已记录听音时长，但未采集到有效音量数据（可能缺 pycaw 或无声段）。")
    elif info["avg_volume"] is None:
        summary = i18n.tr("暂无听音数据。戴上耳机并播放声音后，这里会自动记录与生成分析。")
    else:
        vol_txt = "{}%".format(info["avg_volume"])
        spl_txt = (i18n.tr("≈ {} dB SPL").format(info["est_spl"])
                   if info["est_spl"] is not None else i18n.tr("（无法估算）"))
        summary = i18n.tr("近 {} 天平均每天戴耳机 {:0.1f} 小时，平均音量 {}，{}。").format(
            DAYS, info["avg_hours_per_day"], vol_txt, spl_txt)
    return summary, advice, sources


class BarChart(QWidget):
    """自绘柱状图：柱高 = 每日听音时长（小时）；柱色 = 平均音量等级。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bars = []   # [(label, hours, volume_percent)]
        self.setMinimumHeight(220)

    def set_data(self, bars):
        self._bars = bars
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        if not self._bars or h < 60:
            p.end()
            return

        left, right = 34, 8
        top, bottom = 22, 30
        plot_w = w - left - right
        plot_h = h - top - bottom
        if plot_w <= 10 or plot_h <= 10:
            p.end()
            return

        fg = design.FOREGROUND
        sec = design.SECONDARY_TEXT
        grid_c = design.CARD_BORDER

        max_hours = max([b[1] for b in self._bars] + [1.0])
        max_hours = max(2.0, math.ceil(max_hours))

        # 网格 + Y 轴刻度
        p.setPen(QPen(grid_c, 1))
        label_font = design.font_caption()
        p.setFont(label_font)
        for k in range(5):
            val = max_hours * k / 4.0
            y = top + plot_h - (val / max_hours) * plot_h
            p.setPen(QPen(grid_c, 1))
            p.drawLine(int(left), int(y), int(w - right), int(y))
            p.setPen(sec)
            txt = ("{:g}".format(val)) if val < 10 else ("{:.0f}".format(val))
            p.drawText(QRectF(0, y - 8, left - 6, 16),
                       Qt.AlignRight | Qt.AlignVCenter, txt)
        # Y 轴单位
        p.setPen(sec)
        p.setFont(design.font_caption())
        p.drawText(QRectF(0, 0, left - 6, 14), Qt.AlignRight, i18n.tr("小时"))

        n = len(self._bars)
        slot = plot_w / n
        bar_w = slot * 0.55
        body_font = design.font_caption()
        xl_font = design.font_caption()

        for i, (label, hours, vol) in enumerate(self._bars):
            cx = left + slot * i + slot / 2.0
            bar_h = (hours / max_hours) * plot_h
            y_top = top + plot_h - bar_h

            color = _vol_color(vol)
            p.setPen(Qt.NoPen)
            if bar_h < 2.0:
                # 无数据/极短：画一条基线
                p.setBrush(color)
                p.drawRoundedRect(QRectF(cx - bar_w / 2.0, top + plot_h - 2,
                                         bar_w, 2.0), 1, 1)
            else:
                p.setBrush(color)
                p.drawRoundedRect(QRectF(cx - bar_w / 2.0, y_top, bar_w, bar_h), 3, 3)

            # 柱顶时长标签
            if hours > 0:
                p.setPen(fg)
                p.setFont(body_font)
                p.drawText(QRectF(cx - slot / 2.0, y_top - 20, slot, 16),
                           Qt.AlignHCenter | Qt.AlignBottom,
                           "{:0.1f}h".format(hours))
                # 柱内音量标签（高度足够才画）
                if bar_h >= 22 and vol is not None:
                    p.setPen(QColor("white"))
                    p.drawText(QRectF(cx - slot / 2.0, y_top + 2, slot, 16),
                               Qt.AlignHCenter | Qt.AlignVCenter,
                               "{:.0f}%".format(vol))

            # X 轴日期标签
            p.setPen(sec)
            p.setFont(xl_font)
            p.drawText(QRectF(cx - slot / 2.0, top + plot_h + 4, slot, 18),
                       Qt.AlignHCenter | Qt.AlignTop, label)

        p.end()


class ListeningStatsWindow(QWidget):
    def __init__(self, store):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.store = store
        self.setWindowTitle(i18n.tr("海怪 · 听音统计"))
        self.setObjectName("RootPane")
        self.setFixedSize(470, 680)
        self._drag = None
        design.refresh()
        self._build_ui()
        self._refresh()

    # ---- 圆角遮罩 ----
    def _apply_mask(self):
        bmp = QBitmap(self.size())
        bmp.fill(Qt.color0)
        p = QPainter(bmp)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.color1)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(0, 0, self.width(), self.height(),
                          design.RADIUS_CARD, design.RADIUS_CARD)
        p.end()
        self.setMask(bmp)

    def resizeEvent(self, e):
        self._apply_mask()
        super().resizeEvent(e)

    # ---- UI ----
    def _build_ui(self):
        self.setStyleSheet(design.global_qss())
        outer = QVBoxLayout(self)
        outer.setContentsMargins(design.SP_XL, design.SP_XL, design.SP_XL, design.SP_LG)
        outer.setSpacing(design.SP_LG)

        # 标题栏
        header = QHBoxLayout()
        header.setSpacing(design.SP_SM)
        title = QLabel(i18n.tr("🎧 听音统计"))
        title.setProperty("role", "title")
        header.addWidget(title)
        header.addStretch(1)
        close_btn = QPushButton("×")
        close_btn.setFixedSize(28, 28)
        close_btn.setStyleSheet(
            "QPushButton { background: %s; color: %s; border-radius: 14px;"
            " font-size: 16px; font-weight: 600; padding: 0; }"
            "QPushButton:hover { background: %s; }"
            % (design.CONTROL_BG.name(), design.SECONDARY_TEXT.name(),
               design.SEPARATOR.name()))
        close_btn.clicked.connect(self.close)
        header.addWidget(close_btn)
        outer.addLayout(header)

        # 可滚动主体
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        bg = design.BACKGROUND.name()
        scroll.setObjectName("Scroll")
        scroll.setStyleSheet(
            "QScrollArea#Scroll { background: %s; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }"
            "QScrollBar::handle:vertical { background: %s; border-radius: 5px; min-height: 32px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            % (bg, design.SCROLL_HANDLE.name()))
        scroll.viewport().setObjectName("VP")
        scroll.viewport().setStyleSheet("QWidget#VP { background: %s; }" % bg)
        body = QWidget()
        body.setObjectName("Body")
        body.setStyleSheet("QWidget#Body { background: %s; }" % bg)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(design.SP_LG)

        # 指标卡
        metrics = QHBoxLayout()
        metrics.setSpacing(design.SP_MD)
        self.metric_hours = self._metric_card(metrics)
        self.metric_vol = self._metric_card(metrics)
        self.metric_spl = self._metric_card(metrics)
        lay.addLayout(metrics)

        # 柱状图卡片
        lay.addWidget(self._section_label(i18n.tr("每日听音时长 · 近 {} 天").format(DAYS)))
        chart_card, cc = self._card()
        self.chart = BarChart()
        cc.addWidget(self.chart)
        # 图例
        legend = QHBoxLayout()
        legend.setSpacing(design.SP_LG)
        legend.addLayout(self._legend_item(C_SAFE, i18n.tr("安全 ≤60%")))
        legend.addLayout(self._legend_item(C_WARN, i18n.tr("偏高 60~80%")))
        legend.addLayout(self._legend_item(C_HIGH, i18n.tr("过高 >80%")))
        legend.addLayout(self._legend_item(C_NONE, i18n.tr("无音量数据")))
        legend.addStretch(1)
        cc.addLayout(legend)
        lay.addWidget(chart_card)

        # 专业分析卡片
        lay.addWidget(self._section_label(i18n.tr("专业分析")))
        ana_card, ac = self._card()
        self.risk_label = QLabel("")
        self.risk_label.setProperty("role", "body")
        self.risk_label.setWordWrap(True)
        ac.addWidget(self.risk_label)
        self.summary_label = QLabel("")
        self.summary_label.setProperty("role", "body")
        self.summary_label.setWordWrap(True)
        ac.addWidget(self.summary_label)
        self.advice_label = QLabel("")
        self.advice_label.setProperty("role", "body")
        self.advice_label.setWordWrap(True)
        self.advice_label.setTextFormat(Qt.RichText)
        ac.addWidget(self.advice_label)
        self._separator(ac)
        self.source_label = QLabel("")
        self.source_label.setProperty("role", "caption")
        self.source_label.setWordWrap(True)
        ac.addWidget(self.source_label)
        lay.addWidget(ana_card)

        # 免责说明
        note = QLabel(i18n.tr("注：分贝值由「系统音量 × 音频峰值」按常见耳机敏感度（满幅≈100 dB SPL）"
                      "粗略估算，真实声压级取决于耳机自身硬件，仅供健康参考、不作医疗依据。"))
        note.setProperty("role", "caption")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch(1)

        scroll.setWidget(body)
        outer.addWidget(scroll)

    def _metric_card(self, parent_layout):
        card = QFrame()
        card.setObjectName("Card")
        card.setStyleSheet(design.card_qss())
        v = QVBoxLayout(card)
        v.setContentsMargins(design.SP_MD, design.SP_MD, design.SP_MD, design.SP_MD)
        v.setSpacing(2)
        val = QLabel("—")
        val.setProperty("role", "headline")
        cap = QLabel("")
        cap.setProperty("role", "caption")
        v.addWidget(val)
        v.addWidget(cap)
        parent_layout.addWidget(card)
        return val, cap

    def _legend_item(self, color, text):
        row = QHBoxLayout()
        row.setSpacing(4)
        dot = QFrame()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(
            "background: %s; border-radius: 5px;" % color.name())
        lab = QLabel(text)
        lab.setProperty("role", "caption")
        row.addWidget(dot)
        row.addWidget(lab)
        return row

    def _section_label(self, text):
        lab = QLabel(text)
        lab.setProperty("role", "section")
        return lab

    def _card(self):
        card = QFrame()
        card.setObjectName("Card")
        card.setStyleSheet(design.card_qss())
        lay = QVBoxLayout(card)
        lay.setContentsMargins(design.SP_LG, design.SP_MD, design.SP_LG, design.SP_MD)
        lay.setSpacing(design.SP_MD)
        return card, lay

    def _separator(self, lay):
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: %s; border: none;" % design.SEPARATOR.name())
        lay.addWidget(line)

    # ---- 数据刷新 ----
    def _refresh(self):
        history = self.store.listening_history(DAYS)
        info = analyze(history)
        summary, advice, sources = build_advice(info)

        # 指标
        hours_val, hours_cap = self.metric_hours
        vol_val, vol_cap = self.metric_vol
        spl_val, spl_cap = self.metric_spl
        if info["active_days"] > 0:
            hours_val.setText("{:0.1f}h".format(info["avg_hours_per_day"]))
        else:
            hours_val.setText("—")
        hours_cap.setText(i18n.tr("日均听音"))
        if info["avg_volume"] is not None:
            vol_val.setText("{:.0f}%".format(info["avg_volume"]))
        else:
            vol_val.setText("—")
        vol_cap.setText(i18n.tr("平均音量"))
        if info["est_spl"] is not None:
            spl_val.setText("{:.0f} dB".format(info["est_spl"]))
        else:
            spl_val.setText("—")
        spl_cap.setText(i18n.tr("估算声压级"))

        # 柱状图
        bars = []
        for h in history:
            d = datetime.datetime.strptime(h["date"], "%Y-%m-%d")
            label = i18n.tr("今天") if h["date"] == datetime.date.today().strftime("%Y-%m-%d") \
                else d.strftime("%m-%d")
            bars.append((label, h["seconds"] / 3600.0, h["volume_percent"]))
        self.chart.set_data(bars)

        # 风险评级
        lvl = risk_level(info["avg_hours_per_day"], info["avg_volume"])
        self.risk_label.setText(i18n.tr("风险评级：{}").format(lvl))

        # 建议列表
        self.summary_label.setText(summary)
        items = "".join("<li>{}</li>".format(a) for a in advice)
        self.advice_label.setText("<ol>{}</ol>".format(items))

        self.source_label.setText(i18n.tr("权威来源：") + "\n" + "\n".join("· " + s for s in sources))

    def reload(self):
        """重新读取数据并刷新（供设置界面复用时调用）。"""
        self._refresh()

    # ---- 拖动 ----
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)