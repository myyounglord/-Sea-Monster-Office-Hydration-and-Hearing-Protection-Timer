# -*- coding: utf-8 -*-
"""系统信息：显示器分辨率 / PPI、耳机检测、系统时间。"""

import datetime


def now():
    return datetime.datetime.now()


# ---------------------------------------------------------------------------
# 显示器信息（依赖 QApplication 已创建）
# ---------------------------------------------------------------------------
_screen_cache = {}


def screen_info():
    """返回 {width, height, ppi, logical_dpi, dpr}（物理像素）。"""
    global _screen_cache
    if _screen_cache:
        return _screen_cache
    try:
        from PySide6.QtGui import QGuiApplication
        scr = QGuiApplication.primaryScreen()
        geo = scr.geometry()
        pppi = scr.physicalDotsPerInch()      # 物理 PPI
        ldpi = scr.logicalDotsPerInch()       # 逻辑 DPI（缩放后）
        dpr = scr.devicePixelRatio()
        info = {
            "width": geo.width(),
            "height": geo.height(),
            "ppi": round(pppi, 1),
            "logical_dpi": round(ldpi, 1),
            "dpr": dpr,
        }
    except Exception:
        info = {"width": 1920, "height": 1080, "ppi": 96.0,
                "logical_dpi": 96.0, "dpr": 1.0}
    _screen_cache = info
    return info


def mm_to_px(mm):
    """物理毫米 -> 像素（按物理 PPI 换算）。"""
    ppi = screen_info()["ppi"] or 96.0
    return max(1, round(mm / 25.4 * ppi))


def two_coins_size():
    """两枚硬币略大（横向排布）的弹窗尺寸（宽, 高），单位: 逻辑像素。"""
    dpr = screen_info()["dpr"] or 1.0
    # 一枚硬币直径约 25mm，两枚"略大"横向约 56mm，高约 28mm
    w = mm_to_px(56) // int(dpr)
    h = mm_to_px(30) // int(dpr)
    return max(240, w), max(120, h)


def card_size():
    """香烟盒 / 身份证卡片大小的设置窗口（宽, 高），逻辑像素。"""
    dpr = screen_info()["dpr"] or 1.0
    w = mm_to_px(86) // int(dpr)   # 香烟盒宽度 86mm
    h = mm_to_px(54) // int(dpr)
    return max(340, w), max(260, h)


# ---------------------------------------------------------------------------
# 耳机检测（最佳努力：枚举 MMDevices 渲染端点）
# ---------------------------------------------------------------------------
_HEADPHONE_KEYWORDS = (
    "headphone", "headset", "earphone", "earbud", "ear-bud",
    "耳机", "耳麦", "耳塞", "蓝牙", "bluetooth",
)

# 峰值音量高于此阈值才视为"真的在放声"（排除挂脖子上无输出的情况）
PLAYING_PEAK_THRESHOLD = 0.001


def is_headphone_connected():
    """检测是否插入耳机/耳麦。基于注册表 MMDevices 渲染端点状态。

    DeviceState: 1=ACTIVE(已插入/启用), 2=DISABLED, 4=NOTPRESENT, 8=UNPLUGGED。
    返回 True 表示当前存在激活的耳机/耳麦端点。
    """
    try:
        import winreg
    except ImportError:
        return False
    base = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
    except OSError:
        return False
    idx = 0
    while True:
        try:
            sub_name = winreg.EnumKey(key, idx)
        except OSError:
            break
        idx += 1
        sub_path = base + "\\" + sub_name
        state = 0
        name = ""
        try:
            sub = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_path)
        except OSError:
            continue
        try:
            state, _ = winreg.QueryValueEx(sub, "DeviceState")
        except OSError:
            pass
        try:
            prop = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_path + "\\Properties")
            vpos = 0
            while True:
                try:
                    vname, vdata, vtype = winreg.EnumValue(prop, vpos)
                except OSError:
                    break
                if vtype == winreg.REG_SZ and isinstance(vdata, str) and len(vdata) > 2:
                    low = vdata.lower()
                    if any(k in low for k in _HEADPHONE_KEYWORDS):
                        name = vdata
                        break
                vpos += 1
        except OSError:
            pass
        if name:
            if state == 1:
                return True
            # 某些设备即使未激活也可能残留，稳妥起见只认激活状态
    return False


