# HuntOverlay.py
# Hunt Map Overlay By sKhaled
#
# =====================================================================
# 中文汉化版说明（Chinese Localization Fork）
#   原项目：HuntOverlay by sKhaled
#           https://github.com/uzpj/HuntOverlay-by-sKhaled
#   协议：  MIT License（原项目，见 LICENSE）
#   本分支改动：全部界面文案汉化（面板/对话框/托盘/帮助文本），
#           地图与点位类别显示名中文化。
#   兼容性说明：地图与类别的内部键名（data.json / config.json 使用）
#           保持英文不变，点位数据与配置文件可与原版互通。
# =====================================================================
#
# Project overview
# This app is a click through, always on top overlay that draws POIs (points of interest)
# inside a user defined rectangle on the screen.
#
# Runtime folder
# All runtime files live in:
#   %LOCALAPPDATA%\HuntOverlay
#
# Seeded files on first run
#   data.json     POI coordinate dataset
#   poiData.json  style definitions for POI types
#   config.json   user settings, per map rect ratios, keybinds, hidden POIs
#
# Core behavior
#   Loads data.json and poiData.json from %LOCALAPPDATA%\HuntOverlay
#   Applies a screen rectangle per map based on detected aspect ratio
#   Draws POIs in that rectangle using normalized coordinates derived from a 4096x4096 grid
#
# New features in this version
#   1) Config version gate
#      If config.json missing or version mismatch, it is replaced with a fresh default config.
#      Current config version: CONFIG_VERSION
#
#   2) Aspect aware rectangles
#      For each map, config stores rect_ratio_by_aspect:
#         "16:9", "21:9", "32:9"
#      On launch, the app detects the current screen aspect and uses the corresponding ratio.
#
#   3) GUI keybind editor
#      Keybinds can be changed from the GUI instead of editing config.json manually.
#
#   4) Default hidden possible_xp entries since they do not include xp as of the post malone event.
#      config.settings.hidden.possible_xp includes:
#         "armories:1508:2096" "
#         "big_towers:1320:3328"
#
#   5) Reset to default config button
#      A GUI button overwrites config.json with fresh defaults and reloads settings immediately.
#
#   6) Minimize to system tray
#      A GUI checkbox controls whether minimizing hides the panel into the system tray.
#
# Map order and numeric switching
# Map order is set to match release order as requested:
#   1 Stillwater Bayou
#   2 Lawson Delta
#   3 DeSalle
#   4 Mammon's Gulch
#
# Hotkeys
# All hotkeys are configurable via GUI.
# Default:
#   toggle_master        ` (backtick)
#   toggle_overlay       Tab
#   hide_overlay         H
#   map_1..map_4         1 2 3 4
#   hide_hovered         Ctrl Alt Shift Delete
#
# Hide behavior note
# If you hide a POI while hovering possible_xp, it only hides it from possible_xp,
# not from its source category (armories, towers, big_towers).
# Hidden POIs are stored per category in config.json.

import sys, os, json, ctypes, traceback, shutil, math, time, platform
import PySide6
from PySide6 import QtCore, QtGui, QtWidgets

# Map order is intentionally set to the release order requested.
MAPS = ["Stillwater Bayou", "Lawson Delta", "DeSalle", "Mammon's Gulch"]

# 中文界面：地图显示名与类别显示名（内部键名保持英文，不影响数据与配置文件）
MAPS_CN = {
    "Stillwater Bayou": "静水河口",
    "Lawson Delta": "劳森三角洲",
    "DeSalle": "德萨莱",
    "Mammon's Gulch": "玛门峡谷",
}

def map_cn(name: str) -> str:
    return MAPS_CN.get(name, name)

CN_CATEGORY_LABELS = {
    "possible_xp": "可刷经验点（猎塔/瞭望塔/军械库）",
    "spawns": "出生点",
    "armories": "军械库",
    "towers": "猎塔",
    "big_towers": "瞭望塔",
    "workbenches": "工作台",
    "wild_targets": "野外 Boss",
    "beetles": "甲虫点",
    "easter_eggs": "彩蛋",
    "melee_weapons": "近战武器",
    "cash_registers": "收银机",
}

# Application release version (shown in the UI / exe metadata).
# Keep CONFIG_VERSION as the config-schema version so additive settings never
# reset an existing user's config.json just because the UI had a new release.
APP_VERSION = "1.1.0"
CONFIG_VERSION = "1.0.1"

# ---------------------------------------------------------------------------
# Redesigned control panel theme (Hunt: Showdown-inspired palette).
# The game overlay stays untouched; these colors apply only to the control UI.
# ---------------------------------------------------------------------------
C_BG = "#0C1013"
C_SURFACE = "#1B1F23"
C_INPUT = "#252A30"
C_BORDER = "#384149"
C_BORDER_SOFT = "#252A30"
C_TEXT = "#DAE2E4"
C_MUTED = "#889BA2"
C_DIM = "#7F919A"
C_ACCENT = "#D7263D"
C_SAND = "#E2B585"
C_DEEP_RED = "#7F1B1D"
C_DARK_RED = "#300700"
C_DANGER = "#FF6F7C"
C_DANGER_BG = "#2A0C0E"

UI_QSS = """
QWidget { color: #DAE2E4; font-family: "Microsoft YaHei UI", "Segoe UI"; font-size: 10pt; }
QDialog { background-color: #15181D; }
QMessageBox { background-color: #1B1F23; }
QMessageBox QLabel { color: #DAE2E4; background: transparent; }
QWidget#panelRoot { background-color: #0C1013; }
QWidget#headerArea, QWidget#pageRoot, QWidget#pageScroll { background: transparent; }
QLabel { background: transparent; }
QLabel#titleLabel { font-size: 16pt; font-weight: bold; color: #DAE2E4; }
QLabel#dialogTitle { font-size: 14pt; font-weight: bold; color: #DAE2E4; }
QLabel#subtitleLabel { color: #889BA2; font-size: 9pt; }
QLabel#sectionTitle { color: #DAE2E4; font-size: 10.5pt; font-weight: bold; }
QLabel#sectionCount { color: #889BA2; font-size: 9pt; }
QLabel#groupHeading { color: #E2B585; font-size: 9pt; font-weight: bold; }
QLabel#mutedLabel { color: #889BA2; }
QLabel#dimLabel { color: #7F919A; font-size: 8pt; }
QLabel#dangerNote { color: #7F919A; font-size: 8pt; }
QLabel#tipTitle { color: #E2B585; font-size: 9pt; font-weight: bold; }
QLabel#tipText { color: #889BA2; font-size: 8pt; }
QLabel#versionLabel { color: #7F919A; font-size: 8pt; }
QLabel#quickText { color: #DAE2E4; font-size: 9pt; }
QLabel#captureDisplay { background-color: #1B1F23; border: 1px solid #384149; border-radius: 10px; color: #E2B585; font-size: 13pt; font-weight: bold; padding: 18px; }
QFrame#separator { background-color: #252A30; border: none; min-height: 1px; max-height: 1px; }
QFrame#card, QFrame#categoryCard, QFrame#tipCard { background-color: #1B1F23; border: 1px solid #252A30; border-radius: 12px; }
QFrame#tipCard { border-radius: 10px; }
QFrame#footerBar { background-color: #12171B; border: none; }
QPushButton { background-color: #252A30; color: #DAE2E4; border: 1px solid #384149; border-radius: 8px; padding: 6px 12px; min-height: 20px; font-size: 9pt; font-weight: bold; }
QPushButton:hover { background-color: #2E353D; border-color: #52636D; }
QPushButton:pressed { background-color: #1B1F23; }
QPushButton:focus { border: 2px solid #E2B585; }
QPushButton:disabled { color: #697B85; background-color: #1B1F23; border-color: #252A30; }
QPushButton#smallButton { padding: 4px 9px; min-height: 18px; border-radius: 6px; }
QPushButton#stepperButton { padding: 0; min-height: 0; font-size: 13pt; border-radius: 6px; }
QPushButton#dangerButton { background-color: #2A0C0E; color: #FF6F7C; border-color: #7F1B1D; }
QPushButton#dangerButton:hover { background-color: #341014; border-color: #D7263D; }
QPushButton#dangerButton:pressed { background-color: #1D0708; }
QPushButton#primaryButton { background-color: #7F1B1D; color: #DAE2E4; border-color: #D7263D; }
QPushButton#primaryButton:hover { background-color: #92202A; border-color: #E44556; }
QPushButton#primaryButton:pressed { background-color: #5C1315; }
QPushButton#openButton { padding: 4px 9px; min-height: 18px; border-radius: 7px; }
QPushButton#colorChip { background: transparent; border: none; padding: 0; min-height: 32px; min-width: 32px; }
QLineEdit#pathField { background-color: #252A30; border: 1px solid #384149; border-radius: 7px; padding: 5px 9px; color: #DAE2E4; font-size: 9pt; }
QComboBox { background-color: #252A30; border: 1px solid #384149; border-radius: 8px; padding: 5px 10px; color: #DAE2E4; min-height: 21px; }
QComboBox:hover { border-color: #52636D; }
QComboBox:focus { border-color: #E2B585; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
QComboBox QAbstractItemView { background-color: #1B1F23; color: #DAE2E4; border: 1px solid #384149; selection-background-color: #7F1B1D; selection-color: #DAE2E4; outline: none; padding: 4px; }
QDoubleSpinBox { background-color: #252A30; border: 1px solid #384149; border-radius: 6px; color: #DAE2E4; padding: 3px 5px; selection-background-color: #7F1B1D; selection-color: #DAE2E4; }
QDoubleSpinBox:focus { border-color: #E2B585; }
QSpinBox, QLineEdit { background-color: #252A30; border: 1px solid #384149; border-radius: 5px; color: #DAE2E4; padding: 3px 5px; selection-background-color: #7F1B1D; selection-color: #DAE2E4; }
QSpinBox:focus, QLineEdit:focus { border-color: #E2B585; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget { background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 4px 0 4px 0; }
QScrollBar::handle:vertical { background-color: #384149; min-height: 28px; border-radius: 3px; }
QScrollBar::handle:vertical:hover { background-color: #52636D; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QTabBar { background: transparent; qproperty-drawBase: 0; }
QTabBar::tab { background: transparent; color: #889BA2; padding: 11px 0 12px 0; border: none; font-weight: bold; font-size: 9pt; min-width: 120px; }
QTabBar::tab:hover { color: #DAE2E4; }
QTabBar::tab:selected { color: #DAE2E4; }
QTabBar::tab:focus { color: #DAE2E4; }
QSlider::groove:horizontal { height: 6px; background-color: #252A30; border-radius: 3px; }
QSlider::sub-page:horizontal { background-color: #7F1B1D; border-radius: 3px; }
QSlider::handle:horizontal { width: 12px; background-color: #D7263D; margin: -5px 0; border-radius: 5px; }
QToolTip { background-color: #252A30; color: #DAE2E4; border: 1px solid #384149; padding: 4px; }
"""


def configure_app_theme(app):
    """Apply the Fusion style and the redesigned panel palette to the app."""
    app.setStyle("Fusion")
    pal = app.palette()
    for role, color in [
        (QtGui.QPalette.Window, QtGui.QColor(C_BG)),
        (QtGui.QPalette.WindowText, QtGui.QColor(C_TEXT)),
        (QtGui.QPalette.Base, QtGui.QColor(C_INPUT)),
        (QtGui.QPalette.AlternateBase, QtGui.QColor(C_SURFACE)),
        (QtGui.QPalette.Text, QtGui.QColor(C_TEXT)),
        (QtGui.QPalette.Button, QtGui.QColor(C_INPUT)),
        (QtGui.QPalette.ButtonText, QtGui.QColor(C_TEXT)),
        (QtGui.QPalette.Highlight, QtGui.QColor(C_DEEP_RED)),
        (QtGui.QPalette.HighlightedText, QtGui.QColor(C_TEXT)),
        (QtGui.QPalette.ToolTipBase, QtGui.QColor(C_INPUT)),
        (QtGui.QPalette.ToolTipText, QtGui.QColor(C_TEXT)),
    ]:
        pal.setColor(role, color)
    app.setPalette(pal)
    app.setStyleSheet(UI_QSS)

user32 = ctypes.windll.user32
GetKey = user32.GetAsyncKeyState

# Win32 virtual key codes used by defaults and modifier detection.
VK_TAB = 0x09
VK_H = 0x48
VK_BT = 0xC0
VK1, VK2, VK3, VK4 = 0x31, 0x32, 0x33, 0x34

VK_ESC = 0x1B
VK_DELETE = 0x2E
VK_LBUTTON = 0x01
VK_F2 = 0x71
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12

DEFAULT_HIDDEN_POSSIBLE_XP = [
    "armories:1508:2096",
    "big_towers:1320:3328",
]

def key(vk: int) -> bool:
    return (GetKey(vk) & 0x8000) != 0

def topmost(hwnd: int) -> None:
    try:
        user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40)
    except:
        pass

def click_through(hwnd: int) -> None:
    try:
        style = user32.GetWindowLongW(hwnd, -20)
        user32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x80 | 0x8000000 | 0x20)
    except:
        pass

def bd() -> str:
    # Base directory used by bundled builds (PyInstaller _MEIPASS) and normal .py runs.
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

def udir() -> str:
    # All runtime files live here.
    p = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "HuntOverlay")
    os.makedirs(p, exist_ok=True)
    return p

def ensure_user_file(filename: str) -> str:
    """
    Ensure a file exists in %LOCALAPPDATA%\\HuntOverlay by copying from:
      1) bundled resources (PyInstaller _MEIPASS)
      2) script folder (when running as .py)
    Returns the user file path.
    """
    dst = os.path.join(udir(), filename)
    if os.path.isfile(dst):
        return dst

    src1 = os.path.join(bd(), filename)
    src2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)

    src = src1 if os.path.isfile(src1) else (src2 if os.path.isfile(src2) else "")
    if src:
        try:
            shutil.copyfile(src, dst)
        except:
            pass

    return dst

