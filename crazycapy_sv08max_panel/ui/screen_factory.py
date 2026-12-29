"""Build the active theme's screen instances and page lookup."""

from __future__ import annotations

from typing import Dict, Tuple, cast

from .. import themes
from ..compat.sv08max.pages import Page
from ..config import Config
from ..file_browser import FileBrowser
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from ..screens.base import Screen
from .message_overlay import MessageOverlay
from .overlay_style import DEFAULT_OVERLAY_STYLE
from .prompt_overlay import PromptOverlay


def build_screens(
    panel: Panel,
    state: PrinterState,
    config: Config,
    file_browser: FileBrowser,
    theme: str,
    fallbacks: Dict[str, str],
) -> Tuple[Dict[str, object], Dict[Page, Screen]]:
    fallbacks.clear()

    def make(module: str, name: str, *args, **kwargs):
        cls = themes.load_screen_class(module, name, theme, fallbacks)
        try:
            return cls(*args, **kwargs)
        except Exception:
            if theme == "stock":
                raise
            fallbacks[name] = f'"{theme}/{module}" init failed'
            stock_cls = themes.load_screen_class(module, name, "stock")
            return stock_cls(*args, **kwargs)

    canvas_page = config.panel.canvas_page
    overlay_style = themes.load_overlay_style(theme) or DEFAULT_OVERLAY_STYLE
    network_ui = make("wifi_setup", "NetworkUi")
    screens: Dict[str, object] = {
        "main": make("main", "MainScreen", panel, state, config.ui, display_page=canvas_page),
        "prompt_overlay": PromptOverlay(panel, overlay_style, canvas_page=canvas_page),
        "message_overlay": MessageOverlay(panel, overlay_style, canvas_page=canvas_page),
        "wifi": make("wifi", "WifiScreen", panel),
        "network_ui": network_ui,
        "wifi_list": make("wifi_setup", "WifiListScreen", panel, state, network_ui),
        "wifi_scanning": make("wifi_setup", "WifiScanningScreen", panel),
        "wifi_keyboard": make("wifi_setup", "WifiKeyboardScreen", panel, network_ui),
        "wifi_connecting": make("wifi_setup", "WifiConnectingScreen", panel),
        "wifi_succeed": make("wifi_setup", "WifiSucceedScreen", panel, network_ui),
        "wifi_failed": make("wifi_setup", "WifiFailedScreen", panel),
        "wifi_dialog": make("wifi_setup", "WifiDialogScreen", panel, state, network_ui),
        "calibration": make("calibration", "CalibrationScreen", panel, state),
        "auto_leveling": make("calibration_status", "AutoLevelingScreen", panel),
        "vibration_calibrating": make("calibration_status", "VibrationCalibratingScreen", panel),
        "pid_calibrating": make("calibration_status", "PidCalibratingScreen", panel),
        "saving": make("calibration_status", "SavingScreen", panel),
        "settings": make("settings", "SettingsScreen", panel, state),
        "language": make("language", "LanguageScreen", panel, state),
        "about": make("about", "AboutScreen", panel, state),
        "fan": make("fan", "FanScreen", panel, state, display_page=canvas_page),
        "printing": make("printing", "PrintingScreen", panel, state, display_page=canvas_page),
        "operate": make("operate", "OperateScreen", panel, state),
        "move": make("move", "MoveScreen", panel, state),
        "move_error": make("move_error", "MoveErrorScreen", panel, state, display_page=canvas_page),
        "homing": make("homing", "HomingScreen", panel, display_page=canvas_page),
        "stopping": make("stopping", "StoppingScreen", panel, state, display_page=canvas_page),
        "finish": make("finish", "FinishScreen", panel, state, display_page=canvas_page),
        "filament": make("filament", "FilamentScreen", panel, state),
        "filament_tools": make("filament", "FilamentToolsScreen", panel, state),
        "filament_error": make(
            "filament_error", "FilamentErrorScreen", panel, state, display_page=canvas_page
        ),
        "pause_tip": make("pause_tip", "PauseTipScreen", panel),
        "stop_confirm": make("stop_confirm", "StopConfirmScreen", panel, display_page=canvas_page),
        "plr_prompt": make("plr_prompt", "PlrPromptScreen", panel, display_page=canvas_page),
        "keypad": make("keypad", "KeypadScreen", state, panel, display_page=canvas_page),
        "chamber_tip": make("chamber_tip", "ChamberTipScreen", panel, display_page=canvas_page),
        "theme_select": make(
            "theme_select", "ThemeSelectScreen", panel, state, display_page=canvas_page
        ),
        "temp_setup": make("temp_setup", "TempSetupScreen", panel, state, display_page=canvas_page),
        "files_screen": make(
            "files", "FilesScreen", panel, state, file_browser, display_page=canvas_page
        ),
    }
    page_screens: Dict[Page, Screen] = {}
    for screen in screens.values():
        page = getattr(screen, "page", None)
        if isinstance(page, Page):
            page_screens[page] = cast(Screen, screen)
    return screens, page_screens
