# -*- coding: utf-8 -*-
"""设置界面：Apple 风格卡片式布局（design.py 统一 token）。"""

from PySide6.QtCore import Qt, QTimer, QTime, QEvent, Signal
from PySide6.QtGui import QPainter, QBitmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox,
                               QTimeEdit, QRadioButton, QPushButton, QCheckBox,
                               QComboBox, QButtonGroup, QScrollArea, QFrame,
                               QAbstractSpinBox)

import datetime
import recommendations
import config as configmod
import autostart
import design
import i18n


class SettingsWindow(QWidget):
    # 语言切换后通知主程序重建托盘与设置窗口，实现即时生效
    language_changed = Signal()

    def __init__(self, store, engine):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.store = store
        self.engine = engine
        self.setWindowTitle(i18n.tr("海怪 · 设置"))
        self.setObjectName("RootPane")
        self.setFixedSize(400, 640)

        self._drag = None
        # 打开设置时按系统深浅色刷新 token
        design.refresh()
        self._build_ui()
        self._load_from_store()
        self._refresh_engine_status()

        # 底部时间刷新
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._refresh_clock)
        self._clock.start()
        self._refresh_clock()

    # ---- 圆角遮罩 ----
    def _apply_mask(self):
        bmp = QBitmap(self.size())
        bmp.fill(Qt.color0)
        p = QPainter(bmp)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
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

        outer = self.layout()
        if outer is None:
            outer = QVBoxLayout(self)
        else:
            self._clear_layout(outer)
        outer.setContentsMargins(design.SP_XL, design.SP_XL, design.SP_XL, design.SP_LG)
        outer.setSpacing(design.SP_LG)

        # 标题栏
        header = QHBoxLayout()
        header.setSpacing(design.SP_SM)
        title = QLabel(i18n.tr("设置"))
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

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        bg = design.BACKGROUND.name()
        scroll.setObjectName("Scroll")
        scroll.setStyleSheet(
            "QScrollArea#Scroll { background: %s; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }"
            "QScrollBar::handle:vertical { background: %s; border-radius: 5px; min-height: 32px; }"
            "QScrollBar::handle:vertical:hover { background: %s; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            % (bg, design.SCROLL_HANDLE.name(), design.SCROLL_HANDLE.name())
        )
        scroll.viewport().setObjectName("VP")
        scroll.viewport().setStyleSheet("QWidget#VP { background: %s; }" % bg)
        body = QWidget()
        body.setObjectName("Body")
        body.setStyleSheet("QWidget#Body { background: %s; }" % bg)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(design.SP_LG)

        # ---- 卡片 1：提醒间隔 ----
        lay.addWidget(self._section_label(i18n.tr("提醒间隔")))
        card1, c1 = self._card()
        self.water_spin = self._spin_row(c1, i18n.tr("喝水提醒"), 15, 240)
        self._separator(c1)
        self.activity_spin = self._spin_row(c1, i18n.tr("活动提醒"), 15, 240)
        self._separator(c1)
        self.audio_spin = self._spin_row(c1, i18n.tr("听音健康值"), 15, 240)
        lay.addWidget(card1)

        # ---- 卡片 2：作息时间 ----
        lay.addWidget(self._section_label(i18n.tr("作息时间")))
        card2, c2 = self._card()
        self.dnd_cb = QCheckBox(i18n.tr("休息期间免打扰"))
        self.dnd_cb.toggled.connect(self._toggle_dnd)
        c2.addWidget(self.dnd_cb)
        # 时间调整菜单（免打扰开启时展开）
        self.dnd_box = QWidget()
        dnd_lay = QVBoxLayout(self.dnd_box)
        dnd_lay.setContentsMargins(0, design.SP_SM, 0, 0)
        dnd_lay.setSpacing(design.SP_MD)
        self.work_start = self._time_row(dnd_lay, i18n.tr("上班时间"))
        self._separator(dnd_lay)
        self.work_end = self._time_row(dnd_lay, i18n.tr("下班时间"))
        self._separator(dnd_lay)
        self.nap_start = self._time_row(dnd_lay, i18n.tr("午睡开始"))
        self._separator(dnd_lay)
        self.nap_end = self._time_row(dnd_lay, i18n.tr("午睡结束"))
        c2.addWidget(self.dnd_box)
        lay.addWidget(card2)

        # ---- 卡片 3：推荐数据 ----
        lay.addWidget(self._section_label(i18n.tr("推荐数据")))
        card3, c3 = self._card()
        row = QHBoxLayout()
        row.setSpacing(design.SP_LG)
        self.male_radio = QRadioButton(i18n.tr("男性"))
        self.female_radio = QRadioButton(i18n.tr("女性"))
        self._gender_group = QButtonGroup(self)
        self._gender_group.addButton(self.male_radio)
        self._gender_group.addButton(self.female_radio)
        lab = QLabel(i18n.tr("性别"))
        lab.setFont(design.font_body())
        row.addWidget(lab)
        row.addStretch(1)
        row.addWidget(self.male_radio)
        row.addWidget(self.female_radio)
        c3.addLayout(row)
        self.gender_hint = QLabel("")
        self.gender_hint.setProperty("role", "caption")
        self.gender_hint.setWordWrap(True)
        c3.addWidget(self.gender_hint)
        apply_btn = QPushButton(i18n.tr("应用推荐数据"))
        apply_btn.clicked.connect(self._apply_recommendation)
        c3.addWidget(apply_btn)
        c3.addSpacing(design.SP_SM)
        self.src_label = QLabel("")
        self.src_label.setProperty("role", "caption")
        self.src_label.setWordWrap(True)
        c3.addWidget(self.src_label)
        lay.addWidget(card3)

        # ---- 卡片 4：系统 ----
        lay.addWidget(self._section_label(i18n.tr("系统")))
        card4, c4 = self._card()
        self.autostart_cb = QCheckBox(i18n.tr("开机自启动"))
        self.autostart_cb.toggled.connect(self._toggle_autostart)
        c4.addWidget(self.autostart_cb)
        self.hearing_cb = QCheckBox(i18n.tr("听力保护"))
        self.hearing_cb.toggled.connect(self._toggle_hearing)
        c4.addWidget(self.hearing_cb)
        # ---- 语言切换 ----
        self.lang_combo = QComboBox()
        self.lang_combo.addItem(i18n.tr("跟随系统"), "system")
        self.lang_combo.addItem("简体中文", "zh")
        self.lang_combo.addItem("English", "en")
        lang_row = QHBoxLayout()
        lang_row.setSpacing(design.SP_SM)
        lang_lab = QLabel(i18n.tr("语言"))
        lang_lab.setFont(design.font_body())
        lang_row.addWidget(lang_lab)
        lang_row.addStretch(1)
        lang_row.addWidget(self.lang_combo)
        self.lang_combo.setFixedWidth(180)
        c4.addLayout(lang_row)
        c4.addSpacing(design.SP_MD)
        shortcut_btn = QPushButton(i18n.tr("创建桌面快捷方式"))
        shortcut_btn.setProperty("variant", "secondary")
        shortcut_btn.clicked.connect(self._create_shortcut)
        c4.addWidget(shortcut_btn)
        c4.addSpacing(design.SP_MD)
        self.status_label = QLabel("")
        self.status_label.setProperty("role", "caption")
        self.status_label.setWordWrap(True)
        c4.addWidget(self.status_label)
        lay.addWidget(card4)

        # ---- 卡片 5：听音数据 ----
        lay.addWidget(self._section_label(i18n.tr("听音数据")))
        card5, c5 = self._card()
        listen_btn = QPushButton(i18n.tr("🎧 查看听音统计柱状图"))
        listen_btn.setProperty("variant", "secondary")
        listen_btn.clicked.connect(self._open_listening_stats)
        c5.addWidget(listen_btn)
        listen_hint = QLabel(i18n.tr("记录每日戴耳机时长与音量，生成柱状图与专业听力保护分析。"))
        listen_hint.setProperty("role", "caption")
        listen_hint.setWordWrap(True)
        c5.addWidget(listen_hint)
        lay.addWidget(card5)

        # 日期时间
        self.clock_label = QLabel()
        self.clock_label.setProperty("role", "caption")
        self.clock_label.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.clock_label)
        lay.addSpacing(design.SP_XS)

        scroll.setWidget(body)
        outer.addWidget(scroll)

    def _clear_layout(self, layout):
        """递归清空 layout 的子控件与子布局（不删除 layout 本身）。"""
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())
                item.layout().deleteLater()

    def _rebuild(self):
        """语言切换后重建界面，刷新全部静态文案。"""
        self._build_ui()
        self._load_from_store()
        self._refresh_engine_status()

    # ---- 卡片构件 ----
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

    def _spin_row(self, lay, text, lo, hi):
        row = QHBoxLayout()
        row.setSpacing(design.SP_SM)
        lab = QLabel(text)
        lab.setFont(design.font_body())
        spin = QSpinBox()
        spin.setRange(lo, hi)
        spin.setSuffix(i18n.tr(" 分钟"))
        spin.setButtonSymbols(QAbstractSpinBox.NoButtons)   # 去掉上下箭头，纯输入框
        spin.setFixedWidth(130)
        spin.installEventFilter(self)   # 禁用滚轮改值，避免误触
        row.addWidget(lab)
        row.addStretch(1)
        row.addWidget(spin)
        lay.addLayout(row)
        return spin

    def _time_row(self, lay, text):
        row = QHBoxLayout()
        row.setSpacing(design.SP_SM)
        lab = QLabel(text)
        lab.setFont(design.font_body())
        te = QTimeEdit()
        te.setDisplayFormat("HH:mm")
        te.setButtonSymbols(QAbstractSpinBox.NoButtons)     # 去掉上下箭头，纯输入框
        te.setFixedWidth(130)
        te.installEventFilter(self)     # 禁用滚轮改值，避免误触
        row.addWidget(lab)
        row.addStretch(1)
        row.addWidget(te)
        lay.addLayout(row)
        return te

    def eventFilter(self, obj, event):
        """拦截数字框/时间框上的滚轮事件，防止悬停滚轮误改数据。"""
        if event.type() == QEvent.Wheel and isinstance(obj, (QSpinBox, QTimeEdit)):
            return True   # 吞掉滚轮事件
        return super().eventFilter(obj, event)

    # ---- 读写 ----
    def _load_from_store(self):
        self.water_spin.setValue(int(self.store.get("water_interval_min", 60)))
        self.activity_spin.setValue(int(self.store.get("activity_interval_min", 50)))
        self.audio_spin.setValue(int(self.store.get("audio_safe_min", 60)))
        self._set_time(self.work_start, self.store.get("work_start", "08:30"))
        self._set_time(self.work_end, self.store.get("work_end", "18:00"))
        self._set_time(self.nap_start, self.store.get("nap_start", "12:00"))
        self._set_time(self.nap_end, self.store.get("nap_end", "13:30"))
        # 免打扰默认开启
        self.dnd_cb.setChecked(bool(self.store.get("dnd_enabled", True)))
        if self.store.get("gender", "male") == "female":
            self.female_radio.setChecked(True)
        else:
            self.male_radio.setChecked(True)
        self.autostart_cb.setChecked(autostart.is_autostart_enabled())
        self.hearing_cb.setChecked(bool(self.store.get("hearing_protection_enabled", True)))
        # 语言偏好
        lang = self.store.get("language", "system")
        idx = self.lang_combo.findData(lang)
        self.lang_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.lang_combo.currentIndexChanged.connect(self._toggle_language)
        self._update_source()
        # 连接变更信号
        self.water_spin.valueChanged.connect(self._commit)
        self.activity_spin.valueChanged.connect(self._commit)
        self.audio_spin.valueChanged.connect(self._commit)
        self.work_start.timeChanged.connect(self._commit)
        self.work_end.timeChanged.connect(self._commit)
        self.nap_start.timeChanged.connect(self._commit)
        self.nap_end.timeChanged.connect(self._commit)

    def _set_time(self, te, value):
        h, m = configmod.parse_hhmm(value, (0, 0))
        te.setTime(QTime(h, m))

    def _time_str(self, te):
        t = te.time()
        return "{:02d}:{:02d}".format(t.hour(), t.minute())

    def _commit(self, *args):
        self.store.set("water_interval_min", self.water_spin.value())
        self.store.set("activity_interval_min", self.activity_spin.value())
        self.store.set("audio_safe_min", self.audio_spin.value())
        self.store.set("work_start", self._time_str(self.work_start))
        self.store.set("work_end", self._time_str(self.work_end))
        self.store.set("nap_start", self._time_str(self.nap_start))
        self.store.set("nap_end", self._time_str(self.nap_end))
        self.store.save()
        if self.engine:
            self.engine.reset_timers()

    def _toggle_dnd(self, checked):
        self.dnd_box.setVisible(bool(checked))
        self.store.set("dnd_enabled", bool(checked))
        self.store.save()
        if self.engine:
            self.engine.reset_timers()

    def _apply_recommendation(self):
        gender = "female" if self.female_radio.isChecked() else "male"
        rec = recommendations.get_recommendation(gender)
        self.store.set("gender", gender)
        self.store.set("activity_interval_min", rec["activity_interval_min"])
        self.store.set("water_interval_min", rec["water_interval_min"])
        self.store.set("audio_safe_min", rec["audio_safe_min"])
        self.store.set("water_amount_ml", -1)
        # 同步 UI
        self.activity_spin.blockSignals(True)
        self.water_spin.blockSignals(True)
        self.audio_spin.blockSignals(True)
        self.water_spin.setValue(rec["water_interval_min"])
        self.activity_spin.setValue(rec["activity_interval_min"])
        self.audio_spin.setValue(rec["audio_safe_min"])
        self.activity_spin.blockSignals(False)
        self.water_spin.blockSignals(False)
        self.audio_spin.blockSignals(False)
        self._update_source()
        self.store.save()
        if self.engine:
            self.engine.reset_timers()
        # 按钮即时反馈
        self.src_label.setText(i18n.tr("已应用{}推荐数据：单次饮水 {} ml，日饮水目标 {} L。").format(
            rec["label"], rec["water_amount_ml"], rec["daily_water_l"]))

    def _update_source(self):
        gender = "female" if self.female_radio.isChecked() else "male"
        rec = recommendations.get_recommendation(gender)
        self.gender_hint.setText(
            i18n.tr("按 IOM 建议，{}单次饮水约 {} ml、日总水量 {} L。").format(
                rec["label"], rec["water_amount_ml"], rec["daily_water_l"]))
        self.src_label.setText(i18n.tr("权威来源：") + recommendations.source_text(gender))

    def _toggle_autostart(self, checked):
        autostart.set_autostart(bool(checked))
        self.store.set("autostart", bool(checked))
        self.store.save()

    def _toggle_hearing(self, checked):
        self.store.set("hearing_protection_enabled", bool(checked))
        self.store.save()

    def _toggle_language(self, index):
        lang = self.lang_combo.currentData()
        self.store.set("language", lang)
        self.store.save()
        i18n.apply(lang)
        self._rebuild()
        self.language_changed.emit()

    def _create_shortcut(self):
        ok, msg = autostart.create_desktop_shortcut()
        if ok:
            self.status_label.setText(i18n.tr("已创建桌面快捷方式：海怪.lnk"))
        else:
            self.status_label.setText(i18n.tr("快捷方式创建失败：") + str(msg))

    def _open_listening_stats(self):
        from listening_stats_window import ListeningStatsWindow
        w = getattr(self, "_listen_stats", None)
        if w is None:
            w = ListeningStatsWindow(self.store)
            self._listen_stats = w
        else:
            w.reload()
        w.show()
        w.raise_()
        w.activateWindow()

    def _refresh_engine_status(self):
        """打开设置时检查 timer 内核是否正常运行。"""
        if self.engine is None:
            self.status_label.setText(i18n.tr("提醒内核未运行，请重启程序。"))
            return
        ok = self.engine.timer is not None and self.engine.timer.isActive()
        if ok:
            self.status_label.setText(i18n.tr("提醒内核运行正常。"))
        else:
            try:
                self.engine.timer.start()
                self.status_label.setText(i18n.tr("提醒内核已恢复运行。"))
            except Exception:
                self.status_label.setText(i18n.tr("提醒内核异常，请重启程序。"))

    def _refresh_clock(self):
        now = datetime.datetime.now()
        self.clock_label.setText(i18n.tr("系统时间：{}").format(now.strftime("%Y-%m-%d %H:%M:%S")))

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
