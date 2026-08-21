# -*- coding: utf-8 -*-
"""开机提醒弹窗 + 全屏强制提醒弹窗（Apple 卡片风，token 来自 design.py）。"""

from PySide6.QtCore import Qt, QTimer, QRectF, Signal, QPoint
from PySide6.QtGui import (QPainter, QPainterPath, QColor, QPen, QFont,
                           QFontMetrics)
from PySide6.QtWidgets import QWidget, QApplication

import design
import i18n
from popups import rounded_path


class StartupPopup(QWidget):
    """开机后右下角小弹窗：白色卡片 + 图标 + '已启动'，点击或 10 秒后消失。"""

    closed = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(220, 44)
        self._done = False

    def show_at_bottom_right(self):
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry()
        self.move(avail.right() - self.width() - 16,
                  avail.bottom() - self.height() - 40)
        self.show()
        self.raise_()
        QTimer.singleShot(10000, self.close_popup)

    def close_popup(self):
        if self._done:
            return
        self._done = True
        self.hide()
        self.closed.emit()
        self.deleteLater()

    def mousePressEvent(self, e):
        self.close_popup()
        super().mousePressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        path = rounded_path(rect, design.RADIUS_CARD)
        # 白色卡片 + 细描边
        p.setPen(QPen(design.CARD_BORDER, 1))
        p.setBrush(design.CARD)
        p.drawPath(path)

        # 图标（绿色圆角方块 + 白十字）
        cy = rect.center().y()
        ic = QRectF(rect.left() + 12, cy - 11, 22, 22)
        p.setPen(Qt.NoPen)
        p.setBrush(design.SUCCESS)
        p.drawRoundedRect(ic, 7, 7)
        p.setPen(QPen(design.WHITE, 2.4, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        cx = ic.center().x()
        p.drawLine(QPoint(int(cx), int(ic.top() + 6)), QPoint(int(cx), int(ic.bottom() - 6)))
        p.drawLine(QPoint(int(ic.left() + 6), int(ic.center().y())),
                   QPoint(int(ic.right() - 6), int(ic.center().y())))

        # 文字
        p.setFont(design.font_headline())
        p.setPen(design.FOREGROUND)
        p.drawText(QRectF(ic.right() + 10, 0, rect.width() - ic.right() - 20, rect.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, i18n.tr("海怪 · 已启动"))
        p.end()


class FullscreenPopup(QWidget):
    """全屏强制提醒（放弃次数超过 3 次触发）。点击即表示已完成休息。"""

    agreed = Signal()

    def __init__(self, activity_min, water_ml):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        # 不用透明窗口：背景用桌面截图模拟毛玻璃，避免首帧白闪
        self.setCursor(Qt.PointingHandCursor)
        self.activity_min = activity_min
        self.water_ml = water_ml
        self._done = False
        self._btn_rect = QRectF()

    def show_fullscreen(self):
        screen = QApplication.primaryScreen()
        # 显示前抓取桌面，自制毛玻璃背景（DWM 亚克力在重定向位图下不生效）
        grab = screen.grabWindow(0)
        w = screen.geometry().width()
        small = grab.scaledToWidth(max(1, w // 28), Qt.SmoothTransformation)
        self._bg_blur = small.scaled(grab.size(), Qt.IgnoreAspectRatio,
                                     Qt.SmoothTransformation)
        self.setGeometry(screen.geometry())
        self.showFullScreen()
        self.repaint()   # 同步绘制首帧，避免白色闪烁
        self.raise_()
        self.activateWindow()

    def mousePressEvent(self, e):
        if not self._done:
            self._done = True
            self.hide()
            self.agreed.emit()
            self.deleteLater()
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if not self._done:
            self._done = True
            self.hide()
            self.agreed.emit()
            self.deleteLater()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        # 毛玻璃背景：模糊桌面截图 + 半透明白纱
        if getattr(self, "_bg_blur", None) is not None:
            p.drawPixmap(self.rect(), self._bg_blur)
        p.fillRect(self.rect(), design.VEIL)

        # ---- 居中卡片 ----
        card_w = min(460, int(W * 0.8))
        card_h = min(360, int(H * 0.55))
        card = QRectF((W - card_w) / 2, (H - card_h) / 2, card_w, card_h)
        p.setPen(QPen(design.CARD_BORDER, 1))
        card_bg = QColor(design.CARD)
        card_bg.setAlpha(245)
        p.setBrush(card_bg)
        p.drawRoundedRect(card, design.RADIUS_CARD, design.RADIUS_CARD)

        pad = card_w * 0.09
        inner = QRectF(card.left() + pad, card.top(), card_w - 2 * pad, card_h)

        # 顶部绿色圆点图标
        dot_r = 22
        dot_cy = card.top() + card_h * 0.16
        p.setPen(Qt.NoPen)
        p.setBrush(design.SUCCESS_SURFACE)
        p.drawEllipse(QRectF(W / 2 - dot_r, dot_cy - dot_r, dot_r * 2, dot_r * 2))
        # 勾
        pen = QPen(design.SUCCESS, 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(W / 2 - 8, dot_cy)
        path.lineTo(W / 2 - 2, dot_cy + 6)
        path.lineTo(W / 2 + 9, dot_cy - 6)
        p.drawPath(path)

        # 主标题
        title_y = dot_cy + dot_r + card_h * 0.06
        f_title = design.font(26, 700)
        p.setFont(f_title)
        p.setPen(design.FOREGROUND)
        fm = QFontMetrics(f_title)
        p.drawText(QRectF(inner.left(), title_y, inner.width(), fm.height() + 8),
                   Qt.AlignHCenter | Qt.AlignTop, i18n.tr("该休息一下了"))

        # 建议内容
        f_body = design.font(14, 400)
        p.setFont(f_body)
        p.setPen(design.SECONDARY_TEXT)
        lines = [
            i18n.tr("请起身活动约 {} 分钟，拉伸肩颈、走动几步").format(self.activity_min),
            i18n.tr("并喝一杯水（约 {} ml），帮助身体恢复状态").format(self.water_ml),
        ]
        y = title_y + fm.height() + card_h * 0.07
        lh = int(card_h * 0.085)
        for ln in lines:
            p.drawText(QRectF(inner.left(), y, inner.width(), lh),
                       Qt.AlignHCenter | Qt.AlignVCenter, ln)
            y += lh

        # 按钮（胶囊）
        btn_w, btn_h = int(card_w * 0.62), 44
        btn = QRectF((W - btn_w) / 2, card.bottom() - btn_h - card_h * 0.10,
                     btn_w, btn_h)
        p.setPen(Qt.NoPen)
        p.setBrush(design.PRIMARY)
        p.drawRoundedRect(btn, btn_h / 2, btn_h / 2)
        p.setFont(design.font(15, 600))
        p.setPen(design.WHITE)
        p.drawText(btn, Qt.AlignCenter, i18n.tr("好的，已完成"))
        self._btn_rect = btn

        # 底部提示
        p.setFont(design.font_caption())
        p.setPen(design.TERTIARY_TEXT)
        p.drawText(QRectF(0, card.bottom() + 14, W, 24),
                   Qt.AlignHCenter | Qt.AlignVCenter,
                   i18n.tr("点击屏幕任意位置即可继续"))
        p.end()
