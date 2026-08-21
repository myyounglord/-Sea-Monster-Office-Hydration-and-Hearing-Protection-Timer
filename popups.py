# -*- coding: utf-8 -*-
"""弹窗：活动 / 喝水（含水体满格与粒子动画）+ 听音横幅。"""

import math
import random
import time

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, Signal, QPoint
from PySide6.QtGui import (QPainter, QPainterPath, QColor, QPen, QBrush, QFont,
                           QFontMetrics, QRadialGradient, QLinearGradient, QCursor, QPolygonF)
from PySide6.QtWidgets import QWidget, QApplication

import sysinfo
import design
import i18n

# ---- 颜色（运行时取 design token，跟随深色模式）----
WHITE = QColor("#FFFFFF")

FILL_SEC = 7.0
LAUNCH_DELAY = 1.0   # 进度条走完后等 1 秒发射
TOTAL_SEC = FILL_SEC + LAUNCH_DELAY
ROCKET_SEC = 0.8     # 火箭飞出时长
ROCKET_TRAIL = 260   # 尾部喷烟区高度
RIPPLE_SEC = 0.5
SHATTER_SEC = 0.6
SLIDE_SEC = 0.3
MAGNET = 34
FRAME_MS = 16        # 60fps，动画更丝滑


def rounded_path(rect, radius):
    p = QPainterPath()
    p.addRoundedRect(rect, radius, radius)
    return p