ICON = os.path.join(bd(), "myicon.ico") if os.path.isfile(os.path.join(bd(), "myicon.ico")) else ""
DATA_PATH = ensure_user_file("data.json")
STYLE_PATH = ensure_user_file("poiData.json")
CONFIG_PATH = os.path.join(udir(), "config.json")
MARKS_PATH = os.path.join(udir(), "round_marks.json")

def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path: str, obj) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(obj, indent=2))
    except:
        pass

def q2rgb(c: QtGui.QColor):
    return [c.red(), c.green(), c.blue()]

def rgb2q(v, fallback=QtGui.QColor(255, 180, 80)) -> QtGui.QColor:
    try:
        r, g, b = v
        return QtGui.QColor(int(r), int(g), int(b))
    except:
        return QtGui.QColor(fallback)

def screenWH():
    g = QtGui.QGuiApplication.primaryScreen().geometry()
    return g.width(), g.height()

def detect_aspect_label(w: int, h: int) -> str:
    """
    Aspect bucketing
    32:9 if a >= 3.20
    21:9 if a >= 2.20
    else 16:9
    """
    if h <= 0:
        return "16:9"
    a = float(w) / float(h)
    if a >= 3.20:
        return "32:9"
    if a >= 2.20:
        return "21:9"
    return "16:9"

def default_rect_ratio_16_9():
    return {"rx": 0.30859375, "ry": 0.14583333333333334, "rw": 0.383984375, "rh": 0.6833333333333333}

def default_rect_ratio_21_9():
    return {"rx": 0.35625, "ry": 0.14722222222222223, "rw": 0.287109375, "rh": 0.6814814814814815}
def default_rect_ratio_32_9():
    return {"rx": 0.404296875, "ry": 0.14722222222222223, "rw": 0.191015625, "rh": 0.6791666666666667}

def default_rect_ratio_by_aspect():
    return {"16:9": default_rect_ratio_16_9(), "21:9": default_rect_ratio_21_9(), "32:9": default_rect_ratio_32_9()}

def default_keybinds():
    """
    Keybind schema is stored under settings.keybinds
    Each action is a dict:
      vk: int virtual key code
      ctrl alt shift: optional booleans for modifier gated binds
    Only hide_hovered uses modifiers by default.
    """
    return {
        "toggle_master": {"vk": VK_BT},
        "toggle_overlay": {"vk": VK_TAB},
        "hide_overlay": {"vk": VK_H},
        "map_1": {"vk": VK1},
        "map_2": {"vk": VK2},
        "map_3": {"vk": VK3},
        "map_4": {"vk": VK4},
        "hide_hovered": {"vk": VK_DELETE, "ctrl": True, "alt": True, "shift": True},
        "clear_round_marks": {"vk": VK_F2},
    }

def vk_to_label(vk: int) -> str:
    if vk == VK_TAB: return "Tab"
    if vk == VK_BT: return "`"
    if vk == VK_DELETE: return "Delete"
    if vk == VK_SHIFT: return "Shift"
    if vk == VK_CONTROL: return "Ctrl"
    if vk == VK_MENU: return "Alt"
    if 0x70 <= vk <= 0x87: return f"F{vk - 0x6F}"
    if 0x30 <= vk <= 0x39: return chr(vk)
    if 0x41 <= vk <= 0x5A: return chr(vk)
    if vk == VK_ESC: return "Esc"
    return f"VK_{vk}"

def rotate90cw_norm(x, y):
    """
    Converts 4096 map coordinates into normalized u,v (0..1) after 90° clockwise rotation.
    v is top down for painting.
    """
    xr = float(y)
    yr = 4095.0 - float(x)
    u = xr / 4095.0
    v = yr / 4095.0
    if u < 0: u = 0.0
    if u > 1: u = 1.0
    if v < 0: v = 0.0
    if v > 1: v = 1.0
    return u, v

def detect_data_format(game_data) -> str:
    """
    Supports two formats
    indexed_r: list of dicts with "i" map index and "r" categories
    named: list of dicts with "n" map name and direct category arrays
    """
    if isinstance(game_data, list) and game_data:
        a = game_data[0]
        if isinstance(a, dict) and "i" in a and ("r" in a or "a" in a):
            return "indexed_r"
        if isinstance(a, dict) and "n" in a:
            return "named"
    return "unknown"

def get_map_block(game_data, fmt: str, map_name: str):
    if fmt == "named":
        for m in game_data:
            if isinstance(m, dict) and m.get("n") == map_name:
                return m
        return None

    if fmt == "indexed_r":
        idx = MAPS.index(map_name)
        for m in game_data:
            if isinstance(m, dict) and m.get("i") == idx:
                return m
        return None

    return None

def get_category_list(map_block, fmt: str, category: str):
    if not isinstance(map_block, dict):
        return []
    if fmt == "named":
        v = map_block.get(category, [])
        return v if isinstance(v, list) else []
    if fmt == "indexed_r":
        r = map_block.get("r", {})
        if isinstance(r, dict):
            v = r.get(category, [])
            return v if isinstance(v, list) else []
        return []
    return []

def find_style_by_category(style_json, category: str):
    if not isinstance(style_json, dict):
        return None
    for _, spec in style_json.items():
        if isinstance(spec, dict) and spec.get("categories") == category:
            return spec
    return None

def category_order_from_style(style_json):
    """Return normal categories from poiData.json in file order."""
    order = []
    if not isinstance(style_json, dict):
        return order
    for spec in style_json.values():
        if not isinstance(spec, dict):
            continue
        category = spec.get("categories")
        if not isinstance(category, str) or not category or category == "possible_xp":
            continue
        if category not in order:
            order.append(category)
    return order

def qcolor_from_any(value, fallback: QtGui.QColor) -> QtGui.QColor:
    try:
        c = QtGui.QColor(str(value))
        return c if c.isValid() else QtGui.QColor(fallback)
    except:
        return QtGui.QColor(fallback)

def overlay_radius_from_spec(spec_radius) -> int:
    """
    Converts poiData.json radius into a stable on screen radius baseline.
    """
    try:
        r = float(spec_radius)
    except:
        r = 12.0
    px = int(round(r * 0.25))
    if px < 3: px = 3
    if px > 10: px = 10
    return px

def build_default_config():
    profiles = {}
    for m in MAPS:
        profiles[m] = {"rect_ratio_by_aspect": default_rect_ratio_by_aspect()}
    return {
        "version": CONFIG_VERSION,
        "profiles": profiles,
        "settings": {
            "enable_num_switch": True,
            "selected_map": MAPS[0],
            "visible_overlay": False,
            "master_on": True,
            "global_scale": 1.00,
            "minimize_to_tray": False,
            "keybinds": default_keybinds(),
            "types": {},
            "hidden": {"possible_xp": list(DEFAULT_HIDDEN_POSSIBLE_XP)},
        },
    }

def load_or_replace_config():
    """
    Option C
    If config.json missing OR version mismatch, replace with a fresh default config.
    """
    if not os.path.isfile(CONFIG_PATH):
        d = build_default_config()
        save_json(CONFIG_PATH, d)
        return d

    try:
        d = load_json(CONFIG_PATH)
    except:
        d = {}

    if not isinstance(d, dict) or d.get("version") != CONFIG_VERSION:
        d = build_default_config()
        save_json(CONFIG_PATH, d)
        return d

    return d

class KeyCaptureDialog(QtWidgets.QDialog):
    """
    Small capture dialog that polls GetAsyncKeyState and records one non modifier key press.
    Ctrl Alt Shift are captured and returned too.
    Esc cancels.
    """
    def __init__(self, action_name: str, p=None):
        super().__init__(p)
        self.setWindowTitle("设置快捷键")
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumWidth(420)
        self.setStyleSheet(UI_QSS)

        self.result_bind = None

        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(10)

        title = QtWidgets.QLabel("设置快捷键")
        title.setObjectName("dialogTitle")
        v.addWidget(title)

        self.action_label = QtWidgets.QLabel(action_name)
        self.action_label.setObjectName("tipTitle")
        v.addWidget(self.action_label)

        display = QtWidgets.QLabel("等待按键…")
        display.setObjectName("captureDisplay")
        display.setAlignment(QtCore.Qt.AlignCenter)
        display.setAccessibleName("正在等待新的快捷键")
        v.addWidget(display)

        lbl = QtWidgets.QLabel(
            "请按下新的按键。Ctrl / Alt / Shift 修饰键会被记录（仅“隐藏悬停点位”使用修饰键）。\n"
            "录制期间，面板的其他热键会暂停。按 Esc 取消。"
        )
        lbl.setObjectName("mutedLabel")
        lbl.setWordWrap(True)
        v.addWidget(lbl)

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Cancel)
        cancel_btn = buttons.button(QtWidgets.QDialogButtonBox.Cancel)
        if cancel_btn is not None:
            cancel_btn.setText("取消")
            cancel_btn.setAutoDefault(False)
            cancel_btn.clicked.connect(self.reject)
        v.addWidget(buttons)

        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(10)

        self._prev_down = set()

    def done(self, result):
        self._timer.stop()
        super().done(result)

    def _poll(self):
        if key(VK_ESC):
            self.reject()
            return

        mods = {"ctrl": key(VK_CONTROL), "alt": key(VK_MENU), "shift": key(VK_SHIFT)}

        down = set()
        for vk in range(1, 256):
            if key(vk):
                down.add(vk)

        new_down = [vk for vk in down if vk not in self._prev_down]
        self._prev_down = down

        for vk in new_down:
            if vk in (VK_CONTROL, VK_MENU, VK_SHIFT):
                continue
            self.result_bind = {"vk": int(vk), "ctrl": bool(mods["ctrl"]), "alt": bool(mods["alt"]), "shift": bool(mods["shift"])}
            self.accept()
            return

class SVPad(QtWidgets.QWidget):
    changed = QtCore.Signal(int, int)
    def __init__(self, p=None):
        super().__init__(p)
        self.setMinimumSize(180, 140)
        self.h = 255
        self.s = 255
        self.v = 255
        self.cross = QtCore.QPointF(0, 0)

    def setHue(self, h: int):
        self.h = max(0, min(359, int(h)))
        self.update()

    def setSV(self, sv: int, vv: int):
        self.s = max(0, min(255, int(sv)))
        self.v = max(0, min(255, int(vv)))
        self.cross = QtCore.QPointF(self.s / 255 * self.width(), (1 - self.v / 255) * self.height())
        self.update()

    def mousePressEvent(self, e):
        self._hit(e)

    def mouseMoveEvent(self, e):
        self._hit(e)

    def _hit(self, e):
        x = max(0, min(self.width(), e.position().x()))
        y = max(0, min(self.height(), e.position().y()))
        S = int(round(x / max(1, self.width()) * 255))
        V = int(round((1 - y / max(1, self.height())) * 255))
        if S != self.s or V != self.v:
            self.setSV(S, V)
            self.changed.emit(self.s, self.v)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        hc = QtGui.QColor()
        hc.setHsv(self.h, 255, 255)
        g = QtGui.QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QtGui.QColor(255, 255, 255))
        g.setColorAt(1, hc)
        p.fillRect(self.rect(), g)
        g2 = QtGui.QLinearGradient(0, 0, 0, self.height())
        g2.setColorAt(0, QtGui.QColor(0, 0, 0, 0))
        g2.setColorAt(1, QtGui.QColor(0, 0, 0, 255))
        p.fillRect(self.rect(), g2)
        p.setPen(QtGui.QPen(QtGui.QColor(240, 240, 240), 1))
        p.drawEllipse(self.cross, 5, 5)
        p.setPen(QtGui.QPen(QtGui.QColor(20, 20, 20), 1))
        p.drawEllipse(self.cross, 3, 3)