def headphone_playing_state():
    """用 pycaw 读耳机（渲染）端点的峰值音量，判断是否真的在出声。

    返回三元态：
      None        —— pycaw 不可用 / 读取失败，调用方应退化为「连接即算在听」；
      True/False  —— 耳机端点峰值是否高于阈值（即是否真的在放声）。
    """
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities, IAudioMeterInformation, EDataFlow
    except Exception:
        return None
    try:
        # 只枚举渲染端点（排除麦克风等采集设备，避免"耳机式麦克风"误判）
        devices = AudioUtilities.GetAllDevices(EDataFlow.eRender.value)
    except Exception:
        return None
    matched = False
    for dev in devices:
        try:
            state = getattr(dev.state, "value", dev.state)
            if state != 1:  # 1 = ACTIVE
                continue
            name = (dev.FriendlyName or "").lower()
            if not any(k in name for k in _HEADPHONE_KEYWORDS):
                continue
            matched = True
            iface = dev._dev.Activate(
                IAudioMeterInformation._iid_, comtypes.CLSCTX_ALL, None)
            meter = iface.QueryInterface(IAudioMeterInformation)
            peak = float(meter.GetPeakValue())
            if peak > PLAYING_PEAK_THRESHOLD:
                return True
        except Exception:
            continue
    # 匹配到耳机端点在渲染侧但全部静音 → False；没匹配到 → 降级 None（按连接即算）
    return False if matched else None


def headphone_volume():
    """读取耳机（渲染）端点当前输出强度，估算为 0-100 的百分比。

    强度 ≈ 系统默认渲染端点主音量(0-1) × 耳机端点峰值(0-1)。
    返回浮点百分比；读不到返回 None。
    """
    try:
        import comtypes
        from pycaw.pycaw import (AudioUtilities, IAudioMeterInformation,
                                 IAudioEndpointVolume, EDataFlow)
    except Exception:
        return None
    master = None
    try:
        speakers = AudioUtilities.GetSpeakers()
        # 兼容新版 pycaw：AudioDevice 不再有 Activate，需经底层 _dev 激活
        imm = getattr(speakers, "_dev", speakers)
        iv = imm.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
        vol = iv.QueryInterface(IAudioEndpointVolume)
        master = float(vol.GetMasterVolumeLevelScalar())
    except Exception:
        master = None
    peak = None
    try:
        devices = AudioUtilities.GetAllDevices(EDataFlow.eRender.value)
    except Exception:
        devices = []
    for dev in devices:
        try:
            state = getattr(dev.state, "value", dev.state)
            if state != 1:  # ACTIVE
                continue
            name = (dev.FriendlyName or "").lower()
            if not any(k in name for k in _HEADPHONE_KEYWORDS):
                continue
            iface = dev._dev.Activate(
                IAudioMeterInformation._iid_, comtypes.CLSCTX_ALL, None)
            meter = iface.QueryInterface(IAudioMeterInformation)
            peak = float(meter.GetPeakValue())
            break
        except Exception:
            continue
    if peak is None or master is None:
        return None
    return round(max(0.0, min(1.0, peak)) * max(0.0, min(1.0, master)) * 100.0, 1)


def estimate_spl(volume_percent):
    """由输出强度百分比粗略估算声压级（dB SPL）。

    仅为估算：真实声压级取决于耳机灵敏度 / 阻抗 / 增益等硬件参数，
    同为 50% 音量在不同耳机上可能相差 10 dB 以上。
    参考模型：满幅(100%)≈100 dB SPL（常见便携耳机的保守典型上限），
    用 20·log10 换算数字电平相对衰减。
    """
    if volume_percent is None:
        return None
    p = max(0.0, min(100.0, float(volume_percent))) / 100.0
    if p <= 0:
        return 0.0
    import math
    return round(100.0 + 20.0 * math.log10(p), 1)


