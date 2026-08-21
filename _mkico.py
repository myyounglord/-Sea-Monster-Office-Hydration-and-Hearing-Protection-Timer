# -*- coding: utf-8 -*-
"""把 assets/app_icon.jpg / settings_icon.jpg 转成多尺寸 ICO（PNG 条目）。"""
import io
import os
import struct
import sys
from collections import deque

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt, QBuffer, QIODevice

app = QApplication(sys.argv)
base = os.path.dirname(os.path.abspath(__file__))


def remove_bg(image):
    """从边缘泛洪，只删去与边界相连的近白背景（保留图标内部白色）。"""
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = image.width(), image.height()
    seen = [[False] * w for _ in range(h)]
    dq = deque()
    for x in range(w):
        dq.append((x, 0)); dq.append((x, h - 1))
    for y in range(h):
        dq.append((0, y)); dq.append((w - 1, y))

    def near_white(c):
        return c.red() > 230 and c.green() > 230 and c.blue() > 230

    while dq:
        x, y = dq.popleft()
        if x < 0 or y < 0 or x >= w or y >= h or seen[y][x]:
            continue
        seen[y][x] = True
        c = image.pixelColor(x, y)
        if not near_white(c):
            continue
        c.setAlpha(0)
        image.setPixelColor(x, y, c)
        dq.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])
    return image


def write_ico(src_path, out_path):
    img = remove_bg(QImage(src_path))
    pngs = []
    for s in (16, 32, 48, 64, 128, 256):
        scaled = img.scaled(s, s, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        scaled.save(buf, "PNG")
        pngs.append((s, bytes(buf.data())))
        buf.close()
    out = io.BytesIO()
    out.write(struct.pack("<HHH", 0, 1, len(pngs)))
    offset = 6 + 16 * len(pngs)
    for s, data in pngs:
        w = 0 if s >= 256 else s
        h = 0 if s >= 256 else s
        out.write(struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    for _, data in pngs:
        out.write(data)
    with open(out_path, "wb") as f:
        f.write(out.getvalue())


write_ico(os.path.join(base, "assets", "app_v3.jpg"),
          os.path.join(base, "app.ico"))
write_ico(os.path.join(base, "assets", "settings_v3.jpg"),
          os.path.join(base, "settings.ico"))
print("ICO OK", os.path.getsize(os.path.join(base, "app.ico")),
      os.path.getsize(os.path.join(base, "settings.ico")))
