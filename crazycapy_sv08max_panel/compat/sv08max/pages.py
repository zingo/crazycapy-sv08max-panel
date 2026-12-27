# SPDX-License-Identifier: MIT
"""SV08 Max stock-TFT pages and the widgets used on each page.

Widget IDs are page-local. Keep them namespaced by page so new screens do not
collide as the compatibility layer grows.
"""

from __future__ import annotations

from enum import IntEnum


class Page(IntEnum):
    STARTING = 1
    WIFI_DIALOG = 3
    WIFI = 8
    IF_REPRINT = 9
    MAIN = 10
    PRINTING = 21
    OPERATE = 22
    FILAMENT_ERROR = 24
    IF_STOP = 32
    STOPPING = 33
    SAVING = 35
    PRINT_FINISH = 36
    PRINT_FILAMENT = 78
    PAUSE_TIP = 84
    FILAMENT = 40
    MOVE = 37
    MOVE_ERROR = 38
    HOMING = 39
    TEMP_KEYPAD = 41
    FAN_LED = 67
    AUTO_LEVELING = 66
    CALIBRATION = 68
    VIBRATION_CALIBRATING = 70
    PID_CALIBRATING = 71
    SYSTEM = 48
    LANGUAGE = 49
    WIFI_SCANNING = 54
    WIFI_LIST = 55
    WIFI_KB = 56
    WIFI_CONNECTING = 57
    WIFI_SUCCEED = 58
    WIFI_FAILED = 59
    ABOUT = 53
    # Legacy 2-row page; the app uses FAN_LED with blank slots instead.
    FAN_LED_NO_CHAMBER = 77
    CHAMBER_TIP = 90
    THEME_SELECT = 91
    TEMP_SETUP = 92
    FILES = 93


class MainWidget(IntEnum):
    NOZZLE_TEMP = 0
    BED_TEMP = 1
    LED = 2
    WIFI = 3
    CHAMBER_TEMP = 4
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103


class ReprintWidget(IntEnum):
    YES = 0
    NO = 1


class WifiWidget(IntEnum):
    OK = 0


class KeypadWidget(IntEnum):
    BACK = 0


class FanWidget(IntEnum):
    CLOSE = 0
    SWITCH = 1
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103


class SystemWidget(IntEnum):
    LANGUAGE = 0
    RESET = 1
    ABOUT = 2
    CALIBRATION = 3
    STOCK = 4
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103
    MENU_SYSTEM = 130
    MENU_NETWORK = 131
    MENU_LEVEL = 132


class CalibrationWidget(IntEnum):
    BACK = 0
    SAVE = 1
    EDDY = 2
    GANTRY = 3
    VIBRATION = 4
    PID = 5
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103
    MENU_SYSTEM = 130
    MENU_NETWORK = 131


class WifiListWidget(IntEnum):
    SWITCH = 0
    PREV_PAGE = 1
    NEXT_PAGE = 2
    NETWORK_0 = 3
    NETWORK_1 = 4
    NETWORK_2 = 5
    NETWORK_3 = 6
    SCAN = 7
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103
    MENU_SYSTEM = 130
    MENU_NETWORK = 131
    MENU_LEVEL = 132


class WifiDialogWidget(IntEnum):
    BUTTON_1 = 1
    BUTTON_2 = 2


class WifiKeyboardWidget(IntEnum):
    CANCEL = 1


class WifiSucceedWidget(IntEnum):
    OK = 0


class WifiFailedWidget(IntEnum):
    OK = 0


class LanguageWidget(IntEnum):
    BACK = 6
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103
    MENU_SYSTEM = 130
    MENU_NETWORK = 131
    MENU_LEVEL = 132


class AboutWidget(IntEnum):
    OK = 0
    UPDATE = 1


class ChamberTipWidget(IntEnum):
    YES = 0


class FilamentToolsWidget(IntEnum):
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103
    MENU_MOVE = 120
    MENU_FILAMENT = 121
    EXTRUDE = 5
    RETRACT = 6
    LONG_RETRACT = 7


class FilamentErrorWidget(IntEnum):
    CONFIRM = 0


class FinishWidget(IntEnum):
    REPRINT = 1
    DONE = 2


class MoveWidget(IntEnum):
    MENU_MAIN = 100
    MENU_TOOLS = 101
    MENU_FILES = 102
    MENU_SETTINGS = 103
    STEP_1 = 0
    STEP_5 = 1
    STEP_10 = 2
    STEP_50 = 3
    X_PLUS = 4
    X_MINUS = 5
    Y_PLUS = 6
    Y_MINUS = 7
    Z_PLUS = 8
    Z_MINUS = 9
    HOME_XY = 10
    HOME_Z = 11
    HOME_ALL = 12
    UNLOCK = 13


class MoveErrorWidget(IntEnum):
    OK = 0
    RESTART = 1


_WIDGETS = {
    Page.MAIN: MainWidget,
    Page.IF_REPRINT: ReprintWidget,
    Page.WIFI: WifiWidget,
    Page.TEMP_KEYPAD: KeypadWidget,
    Page.FAN_LED: FanWidget,
    Page.FAN_LED_NO_CHAMBER: FanWidget,
    Page.CHAMBER_TIP: ChamberTipWidget,
    Page.SYSTEM: SystemWidget,
    Page.LANGUAGE: LanguageWidget,
    Page.WIFI_DIALOG: WifiDialogWidget,
    Page.CALIBRATION: CalibrationWidget,
    Page.WIFI_LIST: WifiListWidget,
    Page.WIFI_KB: WifiKeyboardWidget,
    Page.WIFI_SUCCEED: WifiSucceedWidget,
    Page.WIFI_FAILED: WifiFailedWidget,
    Page.ABOUT: AboutWidget,
    Page.MOVE: MoveWidget,
    Page.MOVE_ERROR: MoveErrorWidget,
    Page.FILAMENT: FilamentToolsWidget,
    Page.PRINT_FINISH: FinishWidget,
    Page.FILAMENT_ERROR: FilamentErrorWidget,
}


def describe_component(page_id: int, component: int) -> str:
    try:
        page = Page(page_id)
    except ValueError:
        return f"page {page_id} widget {component}"
    widget_type = _WIDGETS.get(page)
    if widget_type is None:
        return f"{page.name.lower()}/{component}"
    try:
        widget = widget_type(component)
    except ValueError:
        return f"{page.name.lower()}/{component}"
    return f"{page.name.lower()}/{widget.name.lower()}"
