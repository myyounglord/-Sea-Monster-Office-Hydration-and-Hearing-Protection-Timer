# 海怪健康助手 (SeaMonster)

一款贴心的 Windows 桌面健康助手，专注于提升你的工作与生活质量。

## ✨ 特色功能

- **💧 智能饮水提醒**：根据你的性别和活动状态，定时提醒你喝水，保持最佳水分平衡。
- **🏃‍♂️ 活动休息提醒**：久坐提醒，每小时建议起身活动几分钟，保护你的腰椎和颈椎。
- **🎧 听力健康保护**：
    - 自动检测耳机连接状态。
    - 监听系统音量和听音时长。
    - 根据 WHO 的「60-60」原则（音量<60%，时长<60分钟）给出专业建议。
- **🌐 多语言支持**：内置简体中文和 English 双语切换，支持自动跟随系统语言。
- **🎨 现代化 UI**：采用 PySide6 (Qt for Python) 构建，界面简洁美观，支持系统深浅色模式。
- **📊 听音数据分析**：提供过去一周的听音时长和音量统计，可视化你的听力健康趋势。
- **⚙️ 高度可配置**：所有提醒间隔、饮水量、开机自启等选项都可以在设置中自由调整。

## 🛠️ 技术栈

- **编程语言**: Python 3
- **UI 框架**: PySide6 (Qt)
- **音频设备接口**: pycaw (Windows Core Audio API)
- **打包工具**: PyInstaller

## 🚀 快速开始

### 安装

1.  从以下链接下载最新的安装包 `海怪安装程序.exe`：
    > [请在此处填写你的网盘或其他下载链接]
2.  双击运行安装程序，按照提示完成安装。
3.  安装完成后，桌面会自动创建快捷方式，双击即可启动。

### 运行环境

- **操作系统**: Windows 10 / 11
- **依赖**: 无需安装 Python 环境，所有依赖均已打包在安装程序中。

## 📁 项目结构

```
sea-monster/
├── main.py                  # 程序入口
├── design.py                # 设计常量与全局样式表
├── config.py                # 配置管理
├── core.py                  # 核心逻辑与计时器
├── i18n.py                  # 国际化支持 (中/英)
├── sysinfo.py               # 系统信息 (音量、耳机检测)
├── recommendations.py        # 健康建议与文案
├── popups.py                # 系统托盘与弹窗提醒
├── dialogs.py               # 开机欢迎与全屏休息弹窗
├── settings_window.py       # 设置窗口
├── listening_stats_window.py# 听音统计与分析窗口
├── autostart.py             # 开机自启动管理
├── installer.py             # 安装程序源码
├── uninstaller.py           # 卸载程序源码
└── assets/                  # 图标与图片资源
```

## 🌍 语言切换

在「设置」>「系统」卡片中，可以找到语言切换下拉框：
- **跟随系统**: 自动根据 Windows 系统语言选择中文或英文。
- **简体中文**: 强制使用中文界面。
- **English**: 强制使用英文界面。

切换后无需重启，界面会即时刷新。

## 🏗️ 从源码构建

如果你想从源码构建安装包，需要：

1.  安装 Python 3.10+
2.  安装依赖：
    ```bash
    pip install PySide6 pycaw comtypes psutil pyinstaller
    ```
3.  在项目根目录下运行：
    ```bash
    # 构建主程序
    pyinstaller 海怪.spec

    # 构建卸载程序
    pyinstaller 卸载海怪.spec

    # 构建安装程序 (会自动打包上面两个 exe)
    pyinstaller 海怪安装程序.spec
    ```

构建完成的产物会在 `dist` 目录下。

## 📄 许可证

本项目仅供学习和个人使用。

---
**SeaMonster Health Assistant** · Keep Healthy, Keep Working.