class AdvColorDlg(QtWidgets.QDialog):
    def __init__(self, start: QtGui.QColor, p=None):
        super().__init__(p)
        self.setWindowTitle("选择颜色")
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumWidth(420)
        self.setStyleSheet(UI_QSS)
        self.pad = SVPad(self)
        self.h = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.h.setRange(0, 359)
        self.h.setAccessibleName("色相")
        self.r = QtWidgets.QSpinBox()
        self.g = QtWidgets.QSpinBox()
        self.b = QtWidgets.QSpinBox()
        for sp in (self.r, self.g, self.b):
            sp.setRange(0, 255)
        self.hex = QtWidgets.QLineEdit()
        self.hex.setMaxLength(7)
        self.hex.setPlaceholderText("#RRGGBB")
        self.hex.setAccessibleName("十六进制颜色")
        self.prev = QtWidgets.QLabel()
        self.prev.setFixedSize(48, 48)
        self.prev.setAccessibleName("颜色预览")

        presets = [
            "#ffffff", "#000000", "#ff0000", "#00ff00", "#0000ff", "#ffff00", "#ff00ff", "#00ffff",
            "#ffa500", "#ffc107", "#795548", "#9e9e9e", "#607d8b", "#8bc34a", "#3f51b5", "#e91e63"
        ]
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(7)
        grid.setVerticalSpacing(7)
        for i, hx in enumerate(presets):
            b = QtWidgets.QPushButton()
            b.setFixedSize(26, 26)
            b.setToolTip(hx)
            b.setAccessibleName(f"预设颜色 {hx}")
            b.setStyleSheet(
                f"QPushButton{{background:{hx};border:1px solid #384149;border-radius:4px;padding:0;min-height:0;}}"
                "QPushButton:hover{border-color:#E2B585;}"
            )
            b.clicked.connect(lambda _, h=hx: self._set_hex(h))
            grid.addWidget(b, i // 8, i % 8)

        def row(lbl, spin):
            h = QtWidgets.QHBoxLayout()
            h.addWidget(QtWidgets.QLabel(lbl))
            h.addWidget(spin)
            return h

        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        v.setSpacing(9)
        title = QtWidgets.QLabel("选择颜色")
        title.setObjectName("dialogTitle")
        v.addWidget(title)
        v.addWidget(self.pad)
        hue_label = QtWidgets.QLabel("色相")
        hue_label.setObjectName("mutedLabel")
        v.addWidget(hue_label)
        v.addWidget(self.h)
        rgb = QtWidgets.QHBoxLayout()
        rgb.addLayout(row("红", self.r))
        rgb.addLayout(row("绿", self.g))
        rgb.addLayout(row("蓝", self.b))
        v.addLayout(rgb)
        hh = QtWidgets.QHBoxLayout()
        hex_label = QtWidgets.QLabel("十六进制")
        hex_label.setObjectName("mutedLabel")
        hh.addWidget(hex_label)
        hh.addWidget(self.hex, 1)
        hh.addStretch(1)
        hh.addWidget(self.prev)
        v.addLayout(hh)
        preset_label = QtWidgets.QLabel("预设颜色")
        preset_label.setObjectName("mutedLabel")
        v.addWidget(preset_label)
        v.addLayout(grid)
        bt = QtWidgets.QHBoxLayout()
        ok = QtWidgets.QPushButton("确定")
        ca = QtWidgets.QPushButton("取消")
        ok.setObjectName("primaryButton")
        ok.setDefault(True)
        ca.setAutoDefault(False)
        bt.addStretch(1)
        bt.addWidget(ok)
        bt.addWidget(ca)
        v.addLayout(bt)

        self.h.valueChanged.connect(self._h_changed)
        self.pad.changed.connect(self._sv_changed)
        self.r.valueChanged.connect(self._rgb_changed)
        self.g.valueChanged.connect(self._rgb_changed)
        self.b.valueChanged.connect(self._rgb_changed)
        self.hex.editingFinished.connect(self._hex_changed)
        ok.clicked.connect(self.accept)
        ca.clicked.connect(self.reject)

        self._lock = False
        self._from_color(start)

    def _preview(self, c: QtGui.QColor):
        self.prev.setStyleSheet(
            f"background: rgb({c.red()},{c.green()},{c.blue()}); "
            "border:1px solid #384149; border-radius:6px;"
        )

    def _set_hex(self, hx: str):
        c = QtGui.QColor(hx if hx.startswith("#") else "#" + hx)
        if c.isValid():
            self._from_color(c)

    def _hex_changed(self):
        self._set_hex(self.hex.text().strip())

    def _h_changed(self, h: int):
        if self._lock:
            return
        self._lock = True
        self.pad.setHue(h)
        self._sync_rgb_hex(self.selectedColor())
        self._lock = False

    def _sv_changed(self, S: int, V: int):
        if self._lock:
            return
        self._lock = True
        c = QtGui.QColor()
        c.setHsv(self.h.value(), S, V)
        self._sync_rgb_hex(c)
        self._lock = False

    def _rgb_changed(self, _=None):
        if self._lock:
            return
        self._lock = True
        c = QtGui.QColor(self.r.value(), self.g.value(), self.b.value())
        h, S, V, _a = c.getHsv()
        h = max(0, h)
        self.h.setValue(h)
        self.pad.setHue(h)
        self.pad.setSV(S, V)
        self._sync_hex_only(c)
        self._lock = False

    def _sync_rgb_hex(self, c: QtGui.QColor):
        self._preview(c)
        self.hex.setText("#{0:02x}{1:02x}{2:02x}".format(c.red(), c.green(), c.blue()))
        self.r.setValue(c.red())
        self.g.setValue(c.green())
        self.b.setValue(c.blue())

    def _sync_hex_only(self, c: QtGui.QColor):
        self._preview(c)
        self.hex.setText("#{0:02x}{1:02x}{2:02x}".format(c.red(), c.green(), c.blue()))

    def _from_color(self, c: QtGui.QColor):
        h, S, V, _a = c.getHsv()
        h = max(0, h)
        self._lock = True
        self.h.setValue(h)
        self.pad.setHue(h)
        self.pad.setSV(S, V)
        self._sync_rgb_hex(c)
        self._lock = False

    def selectedColor(self) -> QtGui.QColor:
        c = QtGui.QColor()
        c.setHsv(self.h.value(), self.pad.s, self.pad.v)
        return c

class ToggleSwitch(QtWidgets.QAbstractButton):
    """Small custom switch used for category visibility and tray setting."""
    def __init__(self, checked=False, p=None):
        super().__init__(p)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setFixedSize(36, 20)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setAttribute(QtCore.Qt.WA_Hover, True)
        self.toggled.connect(lambda _=False: self.update())

    def sizeHint(self):
        return QtCore.QSize(36, 20)

    def _on_hover(self, _e):
        self.update()

    enterEvent = _on_hover
    leaveEvent = _on_hover

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        on = self.isChecked()
        hovered = self.underMouse()
        if not self.isEnabled():
            track = QtGui.QColor("#252A30")
            knob = QtGui.QColor("#4F5C65")
        elif on:
            track = QtGui.QColor("#E44556" if hovered else C_ACCENT)
            knob = QtGui.QColor(C_BG)
        else:
            track = QtGui.QColor("#46535E" if hovered else C_BORDER)
            knob = QtGui.QColor(C_MUTED)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QtCore.QRectF(0, 0, self.width(), self.height()), 10, 10)
        kx = self.width() - 17 if on else 3
        p.setBrush(knob)
        p.drawEllipse(QtCore.QRectF(kx, 3, 14, 14))
        if self.hasFocus():
            p.setBrush(QtCore.Qt.NoBrush)
            p.setPen(QtGui.QPen(QtGui.QColor(C_SAND), 1.5))
            p.drawRoundedRect(QtCore.QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5), 9.25, 9.25)
        p.end()


class DotChip(QtWidgets.QPushButton):
    changed = QtCore.Signal(QtGui.QColor)

    def __init__(self, fill: QtGui.QColor, border=QtGui.QColor(85, 85, 85), p=None):
        super().__init__(p)
        self.fill = QtGui.QColor(fill)
        self.border = QtGui.QColor(border)
        self.setObjectName("colorChip")
        self.setFixedSize(32, 32)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setAttribute(QtCore.Qt.WA_Hover, True)
        self.setToolTip("点击修改颜色")
        self.clicked.connect(self.pick)

    def _on_hover(self, _e):
        self.update()

    enterEvent = _on_hover
    leaveEvent = _on_hover

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        c = QtCore.QPointF(self.width() / 2.0, self.height() / 2.0)
        if self.underMouse():
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor("#252A30"))
            p.drawEllipse(c, 15.5, 15.5)
        if self.hasFocus():
            p.setBrush(QtCore.Qt.NoBrush)
            p.setPen(QtGui.QPen(QtGui.QColor(C_SAND), 1.5))
            p.drawEllipse(c, 15.2, 15.2)
        p.setPen(QtGui.QPen(self.border, 1.6))
        p.setBrush(self.fill)
        p.drawEllipse(c, 8.5, 8.5)
        p.end()

    def setFill(self, c: QtGui.QColor):
        self.fill = QtGui.QColor(c)
        self.update()
        self.changed.emit(self.fill)

    def pick(self):
        d = AdvColorDlg(self.fill, self)
        if ICON:
            d.setWindowIcon(QtGui.QIcon(ICON))
        if d.exec() == QtWidgets.QDialog.Accepted:
            self.setFill(d.selectedColor())


class KeyCapRow(QtWidgets.QWidget):
    """Read-only keycap badges, used in shortcut rows and quick-start hints."""
    def __init__(self, keys=None, p=None):
        super().__init__(p)
        self._keys = []
        self._ascii_font = QtGui.QFont("Consolas")
        self._ascii_font.setPixelSize(11)
        self._cn_font = QtGui.QFont("Microsoft YaHei UI")
        self._cn_font.setPixelSize(11)
        self._plus_font = QtGui.QFont("Segoe UI")
        self._plus_font.setPixelSize(11)
        self.setFixedHeight(22)
        self.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
        self.setKeys(keys or [])

    def _font_for(self, text):
        return self._ascii_font if str(text).isascii() else self._cn_font

    def _measure(self, keys):
        total = 0.0
        for i, k in enumerate(keys):
            fm = QtGui.QFontMetricsF(self._font_for(k))
            total += fm.horizontalAdvance(str(k)) + 12.0
            if i < len(keys) - 1:
                total += 14.0
        return total

    def setKeys(self, keys):
        self._keys = [str(k) for k in (keys or []) if str(k)]
        self.setAccessibleName(" + ".join(self._keys) if self._keys else "未设置")
        self.setAccessibleDescription("快捷键")
        self.setToolTip(" + ".join(self._keys) if self._keys else "未设置快捷键")
        self.updateGeometry()
        self.update()

    def keys(self):
        return list(self._keys)

    def sizeHint(self):
        if not self._keys:
            return QtCore.QSize(0, 22)
        return QtCore.QSize(int(math.ceil(self._measure(self._keys))), 22)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, _e):
        if not self._keys:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setRenderHint(QtGui.QPainter.TextAntialiasing)
        x = 0.0
        for i, k in enumerate(self._keys):
            fm = QtGui.QFontMetricsF(self._font_for(k))
            w = fm.horizontalAdvance(k) + 12.0
            rect = QtCore.QRectF(x, 1, w, 20)
            p.setPen(QtGui.QPen(QtGui.QColor(C_BORDER), 1))
            p.setBrush(QtGui.QColor(C_INPUT))
            p.drawRoundedRect(rect, 5, 5)
            p.setFont(self._font_for(k))
            p.setPen(QtGui.QColor(C_TEXT))
            p.drawText(rect, QtCore.Qt.AlignCenter, k)
            x += w
            if i < len(self._keys) - 1:
                p.setFont(self._plus_font)
                p.setPen(QtGui.QColor(C_MUTED))
                p.drawText(QtCore.QRectF(x, 0, 14, 22), QtCore.Qt.AlignCenter, "+")
                x += 14.0
        p.end()


class ClearMarksButton(QtWidgets.QPushButton):
    """Footer action: deep-red button with a live keycap for clear_round_marks."""
    def __init__(self, p=None):
        super().__init__(p)
        self._keys = ["F2"]
        self._text = "清空本局标记"
        self._ascii_font = QtGui.QFont("Consolas")
        self._ascii_font.setPixelSize(11)
        self._cn_font = QtGui.QFont("Microsoft YaHei UI")
        self._cn_font.setPixelSize(12)
        self._text_font = QtGui.QFont("Microsoft YaHei UI")
        self._text_font.setPixelSize(12)
        self.setFixedHeight(30)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setAttribute(QtCore.Qt.WA_Hover, True)
        self.setKeys(self._keys)
        self._update_accessible()

    def _on_hover(self, _e):
        self.update()

    enterEvent = _on_hover
    leaveEvent = _on_hover

    def _keycap_widths(self, keys):
        out = []
        for k in keys:
            fm = QtGui.QFontMetricsF(self._ascii_font if str(k).isascii() else self._cn_font)
            out.append(fm.horizontalAdvance(str(k)) + 10.0)
        return out

    def setKeys(self, keys):
        self._keys = [str(k) for k in (keys or []) if str(k)]
        widths = self._keycap_widths(self._keys)
        fm = QtGui.QFontMetricsF(self._text_font)
        key_total = sum(widths) + 5.0 * max(0, len(widths) - 1)
        width = 12 + fm.horizontalAdvance(self._text) + 10 + (key_total + 10 if widths else 0) + 10
        self.setMinimumWidth(int(math.ceil(width)))
        self.setAccessibleName(self._text + ("，快捷键 " + " + ".join(self._keys) if self._keys else ""))
        self.setAccessibleDescription("清空所有地图的本局标记")
        self.updateGeometry()
        self.update()

    def _update_accessible(self):
        self.setAccessibleName(self._text + ("，快捷键 " + " + ".join(self._keys) if self._keys else ""))

    def sizeHint(self):
        return QtCore.QSize(max(158, self.minimumWidth()), 30)

    def minimumSizeHint(self):
        return QtCore.QSize(max(158, self.minimumWidth()), 30)

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setRenderHint(QtGui.QPainter.TextAntialiasing)
        rect = QtCore.QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if self.isDown():
            fill = QtGui.QColor("#5C1315")
        elif self.underMouse():
            fill = QtGui.QColor("#92202A")
        else:
            fill = QtGui.QColor(C_DEEP_RED)
        border = QtGui.QColor(C_SAND) if self.hasFocus() else QtGui.QColor(C_ACCENT)
        p.setBrush(fill)
        p.setPen(QtGui.QPen(border, 1.5 if self.hasFocus() else 1))
        p.drawRoundedRect(rect, 8, 8)
        p.setFont(self._text_font)
        p.setPen(QtGui.QColor(C_TEXT))
        text_w = QtGui.QFontMetricsF(self._text_font).horizontalAdvance(self._text)
        p.drawText(QtCore.QRectF(12, 0, text_w + 2, self.height()), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self._text)
        if self._keys:
            widths = self._keycap_widths(self._keys)
            kx = self.width() - 10 - sum(widths) - 5 * (len(widths) - 1)
            for k, w in zip(self._keys, widths):
                kr = QtCore.QRectF(kx, 6, w, 18)
                p.setPen(QtGui.QPen(QtGui.QColor(C_ACCENT), 1))
                p.setBrush(QtGui.QColor(C_DARK_RED))
                p.drawRoundedRect(kr, 4, 4)
                p.setFont(self._ascii_font if k.isascii() else self._cn_font)
                p.setPen(QtGui.QColor(C_SAND))
                p.drawText(kr, QtCore.Qt.AlignCenter, k)
                kx += w + 5
        p.end()


