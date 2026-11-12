# HuntOverlay 中文汉化版 (Chinese Localization)

> 本仓库是 [HuntOverlay by sKhaled](https://github.com/uzpj/HuntOverlay-by-sKhaled) 的中文化分支，
> 仅做界面汉化与轻微调整，未修改任何点位数据与核心逻辑。
> 原项目作者 sKhaled；POI 数据由 Kamille (https://github.com/waibcam) 及其 Discord 社区提供。
> 原项目演示视频：https://youtu.be/uo_AdHLiIgo

一款面向《猎杀对决：1896》(Hunt: Showdown) 的轻量级实时屏幕覆盖层工具，将地图资源点（POI）直接标注在游戏画面上。点击穿透、可配置、配置本地持久化，不修改任何游戏文件。

---

## 与原版的差异（本分支改动）

- 全部界面文案汉化：控制面板、颜色选择器、按键捕获对话框、系统托盘菜单、帮助文本、报错弹窗
- 地图显示名中文化：静水河口 / 劳森三角洲 / 德萨莱 / 玛门峡谷（内部键名保持英文）
- 点位类别显示名中文化：出生点、军械库、猎塔、瞭望塔、工作台、野外 Boss、甲虫点、彩蛋、近战武器、收银机、可刷经验点
- 地图下拉框改为"显示中文 + 内部英文键"，`config.json` 中保存的仍是英文地图名
- 屏幕右上角的地图名标签显示中文

**兼容性**：`data.json` / `poiData.json` / `config.json` 的结构与键名与原版完全一致，可与原版互换使用。

---

## 免责声明

本项目与 Crytek 无任何隶属或认可关系。

- 请自担风险使用，不提供任何保证
- 本工具不修改游戏文件、不读取游戏内存、不注入、不挂钩游戏进程
- 仅作为信息参考用途，请遵守游戏服务条款

---

## 功能

- 实时屏幕地图覆盖层
- 支持全部地图
- 点位类别可配置（按类别开关）
- 每个类别独立颜色选择
- 点位全局大小缩放
- 点击穿透，不阻挡游戏输入
- 快捷键驱动
- 配置本地持久化保存
- 按类别软隐藏单个点位（不删除数据）

## 工作原理

覆盖层从 JSON 文件加载点位数据，投影到用户可配置的屏幕矩形上。坐标由猎杀对决的 4096x4096 地图网格归一化后渲染为简单图形。

覆盖层以独立窗口的形式悬浮在游戏上方，运行前请将游戏设置为**无边框窗口**模式（独占全屏会遮住覆盖层）。

## 文件存储

首次运行会在以下目录生成配置文件：

`%LOCALAPPDATA%\HuntOverlay\`

- `data.json` — 点位坐标数据（可自行添加资源点）
- `poiData.json` — 点位样式定义（半径、默认颜色）
- `config.json` — 用户设置（类别开关、颜色、地图选择、隐藏点位、缩放比例）

## 快捷键

| 按键 | 功能 |
|---|---|
| 反引号 `` ` `` | 覆盖层总开关 开 / 关 |
| Tab | 显示或隐藏覆盖层 |
| H | 隐藏覆盖层 |
| 1 2 3 4 | 切换地图（需在面板启用数字键切换） |
| Ctrl + Alt + Shift + Delete | 隐藏鼠标悬停的点位（仅当前类别，软隐藏） |

所有快捷键均可通过面板的"按键设置"自行修改。

---

## 安装运行

### 方式一：从源码运行

要求：Python 3.10+，PySide6

```
pip install pyside6
python HuntOverlay.py
```

### 方式二：打包为单文件 exe

```
py -m PyInstaller --noconfirm --onefile --windowed --name HuntOverlay --icon myicon.ico --add-data "data.json;." --add-data "poiData.json;." --add-data "myicon.ico;." HuntOverlay.py
```

输出位于 `dist\HuntOverlay.exe`。

### SmartScreen 提示

本程序未做代码签名，首次运行 Windows 可能弹出 SmartScreen 警告，点击"更多信息 → 仍要运行"即可。

---

## 许可证

本项目沿用原项目的 [MIT License](LICENSE)。

你可以自由使用、修改、再分发本代码，但需保留作者署名与许可证文本。

## 致谢与来源

- 原项目：**Hunt Map Overlay by sKhaled** — https://github.com/uzpj/HuntOverlay-by-sKhaled （另有维护分支 https://github.com/stefanjay/HuntOverlay-by-sKhaled ）
- POI 数据：Kamille (https://github.com/waibcam) 及其 Discord 社区
- 本分支改动：界面汉化（详见上文"与原版的差异"）