class ReminderPopup(QWidget):
    """活动/喝水共用：蓝色圆角 → 绿色水滴满格 + 勾 + 悬浮红波/跳过 + 碎裂。"""

    resolved = Signal(str)   # 'agree' / 'skip'

    def __init__(self, title, subtitle, ml_hint=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        self.title = title
        self.subtitle = subtitle
        self.ml_hint = ml_hint   # 额外一行建议（如 建议饮用 300ml）

        # 卡片主色 / 图标底色（子类可覆盖）
        self.tint = QColor(design.PRIMARY)
        self.surface = QColor(design.PRIMARY_SURFACE)

        w, h = sysinfo.two_coins_size()
        self.resize(max(320, w), max(150, int(h * 0.75)))

        self._t = 0.0
        self._hover = False
        self._ripple_start = None
        self._skip_clicked = False
        self._shatter_start = None
        self._snapped = False
        self._done = False
        self._final_pos = None
        self._rocket_start = None
        self._rocket_base = None
        self._card_h = None

        # 粒子（装饰用，固定种子保持稳定）
        rnd = random.Random(7)
        self._particles = [(rnd.random(), rnd.random(), rnd.uniform(2, 5),
                            rnd.uniform(0.8, 1.6)) for _ in range(14)]

        self._anim = QTimer(self)
        self._anim.setInterval(FRAME_MS)
        self._anim.timeout.connect(self._frame)

    # ---- 启动与定位 ----
    def popup_at_bottom_right(self):
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry()
        x = avail.right() - self.width() - 16
        y = avail.bottom() - self.height() - 16
        self._final_pos = QPoint(x, y)
        self.move(x, y)

    def start(self, pos=None):
        if pos is None:
            self.popup_at_bottom_right()
        else:
            self._final_pos = QPoint(pos[0], pos[1])
            self.move(pos[0], pos[1])
        self.show()
        self.raise_()
        self._anim.start()

    def _on_top(self):
        self.raise_()

    # ---- 动画帧 ----
    def _frame(self):
        if self._done:
            return
        dt = FRAME_MS / 1000.0
        if not self._hover and not self._skip_clicked:
            self._t += dt

        # 滑入动画（火箭阶段不再回写位置）
        if self._rocket_start is None:
            self._apply_slide()

        # 火箭飞出：加速曲线 + 抖动
        if self._rocket_start is not None and self._rocket_base is not None:
            prog = self._rocket_progress()
            ease = prog * prog * (3 - 2 * prog)   # smoothstep，起步收尾更顺
            target_top = -self.height() - ROCKET_TRAIL
            y = int(self._rocket_base.y() +
                    (target_top - self._rocket_base.y()) * ease)
            x = self._rocket_base.x() + int(math.sin(prog * 24) * 2.5 * (1 - prog))
            self.move(x, y)

        # 磁吸
        self._magnet()

        if self._skip_clicked:
            if self._shatter_progress() >= 1.0:
                self._finish("skip")
        elif self._rocket_start is not None:
            if self._rocket_progress() >= 1.0:
                self._finish("agree")
        elif self._t >= TOTAL_SEC and not self._hover:
            self._rocket_start = time.monotonic()
            self._rocket_base = self.geometry()
            self._card_h = self.height()
            # 窗口向下扩展出尾焰绘制区
            self.resize(self.width(), self.height() + ROCKET_TRAIL)
            self._snapped = False
        self.update()

    def _rocket_progress(self):
        if self._rocket_start is None:
            return 0.0
        return min(1.0, (time.monotonic() - self._rocket_start) / ROCKET_SEC)

    def _apply_slide(self):
        if self._final_pos is None:
            return
        x = self._final_pos.x()
        y = self._final_pos.y()
        if self._t < SLIDE_SEC:
            frac = self._t / SLIDE_SEC
            ease = 1 - (1 - frac) * (1 - frac)
            y = int(self._final_pos.y() + (1 - ease) * self.height())
        self.move(x, y)

    def _magnet(self):
        if self._hover or self._skip_clicked:
            return
        c = QCursor.pos()
        g = self.geometry()
        tight = g.adjusted(-MAGNET, -MAGNET, MAGNET, MAGNET)
        loose = g.adjusted(-MAGNET * 2, -MAGNET * 2, MAGNET * 2, MAGNET * 2)
        if not self._snapped and tight.contains(c):
            QCursor.setPos(g.center())
            self._snapped = True
        elif self._snapped and not loose.contains(c):
            self._snapped = False

    def _shatter_progress(self):
        if self._shatter_start is None:
            return 0.0
        return min(1.0, (time.monotonic() - self._shatter_start) / SHATTER_SEC)

    def _finish(self, action):
        self._done = True
        self._anim.stop()
        self.hide()
        self.resolved.emit(action)
        self.deleteLater()

    # ---- 鼠标事件 ----
    def enterEvent(self, e):
        self._hover = True
        if self._ripple_start is None:
            self._ripple_start = time.monotonic()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self._ripple_start = None
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if not self._skip_clicked:
            self._skip_clicked = True
            self._shatter_start = time.monotonic()
            self._snapped = False
        super().mousePressEvent(e)

    # ---- 绘制 ----
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._skip_clicked:
            self._paint_shatter(p)
            p.end()
            return

        # 火箭飞出阶段：卡片 + 向下喷射烟雾
        rocket = self._rocket_progress()

        card_h = self._card_h if (rocket > 0 and self._card_h) else self.height() - 2
        rect = QRectF(1, 1, self.width() - 2, card_h)
        path = rounded_path(rect, design.RADIUS_CARD)

        if rocket > 0:
            self._paint_card(p, rect, path)
            self._paint_exhaust(p, rect, rocket)
            p.end()
            return

        self._paint_card(p, rect, path)

        # 悬浮红波
        if self._hover:
            self._paint_hover(p, rect, path)

        p.end()

    def _paint_card(self, p, rect, path):
        # 白色卡片 + 细描边
        p.setPen(QPen(design.CARD_BORDER, 1))
        p.setBrush(design.CARD)
        p.drawPath(path)

        # 底部进度条（主色，随时间充满）
        self._paint_progress(p, path, rect)

        # 图标 + 文字
        self._paint_icon_and_text(p, rect)

    def _paint_exhaust(self, p, rect, rocket):
        """火箭尾焰：从卡片底部向下喷射的烟雾粒子。"""
        p.setPen(Qt.NoPen)
        for (px, py, r, spd) in self._particles:
            # 每个粒子循环喷射，越靠后越淡
            cyc = (rocket * spd * 2 + px) % 1.0
            x = rect.left() + px * rect.width() + math.sin(cyc * 12) * 4
            y = rect.bottom() + cyc * ROCKET_TRAIL
            alpha = int(150 * (1 - cyc) * (1 - rocket * 0.5))
            c = QColor(design.SMOKE)
            c.setAlpha(alpha)
            p.setBrush(c)
            size = r * (1 + cyc * 2.4)
            p.drawEllipse(QPointF(x, y), size, size)

    def _fill_frac(self):
        return min(1.0, self._t / FILL_SEC)

    def _paint_progress(self, p, clip_path, rect):
        frac = self._fill_frac()
        if frac <= 0:
            return
        p.save()
        p.setClipPath(clip_path)
        bar_h = 4.0
        bar_w = rect.width() * frac
        p.setPen(Qt.NoPen)
        p.setBrush(self.tint)
        p.drawRoundedRect(QRectF(rect.left(), rect.bottom() - bar_h,
                                  bar_w, bar_h), 2, 2)
        p.restore()

    def _paint_icon_and_text(self, p, rect):
        m = 18.0
        icon_s = rect.height() * 0.42
        icon_rect = QRectF(rect.left() + m,
                           rect.top() + (rect.height() - icon_s) / 2,
                           icon_s, icon_s)
        # 图标底色圆
        p.setPen(Qt.NoPen)
        p.setBrush(self.surface)
        p.drawEllipse(icon_rect)
        # 图标
        inner = icon_rect.adjusted(icon_s * 0.2, icon_s * 0.2,
                                    -icon_s * 0.2, -icon_s * 0.2)
        self._draw_icon(p, inner)

        tx = icon_rect.right() + 14
        ty = rect.top() + 14
        tw = rect.right() - tx - m

        # 主标题
        p.setFont(design.font_headline())
        p.setPen(design.FOREGROUND)
        p.drawText(QRectF(tx, ty, tw, 22),
                   Qt.AlignLeft | Qt.AlignVCenter, self.title)

        # 副标题（自动换行，避免截断）
        p.setFont(design.font_body())
        p.setPen(design.SECONDARY_TEXT)
        sub_rect = QRectF(tx, ty + 26, tw, rect.height() - 60)
        p.drawText(sub_rect, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
                   self.subtitle)

        # 建议行（主色加粗）
        if self.ml_hint:
            p.setFont(design.font_caption_semibold())
            p.setPen(self.tint)
            p.drawText(QRectF(tx, rect.bottom() - 30, tw, 18),
                       Qt.AlignLeft | Qt.AlignVCenter, self.ml_hint)

    def _paint_hover(self, p, rect, clip_path):
        if self._ripple_start is None:
            return
        prog = min(1.0, (time.monotonic() - self._ripple_start) / RIPPLE_SEC)
        center = self.mapFromGlobal(QCursor.pos())
        if not rect.contains(center):
            center = rect.center()
        p.save()
        p.setClipPath(clip_path)
        # 多层扩散红圈
        layers = 7
        for i in range(layers):
            k = max(0.0, prog * (layers - i) / layers) * 1.4
            r = rect.height() * 0.15 + k * rect.height() * 0.9
            c = QColor(design.DESTRUCTIVE)
            c.setAlpha(int(90 * max(0.0, 1.0 - k)))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(center, r, r)
        # 深红覆盖（快速不透明，盖住原文字）
        red = QColor(design.DESTRUCTIVE).darker(120)
        red.setAlpha(int(255 * min(1.0, prog * 1.6)))
        p.setBrush(red)
        p.setPen(Qt.NoPen)
        p.drawPath(clip_path)
        # 跳过休息文字（提前出现）
        if prog >= 0.45:
            f = design.font(int(rect.height() * 0.18), 700)
            p.setFont(f)
            p.setPen(WHITE)
            p.drawText(rect, Qt.AlignCenter, i18n.tr("跳过休息"))
        p.restore()

    def _paint_shatter(self, p):
        """点击后整窗从下往上碎裂消失。"""
        prog = self._shatter_progress()
        rect = QRectF(0, 0, self.width(), self.height())
        rnd = random.Random(3)
        cols = 10
        rows = 5
        cw = self.width() / cols
        ch = self.height() / rows
        for r in range(rows):
            for c in range(cols):
                seed = r * cols + c
                rnd.seed(seed)
                # 越靠下的行越早开始碎裂（从下往上）
                delay = (rows - 1 - r) * 0.10
                local = max(0.0, min(1.0, (prog - delay) / 0.5))
                if local <= 0:
                    # 未碎裂：画卡片底色
                    cell = QRectF(c * cw, r * ch, cw + 0.5, ch + 0.5)
                    p.setPen(Qt.NoPen)
                    p.setBrush(design.CARD)
                    p.drawRect(cell)
                    continue
                vx = rnd.uniform(-40, 40)
                vy = rnd.uniform(40, 140)   # 向上飞
                rot = rnd.uniform(-40, 40)
                x = c * cw + vx * local
                y = r * ch - vy * local
                alpha = int(255 * (1 - local))
                col = QColor(design.CARD)
                col.setAlpha(alpha)
                edge = QColor(design.CARD_BORDER)
                edge.setAlpha(alpha)
                p.save()
                p.translate(x + cw / 2, y + ch / 2)
                p.rotate(rot * local)
                p.setPen(QPen(edge, 1))
                p.setBrush(col)
                p.drawRoundedRect(QRectF(-cw / 2, -ch / 2, cw, ch), 3, 3)
                p.restore()

    # ---- 子类实现图标 ----
    def _draw_icon(self, p, rect):
        raise NotImplementedError


class WaterPopup(ReminderPopup):
    def __init__(self, benefit, ml):
        super().__init__(i18n.tr("该喝水了"), benefit,
                         i18n.tr("建议饮用约 {} ml").format(ml))
        self.tint = QColor(design.PRIMARY)
        self.surface = QColor(design.PRIMARY_SURFACE)

    def _draw_icon(self, p, rect):
        # 水杯（品牌蓝描边 + 蓝色水位）
        cx = rect.center().x()
        w = rect.width() * 0.62
        h = rect.height() * 0.88
        top = rect.top() + rect.height() * 0.06
        cup = QRectF(cx - w / 2, top, w, h)
        p.setPen(QPen(self.tint, 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(cup, 4, 4)
        # 水位（微动）
        frac = 0.45 + 0.15 * math.sin(self._t * 3)
        water_top = cup.bottom() - cup.height() * frac
        p.save()
        p.setClipRect(cup.adjusted(2, 2, -2, -2))
        p.setPen(Qt.NoPen)
        p.setBrush(self.tint)
        p.drawRect(QRectF(cup.left(), water_top, cup.width(),
                          cup.bottom() - water_top))
        p.restore()


class ActivityPopup(ReminderPopup):
    def __init__(self, action, minutes):
        super().__init__(i18n.tr("该动一动了"), action,
                         i18n.tr("建议活动约 {} 分钟").format(minutes))
        self.tint = QColor(design.SUCCESS)
        self.surface = QColor(design.SUCCESS_SURFACE)

    def _draw_icon(self, p, rect):
        p.setPen(QPen(self.tint, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        cx = rect.center().x()
        cy = rect.center().y() + rect.height() * 0.06
        amp = rect.height() * 0.16
        # 头
        p.drawEllipse(QPointF(cx, cy - amp * 1.5), rect.height() * 0.09, rect.height() * 0.09)
        # 身体
        p.drawLine(QPointF(cx, cy - amp), QPointF(cx, cy + amp))
        # 手臂（拉伸摆动）
        sw = math.sin(self._t * 4)
        p.drawLine(QPointF(cx, cy - amp * 0.5), QPointF(cx - amp * 1.2, cy + sw * amp * 0.6))
        p.drawLine(QPointF(cx, cy - amp * 0.5), QPointF(cx + amp * 1.2, cy - sw * amp * 0.6))
        # 腿
        lw = math.sin(self._t * 4 - 0.5)
        p.drawLine(QPointF(cx, cy + amp), QPointF(cx - amp * 0.6, cy + amp * 2.0 + lw * amp * 0.3))
        p.drawLine(QPointF(cx, cy + amp), QPointF(cx + amp * 0.6, cy + amp * 2.0 - lw * amp * 0.3))


class AudioBanner(QWidget):
    """听音横幅：宽度与提醒弹窗一致，一行高，随其他弹窗出现。"""

    def __init__(self, width, listen_min, rest_text="", on_top=True):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._on_top_on_show = on_top
        self.listen_min = listen_min
        self.rest_text = rest_text
        self.audio_font_px = 15
        h = 44
        fm = QFontMetrics(design.font_headline())
        text_w = fm.horizontalAdvance(self._full_text())
        # 左图标区(44px) + 右侧留白(18px)
        self.resize(max(width, text_w + 62), h)

        # 10 秒后自动消失
        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.setInterval(10000)
        self._auto_timer.timeout.connect(self.hide)

    def _full_text(self):
        text = i18n.tr("听音时间: {} min").format(self.listen_min)
        if self.rest_text:
            text += " · " + self.rest_text
        return text

    def place_above(self, pos):
        self.move(pos.x(), max(0, pos.y() - self.height() - 6))

    def show_top(self):
        self.show()
        self.raise_()
        self._auto_timer.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        path = rounded_path(rect, design.RADIUS_CARD)
        # 白色卡片 + 细描边
        p.setPen(QPen(design.CARD_BORDER, 1))
        p.setBrush(design.CARD)
        p.drawPath(path)

        # 耳机图标（品牌蓝）
        cx = rect.left() + 22
        cy = rect.center().y()
        self._draw_headphone(p, cx, cy, rect.height() * 0.34,
                             color=design.PRIMARY if not self.rest_text else design.DESTRUCTIVE)

        p.setFont(design.font_headline())
        p.setPen(design.FOREGROUND if not self.rest_text else design.DESTRUCTIVE)
        text = self._full_text()
        p.drawText(QRectF(cx + 17, 0, rect.right() - cx - 17 - 18, rect.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, text)
        p.end()

    @staticmethod
    def _draw_headphone(p, cx, cy, s, color=None):
        """在 (cx, cy) 中心画一个耳机图标，s 为参考尺度。"""
        tint = QColor(color) if color else QColor(WHITE)
        ew = s * 0.46          # 耳罩宽度
        eh = s * 0.80          # 耳罩高度
        rr = ew * 0.42
        top = cy - s * 0.02
        half = s * 0.42        # 耳罩中心到图标中线的距离
        # 头带（顶部弧线）
        band = QPainterPath()
        band.moveTo(cx - half, top + s * 0.06)
        band.cubicTo(cx - half, cy - s * 0.62,
                     cx + half, cy - s * 0.62,
                     cx + half, top + s * 0.06)
        p.setPen(QPen(tint, max(1.8, s * 0.22), Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(band)
        # 左右耳罩
        p.setPen(Qt.NoPen)
        p.setBrush(tint)
        p.drawRoundedRect(QRectF(cx - half - ew, top, ew, eh), rr, rr)
        p.drawRoundedRect(QRectF(cx + half, top, ew, eh), rr, rr)