class MarkerPreview(QtWidgets.QWidget):
    """Legend sample mirroring the overlay's round-mark states."""
    def __init__(self, state, p=None):
        super().__init__(p)
        self.state = state
        self.setFixedSize(44, 44)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = 10.0
        base_fill = QtGui.QColor("#CD853F")
        base_border = QtGui.QColor("#8B4513")
        c = QtCore.QPointF(cx, cy)
        if self.state == "visited":
            p.setPen(QtGui.QPen(QtGui.QColor("#373737"), 2))
            p.setBrush(QtGui.QColor("#7D7D7D"))
            p.drawEllipse(c, r, r)
            pen = QtGui.QPen(QtGui.QColor("#F5F5F5"), 2.8)
            pen.setCapStyle(QtCore.Qt.RoundCap)
            pen.setJoinStyle(QtCore.Qt.RoundJoin)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(cx - r * 0.45, cy + r * 0.02), QtCore.QPointF(cx - r * 0.10, cy + r * 0.35))
            p.drawLine(QtCore.QPointF(cx - r * 0.10, cy + r * 0.35), QtCore.QPointF(cx + r * 0.50, cy - r * 0.38))
        else:
            p.setPen(QtGui.QPen(base_border, 2))
            p.setBrush(base_fill)
            p.drawEllipse(c, r, r)
            if self.state == "key":
                p.setPen(QtGui.QPen(QtGui.QColor("#FFC83D"), 2))
                p.setBrush(QtCore.Qt.NoBrush)
                p.drawEllipse(c, r + 3, r + 3)
                star_outer = max(3.0, r * 0.75)
                star_inner = star_outer * 0.34
                star = QtGui.QPainterPath()
                for i in range(10):
                    rr = star_outer if i % 2 == 0 else star_inner
                    ang = -math.pi / 2.0 + i * math.pi / 5.0
                    pt = QtCore.QPointF(cx + math.cos(ang) * rr, cy + math.sin(ang) * rr)
                    if i == 0:
                        star.moveTo(pt)
                    else:
                        star.lineTo(pt)
                star.closeSubpath()
                p.setPen(QtGui.QPen(QtGui.QColor("#6B4E00"), 1))
                p.setBrush(QtGui.QColor("#FFD24A"))
                p.drawPath(star)
            elif self.state == "hover":
                p.setPen(QtGui.QPen(QtGui.QColor("#7FE7FF"), 2))
                p.setBrush(QtCore.Qt.NoBrush)
                p.drawEllipse(c, r + 5, r + 5)
        p.end()


class ChevronComboBox(QtWidgets.QComboBox):
    """QComboBox with an explicit painted chevron (consistent in Fusion/QSS)."""
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        pen = QtGui.QPen(QtGui.QColor(C_MUTED), 1.6)
        pen.setCapStyle(QtCore.Qt.RoundCap)
        pen.setJoinStyle(QtCore.Qt.RoundJoin)
        p.setPen(pen)
        cx = self.width() - 18
        cy = self.height() / 2.0
        p.drawLine(QtCore.QPointF(cx - 5, cy - 2), QtCore.QPointF(cx, cy + 3))
        p.drawLine(QtCore.QPointF(cx, cy + 3), QtCore.QPointF(cx + 5, cy - 2))
        p.end()


class MainTabBar(QtWidgets.QTabBar):
    """Three-section top navigation with a centered blood-red underline."""
    def __init__(self, p=None):
        super().__init__(p)
        self.setExpanding(True)
        self.setDrawBase(False)
        self.setUsesScrollButtons(False)

    def paintEvent(self, event):
        super().paintEvent(event)
        idx = self.currentIndex()
        if idx < 0:
            return
        r = self.tabRect(idx)
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        pen = QtGui.QPen(QtGui.QColor(C_ACCENT), 3)
        pen.setCapStyle(QtCore.Qt.RoundCap)
        p.setPen(pen)
        mid = r.center().x()
        y = self.height() - 2.5
        p.drawLine(QtCore.QPointF(mid - 35, y), QtCore.QPointF(mid + 35, y))
        p.end()


