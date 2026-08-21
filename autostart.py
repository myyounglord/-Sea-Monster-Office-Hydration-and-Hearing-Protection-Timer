# -*- coding: utf-8 -*-
"""开机自启动（注册表）与桌面快捷方式。"""

import os
import sys
import subprocess
import tempfile


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "SeaMonster"


def app_dir():
    """exe 所在目录（用于注册表自启路径）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _pythonw_path():
    """源码运行时自启动使用：无控制台窗口的 pythonw.exe。"""
    exe = sys.executable
    base = os.path.splitext(exe)[0]
    cand = base + "w.exe"
    if os.path.exists(cand):
        return cand
    return exe


def app_command():
    """返回自启动所用的目标程序与参数（target, arguments）。"""
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    return _pythonw_path(), '"{}"'.format(os.path.join(app_dir(), "main.py"))


def is_autostart_enabled():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY)
        try:
            winreg.QueryValueEx(key, APP_NAME)
            return True
        except OSError:
            return False
    except OSError:
        return False


def set_autostart(enable):
    target, args = app_command()
    cmd = '"{}" {}'.format(target, args).strip()
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
        if enable:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except OSError:
                pass
        winreg.CloseKey(key)
        return True
    except OSError:
        return False


def desktop_dir():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders")
        val, _ = winreg.QueryValueEx(key, "Desktop")
        return val
    except OSError:
        return os.path.join(os.path.expanduser("~"), "Desktop")


def _resource_dir():
    """资源目录：单文件运行时指向解压临时目录；否则指向 exe/源码目录。"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        return base
    return os.path.dirname(os.path.abspath(__file__))


def icon_path(settings=False):
    """应用图标。打包时把 icon/app.ico / icon/settings.ico 一起放在 exe 同一根目录即可找到。"""
    name = "settings.ico" if settings else "app.ico"
    # 单文件：优先 _MEIPASS；源码/包文件夹：直接当前目录
    # 优先找 icon/ 子目录，其次找根目录（兼容旧版）
    p1 = os.path.join(_resource_dir(), "icon", name)
    if os.path.exists(p1):
        return p1
    p2 = os.path.join(_resource_dir(), name)
    if os.path.exists(p2):
        return p2
    p3 = os.path.join(app_dir(), "icon", name)
    if os.path.exists(p3):
        return p3
    p4 = os.path.join(app_dir(), name)
    return p4 if os.path.exists(p4) else ""


def create_desktop_shortcut(name="海怪"):
    """用 VBScript（WScript.Shell）创建桌面快捷方式，避开 PowerShell 限制。"""
    target, args = app_command()
    shortcut = os.path.join(desktop_dir(), "{}.lnk".format(name))
    icon = icon_path()
    vbs = (
        'Set ws = CreateObject("WScript.Shell")\n'
        'Set s = ws.CreateShortcut("{lnk}")\n'
        's.TargetPath = "{tgt}"\n'
        's.Arguments = "{arg}"\n'
        's.WorkingDirectory = "{wd}"\n'
        '{icon_line}'
        's.Save\n'
    ).format(
        lnk=shortcut.replace('"', '""'),
        tgt=target.replace('"', '""'),
        arg=args.replace('"', '""'),
        wd=app_dir().replace('"', '""'),
        icon_line=('s.IconLocation = "{}"\n'.format(icon.replace('"', '""'))
                   if icon else ""),
    )
    fd, vbs_path = tempfile.mkstemp(suffix=".vbs")
    os.close(fd)
    try:
        with open(vbs_path, "w", encoding="gbk") as f:
            f.write(vbs)
        subprocess.run(["cscript", "//Nologo", vbs_path],
                       check=True, capture_output=True, timeout=20,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        return True, shortcut
    except Exception as e:
        return False, str(e)
    finally:
        try:
            os.remove(vbs_path)
        except OSError:
            pass