# ---------------------------------------------------------------------------
# Windows 设备插拔通知（事件驱动：注册系统 WM_DEVICECHANGE，不轮询）
# ---------------------------------------------------------------------------
import ctypes
from ctypes import wintypes

WM_DEVICECHANGE = 0x0219
DBT_DEVICEARRIVAL = 0x8000
DBT_DEVICEREMOVECOMPLETE = 0x8004
DBT_DEVTYP_DEVICEINTERFACE = 0x00000005
DEVICE_NOTIFY_WINDOW_HANDLE = 0x00000000


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_uint8 * 8),
    ]


def _make_guid(d1, d2, d3, tail):
    g = _GUID()
    g.Data1 = d1
    g.Data2 = d2
    g.Data3 = d3
    g.Data4[:] = tail
    return g


# 音频设备接口类 GUID（Render 输出 = 耳机/音箱；Audio 为更宽泛的类别）
KSCATEGORY_AUDIO = _make_guid(0x6994AD04, 0x93EF, 0x11D0,
                              (0xA3, 0xCC, 0x00, 0xA0, 0xC9, 0x22, 0x31, 0x96))
KSCATEGORY_RENDER = _make_guid(0x65E8773E, 0x8F56, 0x11D0,
                               (0xA3, 0xB9, 0x00, 0xA0, 0xC9, 0x22, 0x31, 0x96))


class _DEV_BROADCAST_DEVICEINTERFACE(ctypes.Structure):
    _fields_ = [
        ("dbcc_size", ctypes.c_uint32),
        ("dbcc_devicetype", ctypes.c_uint32),
        ("dbcc_reserved", ctypes.c_uint32),
        ("dbcc_classguid", _GUID),
        ("dbcc_name", ctypes.c_wchar),
    ]


_WPARAM_T = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class _POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MSG(ctypes.Structure):
    """Windows MSG 结构（用于从原生事件指针读取消息与参数）。"""
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", _WPARAM_T),
        ("lParam", _WPARAM_T),
        ("time", wintypes.DWORD),
        ("pt", _POINT),
    ]


def register_device_notification(hwnd):
    """在 hwnd 上注册音频设备接口变更通知。

    返回 (通知句柄列表, 需保活的结构体列表)。失败时返回空列表。
    """
    handles = []
    keepalive = []
    try:
        user32 = ctypes.windll.user32
        user32.RegisterDeviceNotificationW.restype = wintypes.HANDLE
        user32.RegisterDeviceNotificationW.argtypes = [
            wintypes.HWND, ctypes.c_void_p, wintypes.DWORD]
        for g in (KSCATEGORY_AUDIO, KSCATEGORY_RENDER):
            filt = _DEV_BROADCAST_DEVICEINTERFACE()
            filt.dbcc_size = ctypes.sizeof(_DEV_BROADCAST_DEVICEINTERFACE)
            filt.dbcc_devicetype = DBT_DEVTYP_DEVICEINTERFACE
            filt.dbcc_reserved = 0
            filt.dbcc_classguid = g
            h = user32.RegisterDeviceNotificationW(
                wintypes.HWND(hwnd), ctypes.byref(filt),
                DEVICE_NOTIFY_WINDOW_HANDLE)
            if h:
                handles.append(h)
                keepalive.append(filt)
    except Exception:
        handles = []
        keepalive = []
    return handles, keepalive


def unregister_device_notification(handles):
    try:
        user32 = ctypes.windll.user32
        user32.UnregisterDeviceNotification.restype = wintypes.BOOL
        user32.UnregisterDeviceNotification.argtypes = [wintypes.HANDLE]
        for h in handles:
            try:
                user32.UnregisterDeviceNotification(h)
            except Exception:
                pass
    except Exception:
        pass