class Panel(QtWidgets.QWidget):
    mapSel = QtCore.Signal(str)
    tnums = QtCore.Signal(bool)
    resetColors = QtCore.Signal()
    typeToggled = QtCore.Signal(str, bool)
    typeColor = QtCore.Signal(str, QtGui.QColor)
    scaleChanged = QtCore.Signal(float)

    requestBindEdit = QtCore.Signal(str)
    resetConfig = QtCore.Signal()
    minimizeToTrayChanged = QtCore.Signal(bool)
    clearRoundMarks = QtCore.Signal()

    def __init__(self, type_order, type_specs, start_scale: float, help_text: str,
                 binds_label_map: dict, start_min_to_tray: bool, bind_keys=None, p=None):
        QtWidgets.QWidget.__init__(self, p, QtCore.Qt.Window | QtCore.Qt.WindowStaysOnTopHint)
        self.setObjectName("panelRoot")
        self.setWindowTitle("猎杀对决地图覆盖层（HuntOverlay）")
        self.setMinimumSize(480, 640)
        self.resize(520, 760)
        self.setStyleSheet(UI_QSS)
        self.setAccessibleName("HuntOverlay 控制面板")

        self.type_order = list(type_order)
        self.type_specs = type_specs
        self.binds_label_map = dict(binds_label_map)
        self.bind_keys = dict(bind_keys or {})
        self._help_text = help_text or ""
        self._start_scale = float(start_scale)
        self._start_min_to_tray = bool(start_min_to_tray)
        self.type_widgets = {}
        self.type_labels = {}
        self.kb_displays = {}
        self.kb_buttons = {}
        self.kb_rows = {}
        self.quick_displays = {}

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())
        root.addWidget(self._build_tabs())
        self.stack = QtWidgets.QStackedWidget()
        self.stack.setObjectName("stack")
        self.stack.addWidget(self._build_points_page())
        self.stack.addWidget(self._build_hotkeys_page())
        self.stack.addWidget(self._build_help_page())
        root.addWidget(self.stack, 1)
        root.addWidget(self._separator())
        root.addWidget(self._build_footer())

        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        self.tabs.setCurrentIndex(0)
        self.setAccessibleDescription(self._help_text)

    # ------------------------------------------------------------------ helpers
    def _separator(self):
        line = QtWidgets.QFrame()
        line.setObjectName("separator")
        line.setFrameShape(QtWidgets.QFrame.NoFrame)
        line.setFixedHeight(1)
        return line

    def _wrap_scroll(self, inner):
        scroll = QtWidgets.QScrollArea()
        scroll.setObjectName("pageScroll")
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        scroll.setWidget(inner)
        return scroll

    @staticmethod
    def _version_text():
        try:
            ps = PySide6.__version__
        except Exception:
            ps = "?"
        return f"HuntOverlay v{APP_VERSION} · Python {platform.python_version()} / PySide6 {ps}"

    # ------------------------------------------------------------------ header / tabs
    def _build_header(self):
        wrap = QtWidgets.QWidget()
        wrap.setObjectName("headerArea")
        v = QtWidgets.QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        header = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(20, 12, 20, 10)
        hl.setSpacing(12)
        self.header_icon = QtWidgets.QLabel()
        self.header_icon.setFixedSize(36, 36)
        self.header_icon.setAlignment(QtCore.Qt.AlignCenter)
        if ICON:
            pix = QtGui.QPixmap(ICON)
            if not pix.isNull():
                self.header_icon.setPixmap(pix.scaled(34, 34, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
                self.header_icon.setAccessibleName("HuntOverlay 图标")
        hl.addWidget(self.header_icon, 0, QtCore.Qt.AlignVCenter)
        tc = QtWidgets.QVBoxLayout()
        tc.setContentsMargins(0, 0, 0, 0)
        tc.setSpacing(1)
        title = QtWidgets.QLabel("HuntOverlay")
        title.setObjectName("titleLabel")
        subtitle = QtWidgets.QLabel("《猎杀对决》地图覆盖层")
        subtitle.setObjectName("subtitleLabel")
        tc.addWidget(title)
        tc.addWidget(subtitle)
        hl.addLayout(tc)
        hl.addStretch(1)
        v.addWidget(header)
        v.addWidget(self._separator())
        return wrap

    def _build_tabs(self):
        wrap = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.tabs = MainTabBar()
        self.tabs.setObjectName("mainTabs")
        self.tabs.setExpanding(True)
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(False)
        self.tabs.setElideMode(QtCore.Qt.ElideNone)
        self.tabs.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.tabs.setCursor(QtCore.Qt.PointingHandCursor)
        for label in ("点位显示", "快捷键", "帮助与设置"):
            self.tabs.addTab(label)
        self.tabs.setTabToolTip(0, "地图、点位大小与点位类别")
        self.tabs.setTabToolTip(1, "查看和修改快捷键")
        self.tabs.setTabToolTip(2, "快速上手、点位状态图例、托盘与配置目录")
        self.tabs.setFixedHeight(44)
        v.addWidget(self.tabs)
        v.addWidget(self._separator())
        return wrap

    # ------------------------------------------------------------------ page 1: points
    def _build_points_page(self):
        page = QtWidgets.QWidget()
        page.setObjectName("pageRoot")
        v = QtWidgets.QVBoxLayout(page)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(0)

        grid = QtWidgets.QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(9)
        grid.setVerticalSpacing(10)
        grid.setColumnMinimumWidth(0, 44)
        grid.setColumnStretch(1, 1)
        map_label = QtWidgets.QLabel("地图")
        map_label.setObjectName("mutedLabel")
        self.cmb = ChevronComboBox()
        self.cmb.setAccessibleName("地图")
        self.cmb.setMinimumHeight(34)
        for m in MAPS:
            self.cmb.addItem(map_cn(m), m)
        map_label.setBuddy(self.cmb)
        self.cmb.currentIndexChanged.connect(lambda i: self.mapSel.emit(self.cmb.itemData(i)))
        grid.addWidget(map_label, 0, 0, QtCore.Qt.AlignVCenter)
        grid.addWidget(self.cmb, 0, 1)

        size_label = QtWidgets.QLabel("点位大小")
        size_label.setObjectName("mutedLabel")
        controls = QtWidgets.QWidget()
        cl = QtWidgets.QHBoxLayout(controls)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self.btn_dec = QtWidgets.QPushButton("−")
        self.btn_dec.setObjectName("stepperButton")
        self.btn_dec.setFixedSize(30, 28)
        self.btn_dec.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_dec.setAccessibleName("缩小点位")
        self.btn_dec.setToolTip("缩小点位（−0.05）")
        self.scale_box = QtWidgets.QDoubleSpinBox()
        self.scale_box.setRange(0.10, 5.00)
        self.scale_box.setDecimals(2)
        self.scale_box.setSingleStep(0.05)
        self.scale_box.setValue(self._start_scale)
        self.scale_box.setAlignment(QtCore.Qt.AlignCenter)
        self.scale_box.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        self.scale_box.setFixedWidth(76)
        self.scale_box.setMinimumHeight(28)
        self.scale_box.setAccessibleName("点位大小（全局缩放）")
        self.scale_box.setToolTip("全局缩放范围 0.10–5.00，步进 0.05")
        sf = QtGui.QFont("Consolas")
        sf.setPixelSize(13)
        self.scale_box.setFont(sf)
        self.btn_inc = QtWidgets.QPushButton("+")
        self.btn_inc.setObjectName("stepperButton")
        self.btn_inc.setFixedSize(30, 28)
        self.btn_inc.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_inc.setAccessibleName("放大点位")
        self.btn_inc.setToolTip("放大点位（+0.05）")
        size_hint = QtWidgets.QLabel("全局缩放")
        size_hint.setObjectName("dimLabel")
        cl.addWidget(self.btn_dec)
        cl.addWidget(self.scale_box)
        cl.addWidget(self.btn_inc)
        cl.addSpacing(4)
        cl.addWidget(size_hint)
        cl.addStretch(1)
        size_label.setBuddy(self.scale_box)
        grid.addWidget(size_label, 1, 0, QtCore.Qt.AlignVCenter)
        grid.addWidget(controls, 1, 1)
        self.btn_dec.clicked.connect(self._dec_scale)
        self.btn_inc.clicked.connect(self._inc_scale)
        self.scale_box.valueChanged.connect(lambda x: self.scaleChanged.emit(float(x)))
        v.addLayout(grid)
        v.addSpacing(16)

        header = QtWidgets.QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        title = QtWidgets.QLabel("点位类别")
        title.setObjectName("sectionTitle")
        self.lbl_category_count = QtWidgets.QLabel(f"{len(self.type_order)} 类")
        self.lbl_category_count.setObjectName("sectionCount")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.lbl_category_count)
        v.addLayout(header)
        v.addSpacing(8)

        card = QtWidgets.QFrame()
        card.setObjectName("categoryCard")
        card.setFrameShape(QtWidgets.QFrame.NoFrame)
        cv = QtWidgets.QVBoxLayout(card)
        cv.setContentsMargins(1, 1, 1, 1)
        cv.setSpacing(0)
        scroll = QtWidgets.QScrollArea()
        scroll.setObjectName("categoryScroll")
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        content = QtWidgets.QWidget()
        content.setObjectName("categoryList")
        clist = QtWidgets.QVBoxLayout(content)
        clist.setContentsMargins(0, 0, 0, 0)
        clist.setSpacing(0)
        for idx, tkey in enumerate(self.type_order):
            spec = self.type_specs[tkey]
            row = QtWidgets.QWidget()
            row.setFixedHeight(36)
            rl = QtWidgets.QHBoxLayout(row)
            rl.setContentsMargins(14, 0, 12, 0)
            rl.setSpacing(12)
            toggle = ToggleSwitch(False)
            toggle.setAccessibleName(f"{spec['label']} 开关")
            toggle.setAccessibleDescription("打开或关闭此点位类别")
            chip = DotChip(spec["default_fill"], spec["border"])
            chip.setAccessibleName(f"{spec['label']} 颜色")
            chip.setToolTip("点击修改颜色")
            label = QtWidgets.QLabel(spec["label"])
            label.setObjectName("categoryLabel")
            label.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
            rl.addWidget(toggle, 0, QtCore.Qt.AlignVCenter)
            rl.addWidget(chip, 0, QtCore.Qt.AlignVCenter)
            rl.addWidget(label, 1, QtCore.Qt.AlignVCenter)
            clist.addWidget(row)
            self.type_widgets[tkey] = (toggle, chip)
            self.type_labels[tkey] = label
            toggle.toggled.connect(lambda val, k=tkey: self._type_toggled(k, val))
            chip.changed.connect(lambda col, k=tkey: self.typeColor.emit(k, col))
            if idx < len(self.type_order) - 1:
                sep_row = QtWidgets.QWidget()
                spl = QtWidgets.QHBoxLayout(sep_row)
                spl.setContentsMargins(14, 0, 12, 0)
                spl.setSpacing(0)
                spl.addWidget(self._separator())
                clist.addWidget(sep_row)
        clist.addStretch(1)
        scroll.setWidget(content)
        cv.addWidget(scroll)
        v.addWidget(card, 1)
        return page

    def _type_toggled(self, tkey: str, val: bool):
        self._style_type_label(tkey, bool(val))
        self.typeToggled.emit(tkey, bool(val))

    def _style_type_label(self, tkey: str, enabled: bool):
        label = self.type_labels.get(tkey)
        if label is not None:
            label.setStyleSheet(f"color: {C_TEXT if enabled else C_MUTED};")

    # ------------------------------------------------------------------ page 2: shortcuts
    def _build_hotkeys_page(self):
        content = QtWidgets.QWidget()
        content.setObjectName("pageRoot")
        v = QtWidgets.QVBoxLayout(content)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(12)
        card = QtWidgets.QFrame()
        card.setObjectName("card")
        card.setFrameShape(QtWidgets.QFrame.NoFrame)
        cv = QtWidgets.QVBoxLayout(card)
        cv.setContentsMargins(16, 10, 16, 12)
        cv.setSpacing(0)

        def add_group(title):
            row = QtWidgets.QWidget()
            row.setFixedHeight(24)
            h = QtWidgets.QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)
            lab = QtWidgets.QLabel(title)
            lab.setObjectName("groupHeading")
            h.addWidget(lab)
            line = self._separator()
            line.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            h.addWidget(line, 1)
            cv.addWidget(row)

        def add_row(action, label_text, keys=None, editable=True, fixed_text=None):
            row = QtWidgets.QWidget()
            row.setFixedHeight(32)
            h = QtWidgets.QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(8)
            lab = QtWidgets.QLabel(label_text)
            lab.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
            h.addWidget(lab, 1, QtCore.Qt.AlignVCenter)
            if keys is not None:
                disp = KeyCapRow(keys)
                h.addWidget(disp, 0, QtCore.Qt.AlignVCenter)
                if action:
                    self.kb_displays[action] = disp
            if editable and action:
                btn = QtWidgets.QPushButton("修改")
                btn.setObjectName("smallButton")
                btn.setFixedSize(44, 26)
                btn.setCursor(QtCore.Qt.PointingHandCursor)
                btn.setAccessibleName(f"修改 {label_text} 快捷键")
                btn.setToolTip(f"修改「{label_text}」的快捷键")
                btn.clicked.connect(lambda _=False, a=action: self.requestBindEdit.emit(a))
                h.addWidget(btn, 0, QtCore.Qt.AlignVCenter)
                self.kb_buttons[action] = btn
                self.kb_rows[action] = btn
            elif fixed_text:
                fixed = QtWidgets.QLabel(fixed_text)
                fixed.setObjectName("dimLabel")
                h.addWidget(fixed, 0, QtCore.Qt.AlignVCenter)
            cv.addWidget(row)

        add_group("显示控制")
        for action in ("toggle_master", "toggle_overlay", "hide_overlay"):
            add_row(action, self.binds_label_map.get(action, action), self.bind_keys.get(action, []))

        add_group("地图切换")
        toggle_row = QtWidgets.QWidget()
        toggle_row.setFixedHeight(32)
        th = QtWidgets.QHBoxLayout(toggle_row)
        th.setContentsMargins(0, 0, 0, 0)
        th.setSpacing(8)
        togg_lab = QtWidgets.QLabel("启用数字键 1-4 切换地图")
        th.addWidget(togg_lab, 1, QtCore.Qt.AlignVCenter)
        self.chk_nums = ToggleSwitch(False)
        self.chk_nums.setAccessibleName("启用数字键 1-4 切换地图")
        self.chk_nums.setAccessibleDescription("打开或关闭用数字键切换地图")
        th.addWidget(self.chk_nums, 0, QtCore.Qt.AlignVCenter)
        cv.addWidget(toggle_row)
        self.chk_nums.toggled.connect(self.tnums)
        for i, m in enumerate(MAPS, start=1):
            action = f"map_{i}"
            add_row(action, f"地图 {i} · {map_cn(m)}", self.bind_keys.get(action, []))

        add_group("点位操作")
        for action in ("hide_hovered", "clear_round_marks"):
            add_row(action, self.binds_label_map.get(action, action), self.bind_keys.get(action, []))
        add_row(None, "鼠标左键 · 悬停点位循环标记", ["左键"], editable=False, fixed_text="固定")
        cv.addStretch(1)
        v.addWidget(card)

        tip = QtWidgets.QFrame()
        tip.setObjectName("tipCard")
        tv = QtWidgets.QVBoxLayout(tip)
        tv.setContentsMargins(14, 10, 14, 10)
        tv.setSpacing(3)
        tt = QtWidgets.QLabel("快捷键提示")
        tt.setObjectName("tipTitle")
        tv.addWidget(tt)
        td = QtWidgets.QLabel("点击“修改”后按下新按键；录制期间会暂停其他热键，Esc 取消。")
        td.setObjectName("tipText")
        td.setWordWrap(True)
        tv.addWidget(td)
        v.addWidget(tip)
        v.addStretch(1)
        return self._wrap_scroll(content)

    # ------------------------------------------------------------------ page 3: help & settings
    def _build_help_page(self):
        content = QtWidgets.QWidget()
        content.setObjectName("pageRoot")
        v = QtWidgets.QVBoxLayout(content)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(10)

        def add_section(text):
            lbl = QtWidgets.QLabel(text)
            lbl.setObjectName("sectionTitle")
            v.addWidget(lbl)

        add_section("快速上手")
        quick = QtWidgets.QFrame()
        quick.setObjectName("card")
        quick.setFrameShape(QtWidgets.QFrame.NoFrame)
        qv = QtWidgets.QVBoxLayout(quick)
        qv.setContentsMargins(14, 10, 14, 10)
        qv.setSpacing(7)

        def add_quick(action, text, tokens):
            row = QtWidgets.QWidget()
            h = QtWidgets.QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(12)
            cell = QtWidgets.QWidget()
            cell.setMinimumWidth(60)
            cl = QtWidgets.QHBoxLayout(cell)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setSpacing(0)
            disp = KeyCapRow(tokens)
            cl.addWidget(disp, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
            cl.addStretch(1)
            h.addWidget(cell, 0, QtCore.Qt.AlignVCenter)
            lab = QtWidgets.QLabel(text)
            lab.setObjectName("quickText")
            lab.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
            lab.setWordWrap(True)
            h.addWidget(lab, 1, QtCore.Qt.AlignVCenter)
            qv.addWidget(row)
            if action:
                self.quick_displays[action] = disp

        add_quick("toggle_overlay", "显示或隐藏覆盖层", self.bind_keys.get("toggle_overlay", []))
        add_quick(None, "悬停点位：未标记 → 已去过 → 关键资源 → 未标记", ["左键"])
        add_quick("clear_round_marks", "清空本局标记（所有地图）", self.bind_keys.get("clear_round_marks", []))
        v.addWidget(quick)

        add_section("点位状态")
        legend = QtWidgets.QFrame()
        legend.setObjectName("card")
        legend.setFrameShape(QtWidgets.QFrame.NoFrame)
        lv = QtWidgets.QVBoxLayout(legend)
        lv.setContentsMargins(0, 0, 0, 0)
        gl = QtWidgets.QGridLayout()
        gl.setContentsMargins(14, 8, 14, 8)
        gl.setHorizontalSpacing(4)
        gl.setVerticalSpacing(3)
        for i, (state, label_text, description) in enumerate([
            ("normal", "未标记", "正常显示的点位"),
            ("visited", "已去过", "灰点加白色对勾"),
            ("key", "关键资源", "金色外环与星标"),
            ("hover", "悬停高亮", "青色外圈"),
        ]):
            marker = MarkerPreview(state)
            marker.setAccessibleName(description)
            marker.setToolTip(description)
            gl.addWidget(marker, 0, i, QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter)
            lab = QtWidgets.QLabel(label_text)
            lab.setObjectName("mutedLabel")
            gl.addWidget(lab, 1, i, QtCore.Qt.AlignHCenter)
            gl.setColumnStretch(i, 1)
        lv.addLayout(gl)
        v.addWidget(legend)

        add_section("面板与重置")
        settings = QtWidgets.QFrame()
        settings.setObjectName("card")
        settings.setFrameShape(QtWidgets.QFrame.NoFrame)
        sv = QtWidgets.QVBoxLayout(settings)
        sv.setContentsMargins(14, 12, 14, 12)
        sv.setSpacing(8)
        tray_row = QtWidgets.QHBoxLayout()
        tray_row.setContentsMargins(0, 0, 0, 0)
        tray_lab = QtWidgets.QLabel("最小化到系统托盘")
        tray_row.addWidget(tray_lab, 1, QtCore.Qt.AlignVCenter)
        self.chk_tray = ToggleSwitch(self._start_min_to_tray)
        self.chk_tray.setAccessibleName("最小化到系统托盘")
        self.chk_tray.setAccessibleDescription("最小化后隐藏到系统托盘，可从托盘菜单恢复面板")
        tray_row.addWidget(self.chk_tray, 0, QtCore.Qt.AlignVCenter)
        sv.addLayout(tray_row)
        self.chk_tray.toggled.connect(lambda b: self.minimizeToTrayChanged.emit(bool(b)))
        sv.addWidget(self._separator())

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(10)
        self.btn_def_colors = QtWidgets.QPushButton("恢复默认颜色")
        self.btn_def_colors.setMinimumHeight(34)
        self.btn_def_colors.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.btn_def_colors.setToolTip("只恢复各类别的默认颜色，不改变开关状态")
        self.btn_def_colors.setAccessibleName("恢复默认颜色")
        self.btn_def_colors.clicked.connect(self.resetColors)
        self.btn_reset_cfg = QtWidgets.QPushButton("恢复默认配置")
        self.btn_reset_cfg.setObjectName("dangerButton")
        self.btn_reset_cfg.setMinimumHeight(34)
        self.btn_reset_cfg.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.btn_reset_cfg.setToolTip("重置全部设置，需要二次确认")
        self.btn_reset_cfg.setAccessibleName("恢复默认配置")
        self.btn_reset_cfg.clicked.connect(self.resetConfig)
        btn_row.addWidget(self.btn_def_colors, 1)
        btn_row.addWidget(self.btn_reset_cfg, 1)
        sv.addLayout(btn_row)
        note = QtWidgets.QLabel("恢复默认配置会重置所有设置，需要二次确认。")
        note.setObjectName("dangerNote")
        note.setWordWrap(True)
        sv.addWidget(note)
        v.addWidget(settings)

        add_section("关于与路径")
        about = QtWidgets.QFrame()
        about.setObjectName("card")
        about.setFrameShape(QtWidgets.QFrame.NoFrame)
        av = QtWidgets.QVBoxLayout(about)
        av.setContentsMargins(14, 10, 14, 10)
        av.setSpacing(6)
        dir_label = QtWidgets.QLabel("配置目录")
        dir_label.setObjectName("dimLabel")
        av.addWidget(dir_label)
        prow = QtWidgets.QHBoxLayout()
        prow.setContentsMargins(0, 0, 0, 0)
        prow.setSpacing(8)
        self.path_field = QtWidgets.QLineEdit(r"%LOCALAPPDATA%\HuntOverlay")
        self.path_field.setReadOnly(True)
        self.path_field.setObjectName("pathField")
        self.path_field.setAccessibleName("配置目录路径")
        self.path_field.setToolTip(udir())
        f = QtGui.QFont("Consolas")
        f.setPixelSize(12)
        self.path_field.setFont(f)
        prow.addWidget(self.path_field, 1)
        self.btn_open_dir = QtWidgets.QPushButton("打开")
        self.btn_open_dir.setObjectName("openButton")
        self.btn_open_dir.setFixedHeight(30)
        self.btn_open_dir.setMinimumWidth(54)
        self.btn_open_dir.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_open_dir.setAccessibleName("打开配置目录")
        self.btn_open_dir.setToolTip(f"打开 {udir()}")
        self.btn_open_dir.clicked.connect(self._open_config_dir)
        prow.addWidget(self.btn_open_dir, 0)
        av.addLayout(prow)
        self.lbl_version = QtWidgets.QLabel(self._version_text())
        self.lbl_version.setObjectName("versionLabel")
        self.lbl_version.setWordWrap(True)
        av.addWidget(self.lbl_version)
        v.addWidget(about)
        v.addStretch(1)
        return self._wrap_scroll(content)

    def _open_config_dir(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(udir()))

    # ------------------------------------------------------------------ footer
    def _build_footer(self):
        footer = QtWidgets.QFrame()
        footer.setObjectName("footerBar")
        footer.setFrameShape(QtWidgets.QFrame.NoFrame)
        footer.setMinimumHeight(48)
        h = QtWidgets.QHBoxLayout(footer)
        h.setContentsMargins(20, 8, 14, 8)
        h.setSpacing(12)
        self.lbl_marks = QtWidgets.QLabel("")
        self.lbl_marks.setTextFormat(QtCore.Qt.RichText)
        self.lbl_marks.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.lbl_marks.setAccessibleName("当前地图与标记统计")
        h.addWidget(self.lbl_marks, 1, QtCore.Qt.AlignVCenter)
        self.btn_clear_marks = ClearMarksButton()
        self.btn_clear_marks.clicked.connect(self.clearRoundMarks)
        h.addWidget(self.btn_clear_marks, 0, QtCore.Qt.AlignVCenter)
        return footer

    # ------------------------------------------------------------------ public methods
    def _dec_scale(self):
        self.scale_box.setValue(max(self.scale_box.minimum(), self.scale_box.value() - 0.05))

    def _inc_scale(self):
        self.scale_box.setValue(min(self.scale_box.maximum(), self.scale_box.value() + 0.05))

    def setTypeState(self, tkey: str, enabled: bool, fill_color: QtGui.QColor):
        toggle, chip = self.type_widgets[tkey]
        toggle.blockSignals(True)
        chip.blockSignals(True)
        toggle.setChecked(bool(enabled))
        chip.setFill(fill_color)
        toggle.blockSignals(False)
        chip.blockSignals(False)
        self._style_type_label(tkey, bool(enabled))

    def setMap(self, name: str):
        i = self.cmb.findData(name)
        if i >= 0:
            self.cmb.blockSignals(True)
            self.cmb.setCurrentIndex(i)
            self.cmb.blockSignals(False)

    def setBindKeys(self, keys_by_action: dict):
        for action, disp in self.kb_displays.items():
            disp.setKeys(keys_by_action.get(action, []))
        for action, disp in self.quick_displays.items():
            disp.setKeys(keys_by_action.get(action, []))
        self.btn_clear_marks.setKeys(keys_by_action.get("clear_round_marks", []))

    def setHelpText(self, txt: str):
        self._help_text = txt
        self.setAccessibleDescription(txt)

    def setMarkSummary(self, visited: int, important: int, clear_keys):
        if isinstance(clear_keys, str):
            clear_keys = [p.strip() for p in clear_keys.split("+") if p.strip()]
        self.btn_clear_marks.setKeys(clear_keys or [])
        map_text = self.cmb.currentText()
        self.lbl_marks.setText(
            f'<span style="color:{C_TEXT}">{map_text}</span>'
            f'<span style="color:{C_MUTED}"> · 已去过 {visited} · </span>'
            f'<span style="color:{C_SAND}">关键资源 {important}</span>'
        )
        self.lbl_marks.setAccessibleName(f"当前地图：{map_text}，已去过 {visited}，关键资源 {important}")


class Overlay(QtWidgets.QWidget):
    def __init__(self):
        super().__init__(None, QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint | QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setMouseTracking(False)

        if ICON:
            QtWidgets.QApplication.instance().setWindowIcon(QtGui.QIcon(ICON))
            self.setWindowIcon(QtGui.QIcon(ICON))

        if not os.path.isfile(DATA_PATH):
            raise RuntimeError(f"Missing data.json in {udir()}")
        if not os.path.isfile(STYLE_PATH):
            raise RuntimeError(f"Missing poiData.json in {udir()}")

        self.game_data = load_json(DATA_PATH)
        self.fmt = detect_data_format(self.game_data)
        if self.fmt == "unknown":
            raise RuntimeError("Unrecognized data.json format")

        self.poi_style = load_json(STYLE_PATH)

        # Normal categories are discovered from poiData.json in file order.
        # possible_xp remains a special computed category and is always first.
        self.type_order = ["possible_xp"] + category_order_from_style(self.poi_style)

        self.type_specs = self._build_type_specs()

        W, H = screenWH()
        self.aspect = detect_aspect_label(W, H)

        self.data = load_or_replace_config()
        self._load_state_from_config(self.data)
        self._load_round_marks()

        # Build the panel window.
        binds_label_map = {
            "toggle_master": "总开关",
            "toggle_overlay": "显示 / 隐藏覆盖层",
            "hide_overlay": "隐藏覆盖层",
            "map_1": "地图 1 · 静水河口",
            "map_2": "地图 2 · 劳森三角洲",
            "map_3": "地图 3 · 德萨莱",
            "map_4": "地图 4 · 玛门峡谷",
            "hide_hovered": "隐藏悬停点位",
            "clear_round_marks": "清空本局标记",
        }
        self.binds_label_map = binds_label_map
        help_text = self._build_help_text()
        self.panel = Panel(
            self.type_order, self.type_specs, self.global_scale, help_text,
            binds_label_map, self.minimize_to_tray, bind_keys=self._all_bind_tokens(),
        )
        if ICON:
            self.panel.setWindowIcon(QtGui.QIcon(ICON))

        # Wire GUI events.
        self.panel.tnums.connect(self._set_num_switch)
        self.panel.mapSel.connect(self.switch)
        self.panel.resetColors.connect(self._reset_colors)
        self.panel.typeToggled.connect(self._type_toggle)
        self.panel.typeColor.connect(self._type_color)
        self.panel.scaleChanged.connect(self._scale_changed)
        self.panel.requestBindEdit.connect(self._edit_keybind)
        self.panel.resetConfig.connect(self._reset_config_to_defaults)
        self.panel.minimizeToTrayChanged.connect(self._set_minimize_to_tray)
        self.panel.clearRoundMarks.connect(self._clear_round_marks)

        # Seed GUI with current state.
        self.panel.chk_nums.setChecked(self.num_sw)
        self.panel.setMap(self.prof)
        for k in self.type_order:
            self.panel.setTypeState(k, self.types[k]["enabled"], rgb2q(self.types[k]["color"], self.type_specs[k]["default_fill"]))
        self._update_mark_summary()

        self._restore_panel_geometry()
        self.panel.show()
        self._clamp_panel_to_work_area()

        # System tray setup.
        self.tray = None
        self._ensure_tray()

        # Make overlay click through and topmost.
        click_through(int(self.winId()))
        if self.visible and self.master:
            self._show_overlay()
        else:
            self.hide()
        topmost(int(self.winId()))

        # Edge detection for hotkeys so they do not toggle repeatedly while held.
        self.p_toggle_master = False
        self.p_hide = False
        self.p_toggle_overlay = False
        self.p_hide_hovered = False
        self.p_clear_marks = False

        # Hover state is computed each tick when visible.
        self.hover = None
        self.hover_radius = 10
        self._lmb_prev_down = False
        self._lmb_pending = None

        # Cache computed point lists per map to avoid rebuilding every frame.
        self.cache = {}
        self._rebuild_all_caches()

        # Save once at the end to ensure config contains any missing keys we added.
        self._save()

        # Timer tick drives input polling and hover updates.
        self.t = QtCore.QTimer(self)
        self.t.timeout.connect(self._tick_safe)
        self.t.start(16)

        # Save panel geometry shortly after the user finishes moving/resizing it.
        self._geometry_save_timer = QtCore.QTimer(self)
        self._geometry_save_timer.setSingleShot(True)
        self._geometry_save_timer.setInterval(400)
        self._geometry_save_timer.timeout.connect(self._save)

        # Minimize-to-tray and geometry persistence listen to panel window events.
        self.panel.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if obj is self.panel:
            if ev.type() == QtCore.QEvent.WindowStateChange:
                if self.minimize_to_tray and self.panel.isMinimized():
                    self._hide_panel_to_tray()
                    return True
            elif ev.type() in (QtCore.QEvent.Move, QtCore.QEvent.Resize):
                timer = getattr(self, "_geometry_save_timer", None)
                if timer is not None and self.panel.isVisible():
                    timer.start()
            elif ev.type() == QtCore.QEvent.Close:
                self._save()
        return super().eventFilter(obj, ev)

    def _panel_geometry_dict(self):
        panel = getattr(self, "panel", None)
        if panel is None:
            return getattr(self, "panel_geometry", None)
        try:
            if panel.isMaximized() or panel.isMinimized() or panel.isFullScreen():
                g = panel.normalGeometry()
            else:
                g = panel.geometry()
            if g.width() > 0 and g.height() > 0:
                return {
                    "x": int(g.x()),
                    "y": int(g.y()),
                    "width": int(g.width()),
                    "height": int(g.height()),
                }
        except Exception:
            pass
        return getattr(self, "panel_geometry", None)

    def _restore_panel_geometry(self):
        """
        Restore the saved panel rectangle if its display still exists, clamped to
        that display's available work area. Missing/invalid rectangles use the
        primary display's top-left area with a 60px margin.
        """
        panel = getattr(self, "panel", None)
        if panel is None:
            return
        primary = QtGui.QGuiApplication.primaryScreen()
        screens = QtGui.QGuiApplication.screens()
        if primary is None or not screens:
            return

        saved = getattr(self, "panel_geometry", None)
        default_w, default_h = 520, 760
        min_w, min_h = 480, 640
        w, h = default_w, default_h
        x = y = None
        chosen = None
        if isinstance(saved, dict):
            try:
                w = int(saved.get("width", default_w))
                h = int(saved.get("height", default_h))
                x = int(saved.get("x", 0))
                y = int(saved.get("y", 0))
                w = max(min_w, w)
                h = max(min_h, h)
                center = QtCore.QPoint(x + w // 2, y + h // 2)
                for s in screens:
                    if s.geometry().contains(center):
                        chosen = s
                        break
                if chosen is None:
                    saved_rect = QtCore.QRect(x, y, w, h)
                    best_area = -1
                    for s in screens:
                        inter = s.availableGeometry().intersected(saved_rect)
                        area = inter.width() * inter.height() if inter.isValid() else 0
                        if area > best_area:
                            best_area = area
                            chosen = s
            except (TypeError, ValueError):
                x = y = None
                w, h = default_w, default_h
                chosen = None
        if chosen is None:
            chosen = primary
        avail = chosen.availableGeometry()
        w = min(max(w, min_w), max(min_w, avail.width()))
        h = min(max(h, min_h), max(min_h, avail.height()))
        if x is None or y is None:
            x = avail.x() + min(60, max(0, avail.width() - w))
            y = avail.y() + min(60, max(0, avail.height() - h))
        else:
            x = max(avail.left(), min(x, avail.right() - w + 1))
            y = max(avail.top(), min(y, avail.bottom() - h + 1))
        panel.resize(w, h)
        panel.move(x, y)
        self.panel_geometry = {
            "x": int(panel.x()),
            "y": int(panel.y()),
            "width": int(panel.width()),
            "height": int(panel.height()),
        }
        if panel.isVisible():
            self._clamp_panel_to_work_area()

    def _clamp_panel_to_work_area(self):
        """Keep the whole native window frame inside the current work area."""
        panel = getattr(self, "panel", None)
        if panel is None:
            return
        fg = panel.frameGeometry()
        chosen = None
        best_area = -1
        for s in QtGui.QGuiApplication.screens():
            inter = s.availableGeometry().intersected(fg)
            area = inter.width() * inter.height() if inter.isValid() else 0
            if area > best_area:
                best_area = area
                chosen = s
        if chosen is None:
            chosen = QtGui.QGuiApplication.primaryScreen()
        if chosen is None:
            return
        avail = chosen.availableGeometry()
        gg = panel.geometry()
        left = gg.left() - fg.left()
        top = gg.top() - fg.top()
        right = fg.right() - gg.right()
        bottom = fg.bottom() - gg.bottom()
        max_client_w = avail.width() - left - right
        max_client_h = avail.height() - top - bottom
        new_w = panel.width()
        new_h = panel.height()
        if max_client_w >= panel.minimumWidth() and new_w > max_client_w:
            new_w = max_client_w
        if max_client_h >= panel.minimumHeight() and new_h > max_client_h:
            new_h = max_client_h
        if new_w != panel.width() or new_h != panel.height():
            panel.resize(new_w, new_h)
            fg = panel.frameGeometry()
        dx = dy = 0
        if fg.left() < avail.left():
            dx = avail.left() - fg.left()
        elif fg.right() > avail.right():
            dx = avail.right() - fg.right()
        if fg.top() < avail.top():
            dy = avail.top() - fg.top()
        elif fg.bottom() > avail.bottom():
            dy = avail.bottom() - fg.bottom()
        if dx or dy:
            panel.move(panel.x() + dx, panel.y() + dy)
        self.panel_geometry = {
            "x": int(panel.x()),
            "y": int(panel.y()),
            "width": int(panel.width()),
            "height": int(panel.height()),
        }

    def _show_overlay(self):
        """Show the overlay fullscreen on the current primary display."""
        screen = QtGui.QGuiApplication.primaryScreen()
        if screen is None:
            self.show()
            return
        self.winId()
        handle = self.windowHandle()
        if handle is not None:
            handle.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.showFullScreen()
        handle = self.windowHandle()
        actual = handle.screen() if handle is not None else None
        if actual is not None and (actual.name() != screen.name() or actual.geometry() != screen.geometry()):
            handle.setScreen(screen)
            self.setGeometry(screen.geometry())
            self.showFullScreen()
        if self._marks_restored_notice_pending:
            self._marks_restored_notice_pending = False
            if self._has_round_marks():
                self._show_toast(
                    f"已恢复上次本局标记，按 {self._bind_label('clear_round_marks')} 清空",
                    4500,
                )

    def _ensure_tray(self):
        """
        Creates tray icon and menu once.
        Tray is only used when minimize_to_tray is enabled, but we keep it available.
        """
        if self.tray is not None:
            return

        self.tray = QtWidgets.QSystemTrayIcon(self)
        if ICON:
            self.tray.setIcon(QtGui.QIcon(ICON))
        else:
            self.tray.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_ComputerIcon))

        menu = QtWidgets.QMenu()
        act_restore = QtGui.QAction("显示面板", menu)
        act_quit = QtGui.QAction("退出", menu)
        menu.addAction(act_restore)
        menu.addSeparator()
        menu.addAction(act_quit)

        act_restore.triggered.connect(self._restore_panel_from_tray)
        act_quit.triggered.connect(QtWidgets.QApplication.quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason == QtWidgets.QSystemTrayIcon.Trigger:
            self._restore_panel_from_tray()

    def _hide_panel_to_tray(self):
        self._ensure_tray()
        self.panel.hide()
        self.panel.setWindowState(QtCore.Qt.WindowNoState)
        try:
            self.tray.showMessage("HuntOverlay", "面板已最小化到托盘", QtWidgets.QSystemTrayIcon.Information, 1500)
        except:
            pass

    def _restore_panel_from_tray(self):
        self.panel.showNormal()
        self.panel.raise_()
        self.panel.activateWindow()

    def _set_minimize_to_tray(self, v: bool):
        self.minimize_to_tray = bool(v)
        self._save()

    def _build_type_specs(self):
        specs = {}

        # possible_xp is a special union category.
        specs["possible_xp"] = {
            "label": CN_CATEGORY_LABELS["possible_xp"],
            "border": QtGui.QColor("#FFFFFF"),
            "default_fill": QtGui.QColor("#FFD34D"),
            "radius_px": 6,
        }

        for category in self.type_order:
            if category == "possible_xp":
                continue
            spec = find_style_by_category(self.poi_style, category) or {}
            label = CN_CATEGORY_LABELS.get(category, spec.get("label", category))
            border = qcolor_from_any(spec.get("borderColor", "#555555"), QtGui.QColor("#555555"))
            fill = qcolor_from_any(spec.get("fillColor", "#B4B4B4"), QtGui.QColor("#B4B4B4"))
            radius_px = overlay_radius_from_spec(spec.get("radius", 12))
            specs[category] = {"label": str(label), "border": border, "default_fill": fill, "radius_px": radius_px}

        return specs

    def _normalize_keybinds(self, binds: dict) -> dict:
        """
        Merges config keybinds with defaults and forces correct types.
        Unknown keys are ignored.
        """
        base = default_keybinds()
        merged = {k: dict(v) for k, v in base.items()}

        if isinstance(binds, dict):
            for k, v in binds.items():
                if k not in merged:
                    continue
                if not isinstance(v, dict):
                    continue
                for kk, vv in v.items():
                    merged[k][kk] = vv

        for k, v in merged.items():
            try:
                v["vk"] = int(v.get("vk", base[k]["vk"]))
            except:
                v["vk"] = int(base[k]["vk"])

            if k == "hide_hovered":
                v["ctrl"] = bool(v.get("ctrl", True))
                v["alt"] = bool(v.get("alt", True))
                v["shift"] = bool(v.get("shift", True))

        return merged

    def _load_state_from_config(self, d: dict):
        """
        Loads stateful runtime fields from the config dict.
        This is used at startup and after a full reset to default config.
        """
        st = d.get("settings", {}) if isinstance(d, dict) else {}
        if not isinstance(st, dict):
            st = {}

        self.num_sw = bool(st.get("enable_num_switch", True))
        sel = st.get("selected_map", MAPS[0])
        self.prof = sel if sel in MAPS else MAPS[0]
        self.visible = bool(st.get("visible_overlay", False))
        self.master = bool(st.get("master_on", True))

        self.global_scale = float(st.get("global_scale", 1.00))
        if self.global_scale < 0.10: self.global_scale = 0.10
        if self.global_scale > 5.00: self.global_scale = 5.00

        self.minimize_to_tray = bool(st.get("minimize_to_tray", False))

        self.binds = self._normalize_keybinds(st.get("keybinds", {}))

        # Optional additive setting: last normal panel rectangle. Older configs
        # simply have no key here and keep their old settings untouched.
        pg = st.get("panel_geometry")
        self.panel_geometry = None
        if isinstance(pg, dict):
            try:
                self.panel_geometry = {
                    "x": int(pg.get("x", 0)),
                    "y": int(pg.get("y", 0)),
                    "width": int(pg.get("width", 520)),
                    "height": int(pg.get("height", 760)),
                }
            except (TypeError, ValueError):
                self.panel_geometry = None

        # Per type settings.
        self.types = st.get("types", {})
        if not isinstance(self.types, dict):
            self.types = {}
        for k in self.type_order:
            if k not in self.types or not isinstance(self.types.get(k), dict):
                self.types[k] = {"enabled": True, "color": q2rgb(self.type_specs[k]["default_fill"])}
            if "enabled" not in self.types[k]:
                self.types[k]["enabled"] = True
            if "color" not in self.types[k]:
                self.types[k]["color"] = q2rgb(self.type_specs[k]["default_fill"])

        # Hidden lists.
        self.hidden = st.get("hidden", {})
        if not isinstance(self.hidden, dict):
            self.hidden = {}
        for k in self.type_order:
            if k not in self.hidden or not isinstance(self.hidden.get(k), list):
                self.hidden[k] = []

        # Ensure default hidden possible_xp entries exist.
        px = self.hidden.get("possible_xp", [])
        if not isinstance(px, list):
            px = []
        for s in DEFAULT_HIDDEN_POSSIBLE_XP:
            if s not in px:
                px.append(s)
        self.hidden["possible_xp"] = px

        self.hidden_sets = {k: set(self.hidden.get(k, [])) for k in self.type_order}

        # Apply aspect aware rect.
        self.rect = None
        self._apply_rect()

    def _bind_pressed(self, name: str) -> bool:
        b = self.binds.get(name, {})
        try:
            vk = int(b.get("vk", 0))
        except:
            return False
        if vk == 0:
            return False

        if name == "hide_hovered":
            need_ctrl = bool(b.get("ctrl", True))
            need_alt = bool(b.get("alt", True))
            need_shift = bool(b.get("shift", True))
            if need_ctrl and not key(VK_CONTROL): return False
            if need_alt and not key(VK_MENU): return False
            if need_shift and not key(VK_SHIFT): return False
            return key(vk)

        return key(vk)

    def _bind_label(self, name: str) -> str:
        return " + ".join(self._bind_tokens(name))

    def _bind_tokens(self, name: str) -> list:
        b = self.binds.get(name, {})
        try:
            vk = int(b.get("vk", 0))
        except Exception:
            vk = 0
        parts = []
        if name == "hide_hovered":
            if bool(b.get("ctrl", True)): parts.append("Ctrl")
            if bool(b.get("alt", True)): parts.append("Alt")
            if bool(b.get("shift", True)): parts.append("Shift")
        parts.append(vk_to_label(vk))
        return parts

    def _all_bind_tokens(self) -> dict:
        return {name: self._bind_tokens(name) for name in self.binds}

    def _binding_conflict(self, action: str, vk: int):
        """Return another action already using vk, or None."""
        for other in self.binds:
            if other == action:
                continue
            try:
                other_vk = int(self.binds[other].get("vk", 0))
            except Exception:
                continue
            if other_vk == int(vk):
                return other
        return None

    def _build_help_text(self) -> str:
        return (
            f"{self._bind_label('toggle_master'):12s} 覆盖层总开关 开 / 关\n"
            f"{self._bind_label('toggle_overlay'):12s} 显示或隐藏覆盖层\n"
            f"{self._bind_label('hide_overlay'):12s} 隐藏覆盖层\n"
            f"{vk_to_label(self.binds['map_1']['vk'])} {vk_to_label(self.binds['map_2']['vk'])} {vk_to_label(self.binds['map_3']['vk'])} {vk_to_label(self.binds['map_4']['vk'])}      切换地图（需启用数字键切换）\n"
            f"{self._bind_label('hide_hovered')}  隐藏鼠标悬停的点位（仅当前类别）\n"
            "鼠标左键      悬停点位循环标记（未标记 → 已去过 → 关键资源）\n"
            f"{self._bind_label('clear_round_marks'):12s} 清空本局标记\n"
            "\n"
            f"当前分辨率比例：{self.aspect}\n"
            f"应用版本：{APP_VERSION}\n"
            f"配置文件版本：{self.data.get('version','?')}\n"
            "配置文件存放位置：\n"
            "%LOCALAPPDATA%\\HuntOverlay\n"
        )

    def _save(self):
        st = self.data.setdefault("settings", {})
        self.data["version"] = CONFIG_VERSION

        st["enable_num_switch"] = self.num_sw
        st["selected_map"] = self.prof
        st["visible_overlay"] = self.visible
        st["master_on"] = self.master
        st["global_scale"] = float(self.global_scale)
        st["minimize_to_tray"] = bool(self.minimize_to_tray)

        st["types"] = self.types
        st["keybinds"] = self.binds

        # Persist hidden sets.
        st["hidden"] = {k: sorted(list(self.hidden_sets.get(k, set()))) for k in self.type_order}

        # Persist the normal (non-maximized/minimized) panel rectangle.
        geo = self._panel_geometry_dict()
        if isinstance(geo, dict):
            st["panel_geometry"] = geo

        save_json(CONFIG_PATH, self.data)

    def _load_round_marks(self):
        self.round_marks = {}
        self.toast_text = ""
        self.toast_until = 0.0
        try:
            if os.path.isfile(MARKS_PATH):
                doc = load_json(MARKS_PATH)
                maps = doc.get("maps", {}) if isinstance(doc, dict) else {}
                if isinstance(maps, dict):
                    for m in MAPS:
                        entries = maps.get(m)
                        if not isinstance(entries, dict):
                            continue
                        clean = {}
                        for k, v in entries.items():
                            if isinstance(k, str) and type(v) is int and v in (1, 2):
                                clean[k] = v
                        if clean:
                            self.round_marks[m] = clean
        except Exception:
            self.round_marks = {}
        self._marks_restored_notice_pending = self._has_round_marks()

    def _save_round_marks(self):
        doc = {
            "version": 1,
            "maps": {k: dict(v) for k, v in self.round_marks.items() if v},
        }
        tmp_path = MARKS_PATH + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, MARKS_PATH)
        except Exception:
            try:
                if os.path.isfile(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    def _has_round_marks(self):
        return any(bool(v) for v in self.round_marks.values())

    def _round_mark_key(self, pt):
        xi = int(round(float(pt.get("x", 0))))
        yi = int(round(float(pt.get("y", 0))))
        return f"{xi},{yi}"

    def _round_mark_state(self, pt):
        return self.round_marks.get(self.prof, {}).get(self._round_mark_key(pt), 0)

    def _round_mark_counts(self, map_name):
        marks = self.round_marks.get(map_name, {})
        return (
            sum(1 for v in marks.values() if v == 1),
            sum(1 for v in marks.values() if v == 2),
        )

    def _update_mark_summary(self):
        visited, important = self._round_mark_counts(self.prof)
        self.panel.setMarkSummary(visited, important, self._bind_tokens("clear_round_marks"))

    def _show_toast(self, text, duration_ms=3000):
        self.toast_text = str(text)
        self.toast_until = time.monotonic() + float(duration_ms) / 1000.0
        self.update()

    def _clear_round_marks(self):
        self.round_marks = {}
        self._marks_restored_notice_pending = False
        self._lmb_pending = None
        self._save_round_marks()
        self._update_mark_summary()
        self._show_toast("本局标记已清空", 2500)

    def _apply_rect(self):
        """
        Uses detected aspect label to select the correct ratio for the current map.
        """
        pm = self.data.get("profiles", {}).get(self.prof, {})
        rra = pm.get("rect_ratio_by_aspect", {})
        rr = rra.get(self.aspect, None)
        if not isinstance(rr, dict):
            rr = default_rect_ratio_by_aspect().get(self.aspect, default_rect_ratio_16_9())

        W, H = screenWH()
        self.rect = QtCore.QRect(
            int(rr["rx"] * W),
            int(rr["ry"] * H),
            max(1, int(rr["rw"] * W)),
            max(1, int(rr["rh"] * H))
        )

    def _set_num_switch(self, v: bool):
        self.num_sw = bool(v)
        self._save()

    def _type_toggle(self, tkey: str, enabled: bool):
        if tkey in self.types:
            self.types[tkey]["enabled"] = bool(enabled)
            self._save()
            self.update()

    def _type_color(self, tkey: str, color: QtGui.QColor):
        if tkey in self.types:
            self.types[tkey]["color"] = q2rgb(QtGui.QColor(color))
            self._save()
            self.update()

    def _scale_changed(self, scale: float):
        self.global_scale = float(scale)
        if self.global_scale < 0.10: self.global_scale = 0.10
        if self.global_scale > 5.00: self.global_scale = 5.00
        self._save()
        self.update()

    def _reset_colors(self):
        # Color-only reset: keep each category's enabled/disabled state intact.
        for k in self.type_order:
            self.types[k]["color"] = q2rgb(self.type_specs[k]["default_fill"])
            self.panel.setTypeState(k, bool(self.types[k].get("enabled", True)), self.type_specs[k]["default_fill"])
        self._save()
        self.update()

    def _reset_config_to_defaults(self):
        """
        Overwrites config.json with fresh defaults and reloads state immediately.
        This does not touch data.json or poiData.json.
        """
        msg = QtWidgets.QMessageBox(self.panel)
        msg.setIcon(QtWidgets.QMessageBox.Warning)
        msg.setWindowTitle("确认恢复默认配置")
        msg.setText("确定要恢复默认配置吗？")
        msg.setInformativeText(
            "将重置所有设置：类别开关与颜色、点位大小、地图区域、按键设置、"
            "隐藏点位、地图选择、数字键切换、最小化到托盘等。\n\n"
            "不会修改点位数据（data.json）和类别样式（poiData.json）。\n"
            "此操作无法撤销。"
        )
        btn_ok = msg.addButton("恢复默认", QtWidgets.QMessageBox.DestructiveRole)
        btn_cancel = msg.addButton("取消", QtWidgets.QMessageBox.RejectRole)
        msg.setDefaultButton(btn_cancel)
        msg.setEscapeButton(btn_cancel)
        msg.exec()
        if msg.clickedButton() != btn_ok:
            return

        fresh = build_default_config()
        save_json(CONFIG_PATH, fresh)

        self.data = load_or_replace_config()
        self._load_state_from_config(self.data)

        # Re apply map selection and rectangle because the selected map may have changed.
        self._apply_rect()

        # Push state back into GUI widgets.
        self.panel.chk_nums.setChecked(self.num_sw)
        self.panel.chk_tray.setChecked(self.minimize_to_tray)
        self.panel.scale_box.setValue(float(self.global_scale))
        self.panel.setMap(self.prof)

        for k in self.type_order:
            self.panel.setTypeState(k, self.types[k]["enabled"], rgb2q(self.types[k]["color"], self.type_specs[k]["default_fill"]))

        # Refresh shortcut displays and accessibility text because keybinds changed.
        self.panel.setBindKeys(self._all_bind_tokens())
        self.panel.setHelpText(self._build_help_text())
        self._update_mark_summary()
        self._restore_panel_geometry()

        # Apply overlay visibility state.
        if self.visible and self.master:
            self._show_overlay()
        else:
            self.hide()
        self._save()
        self.update()

    def switch(self, name: str):
        if name in MAPS and name != self.prof:
            self.prof = name
            self._apply_rect()
            self.panel.setMap(name)
            self._update_mark_summary()
            self._save()
            self.update()

    def _rebuild_all_caches(self):
        for m in MAPS:
            self.cache[m] = self._build_points_for_map(m)

    def _build_points_for_map(self, map_name: str):
        block = get_map_block(self.game_data, self.fmt, map_name)
        out = {k: [] for k in self.type_order}
        if not block:
            return out

        def build_for_category(cat: str):
            items = get_category_list(block, self.fmt, cat)
            pts = []
            for it in items:
                if not isinstance(it, dict):
                    continue
                c = it.get("c")
                if not c or len(c) < 2:
                    continue
                try:
                    x, y = float(c[0]), float(c[1])
                except:
                    continue
                u, v = rotate90cw_norm(x, y)
                pts.append({"u": u, "v": v, "x": x, "y": y, "raw": it, "src": cat})
            return pts

        for cat in self.type_order:
            if cat == "possible_xp":
                continue
            out[cat] = build_for_category(cat)

        union = []
        for src in ("towers", "big_towers", "armories"):
            union.extend(out.get(src, []))
        out["possible_xp"] = union

        return out

    def _hidden_key(self, tkey: str, pt: dict) -> str:
        """
        Stable hide id.
        For possible_xp we include src so hiding only affects possible_xp entries.
        For other categories use xi:yi.
        """
        xi = int(round(float(pt.get("x", 0))))
        yi = int(round(float(pt.get("y", 0))))
        if tkey == "possible_xp":
            src = str(pt.get("src", ""))
            return f"{src}:{xi}:{yi}"
        return f"{xi}:{yi}"

    def _is_hidden(self, tkey: str, pt: dict) -> bool:
        return self._hidden_key(tkey, pt) in self.hidden_sets.get(tkey, set())

    def _hide_hovered(self):
        if self.hover is None:
            return
        tkey = self.hover["type"]
        pt = self.hover["pt_ref"]
        hk = self._hidden_key(tkey, pt)
        self.hidden_sets.setdefault(tkey, set()).add(hk)
        self._save()
        self.hover = None
        self.update()

    def _round_mark_target(self):
        if self.hover is None:
            return None
        return self.hover.get("map", self.prof), self._round_mark_key(self.hover["pt_ref"])

    def _cycle_hovered_mark(self):
        target = self._round_mark_target()
        if target is None:
            return
        map_name, key = target
        marks = self.round_marks.setdefault(map_name, {})
        state = (int(marks.get(key, 0)) + 1) % 3
        if state:
            marks[key] = state
        else:
            marks.pop(key, None)
        if not marks:
            self.round_marks.pop(map_name, None)
        self._save_round_marks()
        self._update_mark_summary()
        self.update()

    def _mark_click_allowed(self):
        if not (self.master and self.visible and self.rect):
            return False
        if QtWidgets.QApplication.activeModalWidget() is not None:
            return False
        gp = QtGui.QCursor.pos()
        if self.panel.isActiveWindow():
            return False
        if self.panel.isVisible() and self.panel.frameGeometry().contains(gp):
            return False
        return True

    def _handle_mark_click(self):
        down = key(VK_LBUTTON)
        prev = self._lmb_prev_down
        if not (self.master and self.visible and self.rect):
            self._lmb_prev_down = down
            self._lmb_pending = None
            return
        if down and not prev:
            self._lmb_pending = None
            if self._mark_click_allowed():
                target = self._round_mark_target()
                if target is not None:
                    self._lmb_pending = (target, QtGui.QCursor.pos())
        elif (not down) and prev:
            pending = self._lmb_pending
            self._lmb_pending = None
            if pending is not None and self._mark_click_allowed():
                target, down_pos = pending
                now_pos = QtGui.QCursor.pos()
                dx = now_pos.x() - down_pos.x()
                dy = now_pos.y() - down_pos.y()
                if dx * dx + dy * dy <= 36 and self._round_mark_target() == target:
                    self._cycle_hovered_mark()
        self._lmb_prev_down = down

    def _update_hover(self):
        self.hover = None
        if not (self.master and self.visible and self.rect):
            return

        gp = QtGui.QCursor.pos()
        lp = self.mapFromGlobal(gp)
        mx, my = float(lp.x()), float(lp.y())

        pts_by_type = self.cache.get(self.prof, {})
        best = None
        best_d2 = float(self.hover_radius * self.hover_radius)

        for tkey in self.type_order:
            if not self.types.get(tkey, {}).get("enabled", True):
                continue

            for idx, pt in enumerate(pts_by_type.get(tkey, [])):
                if self._is_hidden(tkey, pt):
                    continue
                cx = self.rect.left() + pt["u"] * self.rect.width()
                cy = self.rect.top() + pt["v"] * self.rect.height()
                dx = mx - cx
                dy = my - cy
                d2 = dx * dx + dy * dy
                if d2 <= best_d2:
                    best_d2 = d2
                    best = {"map": self.prof, "type": tkey, "index": idx, "pt_ref": pt}

        self.hover = best

    def _tick_safe(self):
        try:
            self._tick()
        except Exception:
            print("Overlay tick crashed:\n" + traceback.format_exc(), flush=True)

    def _sync_hotkey_edges(self):
        """Adopt current key states as the last-seen edge states after a modal."""
        self.p_toggle_master = self._bind_pressed("toggle_master")
        self.p_hide = self._bind_pressed("hide_overlay")
        self.p_toggle_overlay = self._bind_pressed("toggle_overlay")
        self.p_hide_hovered = self._bind_pressed("hide_hovered")
        self.p_clear_marks = self._bind_pressed("clear_round_marks")
        self._lmb_prev_down = key(VK_LBUTTON)
        self._lmb_pending = None

    def _tick(self):
        # Key capture, color picker and confirmation dialogs pause app hotkeys.
        if QtWidgets.QApplication.activeModalWidget() is not None:
            self._sync_hotkey_edges()
            return

        nm = self._bind_pressed("toggle_master")
        if nm and not self.p_toggle_master:
            self.master = not self.master
            if not self.master and self.visible:
                self.visible = False
                self.hide()
            self._save()
        self.p_toggle_master = nm

        nh = self._bind_pressed("hide_overlay")
        if nh and not self.p_hide and self.visible:
            self.visible = False
            self.hide()
            self._save()
        self.p_hide = nh

        clear_now = self._bind_pressed("clear_round_marks")
        if clear_now and not self.p_clear_marks:
            self._clear_round_marks()
        self.p_clear_marks = clear_now

        if not self.master:
            self._lmb_prev_down = key(VK_LBUTTON)
            self._lmb_pending = None
            return

        nt = self._bind_pressed("toggle_overlay")
        if nt and not self.p_toggle_overlay:
            self.visible = not self.visible
            if self.visible:
                self._show_overlay()
                topmost(int(self.winId()))
            else:
                self.hide()
            self._save()
        self.p_toggle_overlay = nt

        # Map switching uses MAPS order. Since MAPS changed, 2 is Lawson and 3 is DeSalle.
        if self.visible and self.num_sw:
            if self._bind_pressed("map_1"): self.switch(MAPS[0])
            elif self._bind_pressed("map_2"): self.switch(MAPS[1])
            elif self._bind_pressed("map_3"): self.switch(MAPS[2])
            elif self._bind_pressed("map_4"): self.switch(MAPS[3])

        if self.visible:
            self._update_hover()
        self._handle_mark_click()

        hide_now = self._bind_pressed("hide_hovered")
        if hide_now and not self.p_hide_hovered:
            self._hide_hovered()
        self.p_hide_hovered = hide_now

        self.update()

    def _edit_keybind(self, action: str):
        """
        GUI initiated keybind edit.
        Captures next key press plus modifiers.
        Modifiers are only applied to hide_hovered by design.
        The main hotkey loop is paused automatically while the modal dialog is open.
        """
        d = KeyCaptureDialog(self.binds_label_map.get(action, action), self.panel)
        if ICON:
            d.setWindowIcon(QtGui.QIcon(ICON))

        accepted = d.exec() == QtWidgets.QDialog.Accepted
        self._sync_hotkey_edges()
        if not accepted:
            return

        b = d.result_bind
        if not isinstance(b, dict) or action not in self.binds:
            return

        new_vk = int(b.get("vk", self.binds[action]["vk"]))
        if new_vk == VK_LBUTTON:
            QtWidgets.QMessageBox.warning(
                self.panel, "快捷键冲突",
                "鼠标左键用于悬停点位的循环标记，不能设为快捷键。\n未修改，请重新设置。",
            )
            return

        conflict = self._binding_conflict(action, new_vk)
        if conflict is not None:
            QtWidgets.QMessageBox.warning(
                self.panel, "快捷键冲突",
                f"按键 {vk_to_label(new_vk)} 已用于“{self.binds_label_map.get(conflict, conflict)}”。\n"
                "未修改，请重新设置或先修改另一个动作。",
            )
            return

        self.binds[action]["vk"] = new_vk

        if action == "hide_hovered":
            self.binds[action]["ctrl"] = bool(b.get("ctrl", True))
            self.binds[action]["alt"] = bool(b.get("alt", True))
            self.binds[action]["shift"] = bool(b.get("shift", True))

        self._save()
        self.panel.setBindKeys(self._all_bind_tokens())
        self.panel.setHelpText(self._build_help_text())
        self._update_mark_summary()
        self._sync_hotkey_edges()

    def paintEvent(self, _):
        if not (self.master and self.visible and self.rect):
            return

        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)

        pts_by_type = self.cache.get(self.prof, {})

        for tkey in self.type_order:
            if not self.types.get(tkey, {}).get("enabled", True):
                continue

            fill = rgb2q(self.types[tkey].get("color"), self.type_specs[tkey]["default_fill"])
            border = self.type_specs[tkey]["border"]

            base_rpx = int(self.type_specs[tkey]["radius_px"])
            scaled = int(round(base_rpx * float(self.global_scale)))
            if scaled < 1: scaled = 1
            if scaled > 40: scaled = 40

            for pt in pts_by_type.get(tkey, []):
                if self._is_hidden(tkey, pt):
                    continue
                cx = self.rect.left() + pt["u"] * self.rect.width()
                cy = self.rect.top() + pt["v"] * self.rect.height()
                center = QtCore.QPointF(cx, cy)
                state = self._round_mark_state(pt)
                if state == 1:
                    p.setPen(QtGui.QPen(QtGui.QColor(55, 55, 55), 2))
                    p.setBrush(QtGui.QColor(125, 125, 125))
                    p.drawEllipse(center, scaled, scaled)
                    check_pen = QtGui.QPen(QtGui.QColor(245, 245, 245), max(1.5, scaled * 0.28))
                    check_pen.setCapStyle(QtCore.Qt.RoundCap)
                    check_pen.setJoinStyle(QtCore.Qt.RoundJoin)
                    p.setPen(check_pen)
                    p.setBrush(QtCore.Qt.NoBrush)
                    p.drawLine(
                        QtCore.QPointF(cx - scaled * 0.45, cy + scaled * 0.02),
                        QtCore.QPointF(cx - scaled * 0.10, cy + scaled * 0.35),
                    )
                    p.drawLine(
                        QtCore.QPointF(cx - scaled * 0.10, cy + scaled * 0.35),
                        QtCore.QPointF(cx + scaled * 0.50, cy - scaled * 0.38),
                    )
                else:
                    p.setPen(QtGui.QPen(border, 2))
                    p.setBrush(fill)
                    p.drawEllipse(center, scaled, scaled)
                    if state == 2:
                        ring_r = scaled + 3.0
                        p.setPen(QtGui.QPen(QtGui.QColor("#FFC83D"), 2))
                        p.setBrush(QtCore.Qt.NoBrush)
                        p.drawEllipse(center, ring_r, ring_r)
                        star_r = max(3.0, scaled * 0.75)
                        inner_r = star_r * 0.45
                        star = QtGui.QPainterPath()
                        for i in range(10):
                            rr = star_r if i % 2 == 0 else inner_r
                            ang = -math.pi / 2.0 + i * math.pi / 5.0
                            ptf = QtCore.QPointF(cx + math.cos(ang) * rr, cy + math.sin(ang) * rr)
                            if i == 0:
                                star.moveTo(ptf)
                            else:
                                star.lineTo(ptf)
                        star.closeSubpath()
                        p.setPen(QtGui.QPen(QtGui.QColor("#6B4E00"), 1))
                        p.setBrush(QtGui.QColor("#FFD24A"))
                        p.drawPath(star)

        if self.hover is not None:
            htkey = self.hover.get("type")
            hpt = self.hover.get("pt_ref")
            if htkey in self.type_specs and hpt is not None:
                hs = int(round(int(self.type_specs[htkey]["radius_px"]) * float(self.global_scale)))
                if hs < 1: hs = 1
                if hs > 40: hs = 40
                hx = self.rect.left() + hpt["u"] * self.rect.width()
                hy = self.rect.top() + hpt["v"] * self.rect.height()
                p.setPen(QtGui.QPen(QtGui.QColor(127, 231, 255), 2))
                p.setBrush(QtCore.Qt.NoBrush)
                p.drawEllipse(QtCore.QPointF(hx, hy), hs + 5, hs + 5)

        # Map label at top right.
        m = 20
        txt = f"{map_cn(self.prof)}  ({self.aspect})"
        f = p.font()
        f.setBold(True)
        p.setFont(f)
        fm = QtGui.QFontMetrics(f)
        tw, th = fm.horizontalAdvance(txt), fm.height()
        r = QtCore.QRectF(self.width() - m - tw - 16, m, tw + 16, th + 10)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor(0, 0, 0, 150))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(QtGui.QPen(QtGui.QColor(230, 230, 230), 1))
        p.drawText(r.adjusted(8, 7, -8, -4), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, txt)

        if self.toast_text and time.monotonic() < self.toast_until:
            f2 = p.font()
            f2.setBold(True)
            p.setFont(f2)
            fm2 = QtGui.QFontMetrics(f2)
            tw2 = fm2.horizontalAdvance(self.toast_text)
            th2 = fm2.height()
            tr = QtCore.QRectF(20, 20, tw2 + 24, th2 + 14)
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor(0, 0, 0, 180))
            p.drawRoundedRect(tr, 8, 8)
            p.setPen(QtGui.QPen(QtGui.QColor(255, 220, 100), 1))
            p.drawText(tr.adjusted(12, 7, -12, -7), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self.toast_text)
        p.end()

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    configure_app_theme(app)

    if ICON:
        app.setWindowIcon(QtGui.QIcon(ICON))

    try:
        w = Overlay()
    except Exception as e:
        QtWidgets.QMessageBox.critical(None, "HuntOverlay 错误", str(e))
        sys.exit(1)

    sys.exit(app.exec())
