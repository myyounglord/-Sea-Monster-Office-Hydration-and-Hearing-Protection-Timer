# -*- coding: utf-8 -*-
"""临时测试窗：实时显示「耳机连接 / 是否在出声 / 峰值音量」，用于本机验证。"""

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout)

import sysinfo


def _read_peak():
    """返回当前"耳机渲染端点"的峰值音量（0.0~1.0）。读不到返回 None。"""
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities, IAudioMeterInformation, EDataFlow
    except Exception:
        return None
    try:
        devices = AudioUtilities.GetAllDevices(EDataFlow.eRender.value)
    except Exception:
        return None
    peak = None
    for dev in devices:
        try:
            state = getattr(dev.state, "value", dev.state)
            if state != 1:  # ACTIVE
                continue
            name = (dev.FriendlyName or "").lower()
            if not any(k in name for k in sysinfo._HEADPHONE_KEYWORDS):
                continue
            iface = dev._dev.Activate(
                IAudioMeterInformation._iid_, comtypes.CLSCTX_ALL, None)
            meter = iface.QueryInterface(IAudioMeterInformation)
            peak = float(meter.GetPeakValue())
        except Exception:
            continue
    return peak


class Win(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("耳机检测测试")
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setFixedSize(400, 230)

        lay = QVBoxLayout(self)
        self.lb_conn = QLabel()
        self.lb_play = QLabel()
        self.lb_peak = QLabel()
        self.lb_raw = QLabel()
        for lb in (self.lb_conn, self.lb_play, self.lb_peak, self.lb_raw):
            lb.setStyleSheet("font-size:16px;")
            lay.addWidget(lb)

        self._refresh()
        self.timer = QTimer(self)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self._refresh)
        self.timer.start()

    def _refresh(self):
        conn = sysinfo.is_headphone_connected()
        state = sysinfo.headphone_playing_state()
        peak = _read_peak()

        if state is None:
            play_txt = "未知(pycaw不可用)"
        elif state:
            play_txt = "是(正在放声)"
        else:
            play_txt = "否(静音/挂脖子)"
        peak_txt = "n/a" if peak is None else "%.5f" % peak

        self.lb_conn.setText("耳机连接: " + ("是" if conn else "否"))
        self.lb_play.setText("实际出声: " + play_txt)
        self.lb_peak.setText("耳机端点峰值: " + peak_txt)
        self.lb_raw.setText("headphone_playing_state(): " + repr(state))

        print("[测试] 连接=%s | 出声=%s | 峰值=%s | 状态=%r"
              % (conn, play_txt, peak_txt, state))


app = QApplication(sys.argv)
w = Win()
w.show()
sys.exit(app.exec())