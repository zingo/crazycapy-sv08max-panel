"""Application loop: panel events, Moonraker state, compatibility screens."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import subprocess
import time
from typing import Dict, List, Optional, Union, cast

from .. import themes
from ..chamber import normalize_selection
from ..compat.sv08max.pages import Page, describe_component
from ..config import (
    Config,
    ensure_ui_settings_file,
    load_chamber_display,
    load_ignored_errors_file,
    load_language_file,
    load_theme_file,
    save_chamber_display,
    save_ignored_errors_file,
    save_language_file,
    save_theme_file,
    theme_file_mtime,
)
from ..dry_run import apply_dry_gcode
from ..file_browser import FileBrowser
from ..formatting import is_layer_message
from ..moonraker.client import MoonrakerClient
from ..moonraker.state import PrinterState
from ..network import wifi_connect
from ..panel.protocol import (
    ComponentEvent,
    SliderEvent,
    TextEvent,
    TouchEvent,
    visibility,
)
from ..panel.protocol import (
    page as page_command,
)
from ..panel.serial import Panel
from ..plr import PlrController
from ..screens.base import Screen
from ..screens.placeholders import not_implemented
from ..theme import set_heat_palette
from .message_overlay import MessageOverlay
from .overlay_style import DEFAULT_OVERLAY_STYLE
from .palette_panel import PalettePanel
from .prompt_overlay import PromptOverlay

log = logging.getLogger(__name__)
_STOP = object()
CANCEL_TIMEOUT = 600.0
_RETURN_PAGES = {
    Page.TEMP_KEYPAD,
    Page.WIFI,
    Page.FAN_LED,
    Page.CHAMBER_TIP,
    Page.TEMP_SETUP,
    Page.WIFI_DIALOG,
    Page.IF_STOP,
    Page.OPERATE,
    Page.STOPPING,
    Page.PAUSE_TIP,
    Page.PRINT_FILAMENT,
    Page.FILES,
    Page.THEME_SELECT,
    Page.AUTO_LEVELING,
    Page.VIBRATION_CALIBRATING,
    Page.PID_CALIBRATING,
}


class App:
    def __init__(
        self,
        config: Config,
        state: PrinterState,
        start_page: int | None = None,
    ) -> None:
        self.config = config
        self.start_page = start_page
        self.state = state
        self.state.language = config.ui.language
        self._default_language = config.ui.language
        self._default_ignored_errors = list(config.ui.ignored_errors)
        self._ignored_errors = list(self._default_ignored_errors)
        self.events: asyncio.Queue = asyncio.Queue()
        self.panel = cast(
            Panel,
            PalettePanel(
                Panel(
                    config.panel.port,
                    config.panel.baud,
                    self.events,
                    fast_baud=config.panel.fast_baud,
                    state=state,
                )
            ),
        )
        self.moonraker = MoonrakerClient(config.moonraker.websocket, state, config.moonraker.url)
        self.file_browser = FileBrowser(self.moonraker)
        theme_path = self.config.ui.theme_file
        self._apply_file_settings(theme_path)
        loaded_theme = load_theme_file(theme_path)
        source_theme = loaded_theme or self.config.ui.theme
        self._theme, self._theme_note = themes.resolve_theme_info(source_theme)
        state.ui_theme = self._theme
        state.chamber_selection = load_chamber_display(theme_path)
        ensure_ui_settings_file(
            theme_path,
            theme=self._theme,
            chamber_display=state.chamber_selection,
            language=self.config.ui.language,
            ignored_errors=self._ignored_errors,
        )
        self._theme_file_mtime = theme_file_mtime(theme_path)
        self._theme_fallbacks: Dict[str, str] = {}
        self._apply_theme_palette()
        self._build_screens()
        self._current_page: Optional[Page] = None
        self._print_message_active = False
        self._last_print_state = state.print_state
        self._page_stack: list[Page] = []
        self._tasks: set[asyncio.Task] = set()
        self._calibration_task: Optional[asyncio.Task] = None
        self._print_thumb_for = ""
        self._print_thumb_task: Optional[asyncio.Task] = None
        self._print_start_until = 0.0
        self._stop_task: Optional[asyncio.Task] = None
        self._wifi_task: Optional[asyncio.Task] = None
        self._display_page: Optional[int] = None
        self._panel_session = getattr(self.panel, "session", 0)
        self._switching_to_stock = False
        self._overlay_touch_guard_until = 0.0
        self.plr = PlrController()
        self._plr_resume_pending = False
        self._plr_resume_until = 0.0

    def _build_screens(self) -> None:
        self._theme_fallbacks = {}

        def make(module: str, name: str, *args, **kwargs):
            cls = themes.load_screen_class(module, name, self._theme, self._theme_fallbacks)
            try:
                return cls(*args, **kwargs)
            except Exception:
                if self._theme == "stock":
                    raise
                self._theme_fallbacks[name] = f'"{self._theme}/{module}" init failed'
                stock_cls = themes.load_screen_class(module, name, "stock")
                return stock_cls(*args, **kwargs)

        self.main = make(
            "main",
            "MainScreen",
            self.panel,
            self.state,
            self.config.ui,
            display_page=self.config.panel.canvas_page,
        )
        overlay_style = themes.load_overlay_style(self._theme) or DEFAULT_OVERLAY_STYLE
        self.prompt_overlay = PromptOverlay(
            self.panel,
            overlay_style,
            canvas_page=self.config.panel.canvas_page,
        )
        self.message_overlay = MessageOverlay(
            self.panel,
            overlay_style,
            canvas_page=self.config.panel.canvas_page,
        )
        self.wifi = make("wifi", "WifiScreen", self.panel)
        self.network_ui = make(
            "wifi_setup",
            "NetworkUi",
        )
        self.wifi_list = make(
            "wifi_setup", "WifiListScreen", self.panel, self.state, self.network_ui
        )
        self.wifi_scanning = make("wifi_setup", "WifiScanningScreen", self.panel)
        self.wifi_keyboard = make("wifi_setup", "WifiKeyboardScreen", self.panel, self.network_ui)
        self.wifi_connecting = make("wifi_setup", "WifiConnectingScreen", self.panel)
        self.wifi_succeed = make("wifi_setup", "WifiSucceedScreen", self.panel, self.network_ui)
        self.wifi_failed = make("wifi_setup", "WifiFailedScreen", self.panel)
        self.wifi_dialog = make(
            "wifi_setup", "WifiDialogScreen", self.panel, self.state, self.network_ui
        )
        self.calibration = make("calibration", "CalibrationScreen", self.panel, self.state)
        self.auto_leveling = make("calibration_status", "AutoLevelingScreen", self.panel)
        self.vibration_calibrating = make(
            "calibration_status", "VibrationCalibratingScreen", self.panel
        )
        self.pid_calibrating = make("calibration_status", "PidCalibratingScreen", self.panel)
        self.saving = make("calibration_status", "SavingScreen", self.panel)
        self.settings = make("settings", "SettingsScreen", self.panel, self.state)
        self.language = make("language", "LanguageScreen", self.panel, self.state)
        self.about = make("about", "AboutScreen", self.panel, self.state)
        self.fan = make(
            "fan",
            "FanScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.printing = make(
            "printing",
            "PrintingScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.operate = make("operate", "OperateScreen", self.panel, self.state)
        self.move = make("move", "MoveScreen", self.panel, self.state)
        self.move_error = make(
            "move_error",
            "MoveErrorScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.homing = make(
            "homing",
            "HomingScreen",
            self.panel,
            display_page=self.config.panel.canvas_page,
        )
        self.stopping = make(
            "stopping",
            "StoppingScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.finish = make(
            "finish",
            "FinishScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.filament = make("filament", "FilamentScreen", self.panel, self.state)
        self.filament_tools = make("filament", "FilamentToolsScreen", self.panel, self.state)
        self.filament_error = make(
            "filament_error",
            "FilamentErrorScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.pause_tip = make("pause_tip", "PauseTipScreen", self.panel)
        self.stop_confirm = make(
            "stop_confirm",
            "StopConfirmScreen",
            self.panel,
            display_page=self.config.panel.canvas_page,
        )
        self.plr_prompt = make(
            "plr_prompt",
            "PlrPromptScreen",
            self.panel,
            display_page=self.config.panel.canvas_page,
        )
        self.keypad = make(
            "keypad",
            "KeypadScreen",
            self.state,
            self.panel,
            display_page=self.config.panel.canvas_page,
        )
        self.chamber_tip = make(
            "chamber_tip",
            "ChamberTipScreen",
            self.panel,
            display_page=self.config.panel.canvas_page,
        )
        self.theme_select = make(
            "theme_select",
            "ThemeSelectScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.temp_setup = make(
            "temp_setup",
            "TempSetupScreen",
            self.panel,
            self.state,
            display_page=self.config.panel.canvas_page,
        )
        self.files_screen = make(
            "files",
            "FilesScreen",
            self.panel,
            self.state,
            self.file_browser,
            display_page=self.config.panel.canvas_page,
        )
        self._screens: Dict[Page, Screen] = {
            screen.page: screen
            for screen in (
                self.main,
                self.wifi,
                self.wifi_list,
                self.wifi_scanning,
                self.wifi_keyboard,
                self.wifi_connecting,
                self.wifi_succeed,
                self.wifi_failed,
                self.wifi_dialog,
                self.calibration,
                self.auto_leveling,
                self.vibration_calibrating,
                self.pid_calibrating,
                self.saving,
                self.settings,
                self.language,
                self.about,
                self.fan,
                self.printing,
                self.operate,
                self.move,
                self.move_error,
                self.homing,
                self.stopping,
                self.finish,
                self.filament,
                self.filament_tools,
                self.filament_error,
                self.pause_tip,
                self.stop_confirm,
                self.plr_prompt,
                self.keypad,
                self.chamber_tip,
                self.theme_select,
                self.temp_setup,
                self.files_screen,
            )
        }

    def current_theme(self) -> str:
        return self._theme

    def set_theme(self, theme: str) -> None:
        selected, note = themes.resolve_theme_info(theme)
        self.state.ui_theme = selected
        self._theme_note = note
        if selected != self._theme:
            self._apply_theme(selected)
        path = self.config.ui.theme_file
        if save_theme_file(path, selected):
            self._theme_file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save theme to %s", path)

    def set_chamber_display(self, selection: object) -> None:
        normalized = normalize_selection(selection)
        self.state.chamber_selection = normalized
        path = self.config.ui.theme_file
        if save_chamber_display(path, normalized):
            self._theme_file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save chamber display to %s", path)

    def _apply_file_settings(self, path: str) -> None:
        language = load_language_file(path)
        self.config.ui.language = language if language is not None else self._default_language
        self.state.language = self.config.ui.language
        ignored = load_ignored_errors_file(path)
        self._ignored_errors = (
            list(ignored) if ignored is not None else list(self._default_ignored_errors)
        )
        self.state.messages.configure(self._ignored_errors, self.config.ui.error_auto_dismiss_sec)

    def set_language(self, language: str) -> None:
        value = str(language).strip()
        if not value:
            return
        self.config.ui.language = value
        self.state.language = value
        path = self.config.ui.theme_file
        if save_language_file(path, value):
            self._theme_file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save language to %s", path)

    def set_ignored_errors(self, errors: List[str]) -> None:
        normalized = [
            str(item).strip() for item in errors if isinstance(item, str) and item.strip()
        ]
        self._ignored_errors = normalized
        self.state.messages.configure(normalized, self.config.ui.error_auto_dismiss_sec)
        path = self.config.ui.theme_file
        if save_ignored_errors_file(path, normalized):
            self._theme_file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save ignored errors to %s", path)

    def _apply_theme_palette(self) -> None:
        themes.set_active_theme(self._theme)
        panel = self.panel
        if isinstance(panel, PalettePanel):
            panel.set_color_map(themes.load_theme_color_map(self._theme))
        set_heat_palette(themes.load_heat_palette(self._theme))

    def _apply_theme(self, theme: str) -> None:
        self._theme = theme
        self._apply_theme_palette()
        self._build_screens()
        if self._current_page is not None:
            self._redraw_current()

    def _sync_panel_session(self) -> None:
        session = getattr(self.panel, "session", 0)
        previous = self._panel_session
        if session == previous:
            return
        self._panel_session = session
        if previous == 0 and session <= 1:
            return
        self._display_page = None
        self.prompt_overlay.revision = -1
        self.message_overlay.revision = -1
        if not self._overlay_active():
            self._redraw_current()

    def _sync_theme(self) -> None:
        path = self.config.ui.theme_file
        mtime = theme_file_mtime(path)
        if mtime != self._theme_file_mtime:
            self._theme_file_mtime = mtime
            loaded = load_theme_file(path)
            self.state.ui_theme = loaded if loaded is not None else self.config.ui.theme
            self.state.chamber_selection = load_chamber_display(path)
            self._apply_file_settings(path)
        requested = self.state.ui_theme or self.config.ui.theme
        if requested == self._theme:
            return
        selected, note = themes.resolve_theme_info(requested)
        self._theme_note = note
        if selected != self.state.ui_theme:
            self.state.ui_theme = selected
        if selected != self._theme:
            self._apply_theme(selected)

    def _page_log_info(self, screen: Optional[Screen]) -> tuple[str, Optional[str]]:
        fallback = self._theme_fallbacks.get(type(screen).__name__) if screen is not None else None
        theme = "stock" if fallback else self._theme
        notes: list[str] = []
        if self._theme_note:
            notes.append(self._theme_note)
        if fallback:
            notes.append(fallback)
        note = "; ".join(dict.fromkeys(notes)) if notes else None
        return theme, note

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            loop.add_signal_handler(signal.SIGTERM, self._request_stop)
        except (NotImplementedError, RuntimeError):
            pass
        self.panel.start(loop)
        tasks = [
            asyncio.create_task(self.moonraker.run()),
            asyncio.create_task(self._refresh_loop()),
        ]
        try:
            self.show_page(self.start_page if self.start_page is not None else Page.STARTING)
            await self._event_loop()
        finally:
            pending = list(self._tasks)
            for task in tasks + pending:
                task.cancel()
            self.panel.close()
            await asyncio.gather(*tasks, *pending, return_exceptions=True)
            self._tasks.clear()
            try:
                loop.remove_signal_handler(signal.SIGTERM)
            except (NotImplementedError, RuntimeError):
                pass

    def _request_stop(self) -> None:
        log.info("panel: stop requested")
        self.events.put_nowait(_STOP)

    async def _event_loop(self) -> None:
        while True:
            event = await self.events.get()
            if event is _STOP:
                return
            self._handle_event(event)

    def _handle_event(self, event: object) -> None:
        if (
            isinstance(event, (ComponentEvent, TouchEvent))
            and event.pressed
            and time.monotonic() < self._overlay_touch_guard_until
        ):
            log.debug("panel: ignoring input during overlay dismissal guard")
            return
        if self.prompt_overlay.active:
            if isinstance(event, ComponentEvent) and event.pressed and event.page == 5:
                self.state.prompt.end()
                self._sync_overlays()
            elif isinstance(event, TouchEvent) and event.pressed:
                command = self.prompt_overlay.handle_touch(event.x, event.y)
                if command == "__dismiss__":
                    self.state.prompt.end()
                    self._sync_overlays()
                elif command is not None:
                    self.run_gcode(command)
                    self.state.prompt.end()
                    self._sync_overlays()
            return
        if self.message_overlay.active:
            if isinstance(event, ComponentEvent) and event.pressed and event.page == 5:
                self.state.messages.dismiss()
                self._sync_overlays()
            elif isinstance(event, TouchEvent) and event.pressed:
                if self.message_overlay.handle_touch(event.x, event.y):
                    self.state.messages.dismiss()
                    self._sync_overlays()
            return
        if isinstance(event, ComponentEvent):
            log.debug(
                "panel: component %s page=%s widget=%s pressed=%s",
                describe_component(event.page, event.component),
                event.page,
                event.component,
                event.pressed,
            )
            if event.pressed:
                self._handle_component(event)
            else:
                self._handle_component_release(event)
        elif isinstance(event, SliderEvent):
            log.debug(
                "panel: slider %s page=%s widget=%s value=%s",
                describe_component(event.page, event.component),
                event.page,
                event.component,
                event.value,
            )
            self._handle_slider(event)
        elif isinstance(event, TextEvent):
            log.debug("panel text: <%d chars>", len(event.text))
            screen = self._current_screen()
            handler = getattr(screen, "handle_text", None)
            if handler is not None:
                handler(event.text, self)
        elif isinstance(event, TouchEvent):
            if event.pressed and self._current_page == Page.HOMING:
                self.show_page(Page.MOVE)
            elif not event.valid():
                log.debug("panel: ignoring out-of-range touch %s,%s", event.x, event.y)
            screen = self._current_screen()
            handler = getattr(screen, "handle_touch", None)
            if handler is not None:
                handler(event, self)

    def _handle_component(self, event: ComponentEvent) -> None:
        screen = self._screen_for(event.page)
        if screen is not None and screen.handle_component(event.component, self):
            return
        log.debug(
            "panel: unhandled component page=%s widget=%s",
            event.page,
            event.component,
        )
        not_implemented(self.state, describe_component(event.page, event.component))

    def _handle_component_release(self, event: ComponentEvent) -> None:
        screen = self._screen_for(event.page)
        handler = getattr(screen, "handle_component_release", None)
        if handler is not None:
            handler(event.component, self)

    @property
    def keypad_uses_stock_objects(self) -> bool:
        return bool(getattr(self.keypad, "uses_stock_objects", True))

    def set_keypad_target(self, heater: str, range_key: str, label: str) -> None:
        self.keypad.configure(heater, range_key, label)

    def _handle_slider(self, event: SliderEvent) -> None:
        if self._current_page == Page.TEMP_KEYPAD and self.keypad.handle_slider(
            event.component, event.value, self
        ):
            return
        screen = self._screen_for(event.page)
        if screen is not None and screen.handle_slider(event.component, event.value, self):
            return
        log.debug(
            "panel: unhandled slider page=%s widget=%s",
            event.page,
            event.component,
        )

    def _screen_for(self, page_id: int) -> Optional[Screen]:
        try:
            return self._screens.get(Page(page_id))
        except ValueError:
            return None

    def return_page(self) -> None:
        if self._page_stack:
            target = self._page_stack.pop()
        else:
            target = (
                Page.PRINTING if self.state.print_state in ("printing", "paused") else Page.MAIN
            )
        if target == Page.PRINTING and self.state.print_state not in (
            "printing",
            "paused",
        ):
            target = Page.MAIN
        self.show_page(target, track=False)

    @staticmethod
    def _should_use_direct_cancel(error: str) -> bool:
        lowered = error.lower()
        if not lowered:
            return False
        if any(marker in lowered for marker in ("not connected", "timeout", "timed out")):
            return False
        return True

    async def _gcode_cancel_request(self, script: str, timeout: float) -> tuple[bool, str]:
        task = asyncio.create_task(self.moonraker.gcode_response(script, timeout=timeout))
        try:
            while not task.done():
                if self.state.print_state not in ("printing", "paused"):
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    return True, ""
                await asyncio.wait({task}, timeout=0.5)
            return task.result()
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    async def _stop_print_loop(self) -> None:
        attempt = 0
        direct_cancel = False
        try:
            while self.state.print_state in ("printing", "paused"):
                attempt += 1
                if direct_cancel:
                    self.state.stop_status = "Stopping - using direct cancel..."
                    script = "CANCEL_PRINT_BASE\nTURN_OFF_HEATERS"
                else:
                    if attempt == 1:
                        self.state.stop_status = "Stopping, please wait..."
                    else:
                        self.state.stop_status = f"Still stopping - retrying (attempt {attempt})..."
                    script = "CANCEL_PRINT"
                ok, error = await self._gcode_cancel_request(script, CANCEL_TIMEOUT)
                if self.state.print_state not in ("printing", "paused"):
                    break
                if not direct_cancel and self._should_use_direct_cancel(error):
                    direct_cancel = True
                    continue
                if ok:
                    self.state.stop_status = "Stopping, please wait..."
                    await asyncio.sleep(1.0)
                elif error == "timeout":
                    self.state.stop_status = "Still stopping - Klipper is busy, please wait..."
                    await asyncio.sleep(3.0)
                elif direct_cancel:
                    self.state.stop_status = (
                        f"Direct stop pending - retrying (attempt {attempt + 1})..."
                    )
                    await asyncio.sleep(3.0)
                else:
                    self.state.stop_status = f"Stop failed - retrying (attempt {attempt + 1})..."
                    await asyncio.sleep(3.0)
        finally:
            if self._stop_task is asyncio.current_task():
                self._stop_task = None
                self.state.stop_status = ""

    def request_files(self, tab: int, page: int) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self.file_browser.loading = True
        self.file_browser.error = ""
        task = loop.create_task(self._load_files_page(tab, page))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _load_files_page(self, tab: int, page: int) -> None:
        await self.file_browser.load_page(tab, page)
        if self._current_page == Page.FILES:
            self._update_screen(self._current_screen())
            if tab == 2 and self.files_screen.tab == 2 and self.files_screen.detail is None:
                self._schedule_usb_metadata_scan()

    def _schedule_usb_metadata_scan(self) -> None:
        entries = [
            entry
            for entry in self.file_browser.page_entries(2, self.files_screen.page_index)
            if entry.needs_metadata_scan
        ]
        if not entries:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        task = loop.create_task(self._scan_usb_metadata(entries))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _scan_usb_metadata(self, entries: list) -> None:
        changed = False
        for entry in entries:
            try:
                if await self.file_browser.scan_entry_metadata(entry):
                    changed = True
            except Exception as exc:
                log.debug(
                    "files: USB metadata scan failed %s: %s",
                    getattr(entry, "path", ""),
                    exc,
                )
        if changed and self._current_page == Page.FILES:
            self.file_browser.revision += 1
            self._update_screen(self._current_screen())

    def request_file_detail(self, entry: object) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        task = loop.create_task(self._load_file_detail(entry))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _load_file_detail(self, entry: object) -> None:
        await self.file_browser.load_large_thumbnail(entry)  # type: ignore[arg-type]
        if self._current_page == Page.FILES:
            self._update_screen(self._current_screen())

    def delete_file(self, entry: object) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        task = loop.create_task(self._delete_file(entry))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _delete_file(self, entry: object) -> None:
        path = str(getattr(entry, "path", ""))
        error = ""
        try:
            await self.file_browser.delete_entry(entry)  # type: ignore[arg-type]
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
            log.warning("files: delete failed %s: %s", path, error)
            self.state.messages.warning(f"Delete failed: {error}", "Files")
        else:
            self.state.messages.info("File deleted", "Files", timeout=4.0)
        self.files_screen.delete_finished(path, error)
        if self._current_page == Page.FILES:
            self._update_screen(self._current_screen())

    def copy_and_print_file(self, entry: object) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        task = loop.create_task(self._copy_and_print_file(entry))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _copy_and_print_file(self, entry: object) -> None:
        path = str(getattr(entry, "path", ""))
        error = ""
        prefix = ""
        destination = ""
        try:
            if self.state.klippy_state != "ready" or self.state.print_state in (
                "printing",
                "paused",
            ):
                error = "Printer is not ready to print"
            else:
                destination = await self.file_browser.copy_entry_to_printer(
                    entry  # type: ignore[arg-type]
                )
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
            prefix = "Copy failed: "
            log.warning("files: copy failed %s: %s", path, error)
        if error:
            self.state.messages.warning(f"{prefix}{error}", "Files")
            self.files_screen.copy_finished(path, error)
            if self._current_page == Page.FILES:
                self._update_screen(self._current_screen())
            return
        filename = destination.replace('"', "'")
        self.run_gcode(f'SDCARD_PRINT_FILE FILENAME="{filename}"')
        self.files_screen.copy_finished(path, "")
        self._print_start_until = time.monotonic() + 60.0
        self.show_page(Page.PRINTING)

    def resume_plr(self) -> None:
        self.plr.detect(self.state)
        if not self.plr.enabled:
            self.show_page(Page.MAIN)
            return
        problem = self.plr.resume_error()
        if problem is not None:
            log.warning("plr: refusing resume: %s", problem)
            self.state.messages.warning(f"PLR resume data is {problem}", "PLR")
            return
        self.run_gcode(self.plr.resume_script())
        self._plr_resume_pending = True
        self._plr_resume_until = time.monotonic() + 30.0
        self._print_start_until = time.monotonic() + 60.0
        self.show_page(Page.PRINTING)

    def cancel_plr_prompt(self) -> None:
        self.plr.detect(self.state)
        for script in self.plr.clear_prompt():
            self.run_gcode(script)
        self.show_page(Page.MAIN)

    def cancel_print(self) -> None:
        for script in self.plr.request_cancel(self.state):
            self.run_gcode(script)
        self.state.stop_status = "Stopping, please wait..."
        if self._stop_task is not None and not self._stop_task.done():
            self._stop_task.cancel()
        task = asyncio.create_task(self._stop_print_loop())
        self._stop_task = task
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def show_page(self, target: Union[Page, int], *, track: bool = True) -> None:
        try:
            page = Page(target)
        except ValueError:
            log.warning("panel: unknown page %s", target)
            return
        if self._current_page == page:
            return
        if page == Page.STARTING:
            self._page_stack.clear()
            if not self._show_start_screen():
                return
            self._display_page = Page.STARTING.value
            self._current_page = page
            return
        if page == Page.WIFI_DIALOG:
            if self._current_page == Page.WIFI_LIST:
                self.network_ui.dialog_mode = "forget"
            else:
                self.network_ui.dialog_mode = "info"
        if page == Page.CALIBRATION and self._current_page not in (
            Page.AUTO_LEVELING,
            Page.VIBRATION_CALIBRATING,
            Page.PID_CALIBRATING,
        ):
            self.calibration.clear()
        if track:
            if page in _RETURN_PAGES:
                if self._current_page is not None and not (
                    page == Page.STOPPING and self._current_page == Page.IF_STOP
                ):
                    self._page_stack.append(self._current_page)
            else:
                self._page_stack.clear()
        screen = self._screens.get(page)
        display_page = (
            getattr(screen, "display_page", page.value) if screen is not None else page.value
        )
        if display_page != self._display_page:
            if not self.panel.send(page_command(display_page)):
                return
            self._display_page = display_page
        screen_theme, note = self._page_log_info(screen)
        if note:
            log.info(
                'panel: page -> %s "%s" (%s)',
                page.value,
                screen_theme,
                note,
            )
        else:
            log.info('panel: page -> %s "%s"', page.value, screen_theme)
        self._current_page = page
        if screen is None:
            return
        screen.reset()
        if page == Page.FILES:
            self.request_files(self.files_screen.tab, self.files_screen.page_index)
            self._update_screen(screen)
        else:
            self._update_screen(screen)

    def _show_start_screen(self) -> bool:
        show = getattr(self.panel, "show_startup_screen", None)
        if show is not None:
            return bool(show())
        if not self.panel.send(page_command(Page.STARTING.value)):
            return False
        self.panel.send(visibility("t0", 1))
        return True

    def run_gcode(self, script: str) -> None:
        if self.state.dry_run and apply_dry_gcode(self.state, script):
            log.info("dry-run gcode: %s", script)
            return
        if self.state.fake_print:
            command = script.strip().upper()
            if command == "PAUSE":
                self.state.fake_paused = True
                self.state.print_state = "paused"
                log.info("fake print: %s", script)
                return
            if command == "RESUME":
                self.state.fake_paused = False
                self.state.print_state = "printing"
                log.info("fake print: %s", script)
                return
            if command.startswith("CANCEL_PRINT"):
                self.state.fake_print = False
                self.state.fake_paused = False
                self.state.print_state = "cancelled"
                log.info("fake print: %s", script)
                return
            if not self.state.real_gcode:
                log.info("fake print: %s", script)
                return
        if self.state.dry_run:
            log.info("dry-run gcode: %s", script)
            return
        task = asyncio.create_task(self.moonraker.gcode(script))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def switch_to_stock(self) -> None:
        if getattr(self, "_switching_to_stock", False):
            return
        self._switching_to_stock = True
        log.info("switching to stock screen UI")
        self.panel.close()
        commands = [["systemctl", "start", "makerbase-client"]]
        if os.geteuid() != 0:
            commands.append(["sudo", "-n", "systemctl", "start", "makerbase-client"])
        ok = False
        for command in commands:
            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                log.warning("%s failed: %s", command, exc)
                continue
            if result.returncode == 0:
                ok = True
                break
            log.warning(
                "%s failed: %s",
                command,
                (result.stderr or result.stdout).strip(),
            )
        os._exit(0 if ok else 1)

    def start_wifi_connect(self, ssid: str, password: str) -> None:
        if self._wifi_task is not None and not self._wifi_task.done():
            self.state.messages.info("Wi-Fi connection already in progress", "Wi-Fi")
            return
        task = asyncio.create_task(self._run_wifi_connect(ssid, password))
        self._wifi_task = task
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run_wifi_connect(self, ssid: str, password: str) -> None:
        try:
            try:
                ok, message = await asyncio.to_thread(wifi_connect, ssid, password)
            except Exception as exc:
                log.warning("panel: Wi-Fi connect failed: %s", exc)
                ok, message = False, str(exc) or "Connection failed"
            self.network_ui.reload = True
            if ok:
                self.network_ui.selected = None
                if self._current_page == Page.WIFI_CONNECTING:
                    self.show_page(Page.WIFI_SUCCEED)
                else:
                    self.state.messages.info(f"Connected to {ssid}", "Wi-Fi")
            else:
                if self._current_page == Page.WIFI_CONNECTING:
                    self.show_page(Page.WIFI_FAILED)
                else:
                    detail = f": {message}" if message else ""
                    self.state.messages.warning(f"Could not connect to {ssid}{detail}", "Wi-Fi")
        finally:
            if self._wifi_task is asyncio.current_task():
                self._wifi_task = None

    def start_calibration(self, action: str) -> None:
        if action not in ("gantry", "vibration", "pid", "save"):
            self.state.messages.info("Unknown calibration action", "Calibration")
            return
        if self._calibration_task is not None and not self._calibration_task.done():
            self.state.messages.info("Calibration already running", "Calibration")
            return
        if self.state.klippy_state != "ready" or self.state.print_state in (
            "printing",
            "paused",
        ):
            self.state.messages.info("Calibration needs a ready, idle printer", "Calibration")
            return
        if action == "vibration" and not self.state.has_resonance_tester:
            self.state.messages.info("No resonance tester configured", "Calibration")
            return
        if action == "pid" and not (self.state.has_extruder and self.state.has_heater_bed):
            self.state.messages.info("PID calibration needs extruder and bed", "Calibration")
            return
        if action == "gantry" and not (self.state.has_quad_gantry_level or self.state.has_z_tilt):
            self.state.messages.info("No gantry leveling configured", "Calibration")
            return
        task = asyncio.create_task(self._run_calibration(action))
        self._calibration_task = task
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run_calibration(self, action: str) -> None:
        progress_started = False
        try:
            if action == "save":
                if not self.calibration.completed:
                    self.state.messages.info("Nothing to save", "Calibration")
                    return
                self.show_page(Page.SAVING)
                ok = await self.moonraker.gcode("SAVE_CONFIG", timeout=240.0)
                if ok:
                    self.calibration.clear()
                    self.show_page(Page.SYSTEM)
                else:
                    self.state.messages.error("Saving calibration failed", "Calibration")
                    self.show_page(Page.CALIBRATION)
                return
            commands = {
                "vibration": (
                    Page.VIBRATION_CALIBRATING,
                    "G28\nSHAPER_CALIBRATE",
                    1200.0,
                ),
                "pid": (
                    Page.PID_CALIBRATING,
                    "PID_CALIBRATE HEATER=extruder TARGET=200\n"
                    "PID_CALIBRATE HEATER=heater_bed TARGET=60",
                    1800.0,
                ),
            }
            if action == "gantry":
                if self.state.has_quad_gantry_level:
                    script = "G28\nQUAD_GANTRY_LEVEL"
                elif self.state.has_z_tilt:
                    script = "G28\nZ_TILT_ADJUST"
                else:
                    self.state.messages.info("No gantry leveling configured", "Calibration")
                    self.show_page(Page.CALIBRATION)
                    return
                progress, timeout = Page.AUTO_LEVELING, 1200.0
            else:
                progress, script, timeout = commands[action]
            self.show_page(progress)
            progress_started = True
            ok = await self.moonraker.gcode(script, timeout=timeout)
            if ok and self.state.klippy_state != "ready":
                ok = False
            if ok:
                self.calibration.mark_success(action)
            else:
                self.state.messages.error("Calibration failed", "Calibration")
            self.return_page()
        except Exception:
            log.exception("calibration action failed: %s", action)
            self.state.messages.error("Calibration failed", "Calibration")
            if progress_started:
                self.return_page()
            else:
                self.show_page(Page.CALIBRATION)
        finally:
            self._calibration_task = None

    async def _sync_print_thumbnail(self, filename: str) -> None:
        thumbnail = None
        metadata: dict = {}
        footprint = None
        try:
            thumbnail, metadata = await self.file_browser.load_print_thumbnail(filename)
        except Exception as exc:
            log.debug("panel: print thumbnail unavailable %s: %s", filename, exc)
        try:
            footprint = await self.file_browser.load_print_footprint(filename)
        except Exception as exc:
            log.debug("panel: print footprint unavailable %s: %s", filename, exc)
        if self.state.filename == filename:
            self.state.print_thumbnail = thumbnail
            try:
                self.state.print_object_height = float(metadata.get("object_height") or 0.0)
            except (TypeError, ValueError):
                self.state.print_object_height = 0.0
            try:
                self.state.print_layer_height = float(metadata.get("layer_height") or 0.0)
            except (TypeError, ValueError):
                self.state.print_layer_height = 0.0
            self.state.print_material = str(metadata.get("filament_type") or "")
            if footprint is not None:
                self.state.print_object_min = (footprint[0], footprint[2])
                self.state.print_object_max = (footprint[1], footprint[3])
            else:
                self.state.print_object_min = (0.0, 0.0)
                self.state.print_object_max = (0.0, 0.0)
        self._print_thumb_task = None

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            self._sync_panel_session()
            self._sync_theme()
            filename = self.state.filename
            if not filename:
                if self._print_thumb_for:
                    self._print_thumb_for = ""
                    self.state.print_thumbnail = None
            elif filename != self._print_thumb_for and (
                self._print_thumb_task is None or self._print_thumb_task.done()
            ):
                previous = self._print_thumb_for
                self._print_thumb_for = filename
                self.state.print_thumbnail = None
                self.state.print_object_height = 0.0
                self.state.print_layer_height = 0.0
                self.state.print_material = ""
                self.state.print_object_min = (0.0, 0.0)
                self.state.print_object_max = (0.0, 0.0)
                if previous:
                    self.state.print_mesh_min = (0.0, 0.0)
                    self.state.print_mesh_max = (0.0, 0.0)
                task = asyncio.create_task(self._sync_print_thumbnail(filename))
                self._print_thumb_task = task
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)
            record_sample = getattr(self.main, "record_sample", None)
            if record_sample is not None:
                record_sample()
            if getattr(self.panel, "splash_active", False):
                update = getattr(self.panel, "update_splash", None)
                if update is not None:
                    update()
            self.state.messages.tick(time.monotonic())
            self._sync_plr()
            self._sync_overlays()
            if self._overlay_active():
                continue
            if self.state.filament_error:
                if self._current_page != Page.FILAMENT_ERROR:
                    self.show_page(Page.FILAMENT_ERROR)
                continue
            if self.state.move_error:
                if self._current_page != Page.MOVE_ERROR:
                    self.show_page(Page.MOVE_ERROR)
                continue
            if (
                self._last_print_state in ("printing", "paused")
                and self.state.print_state in ("complete", "cancelled")
            ) or (
                self._current_page == Page.STOPPING
                and self.state.print_state not in ("printing", "paused")
            ):
                if self._current_page != Page.PRINT_FINISH:
                    self.show_page(Page.PRINT_FINISH)
                self._last_print_state = self.state.print_state
                self._update_screen(self._current_screen())
                continue
            self._last_print_state = self.state.print_state
            if self._current_page == Page.HOMING:
                if (
                    time.monotonic() - self.move.homing_started >= 1.5
                    and self.state.idle_state != "Printing"
                ):
                    self.show_page(Page.MOVE)
                continue
            if self.state.klippy_state == "ready":
                if self.state.print_state in ("printing", "paused") and self._current_page in (
                    None,
                    Page.STARTING,
                    Page.MAIN,
                ):
                    self._plr_resume_pending = False
                    self.show_page(Page.PRINTING)
                elif (
                    self.state.print_state not in ("printing", "paused")
                    and self._current_page == Page.PRINTING
                    and time.monotonic() >= self._print_start_until
                ):
                    if not (self._plr_resume_pending and time.monotonic() < self._plr_resume_until):
                        self._plr_resume_pending = False
                        self.show_page(Page.MAIN)
                if self._current_page in (None, Page.STARTING):
                    if self.plr.pending_prompt(self.state):
                        target = Page.IF_REPRINT
                    else:
                        target = Page(self.start_page) if self.start_page is not None else Page.MAIN
                    self.show_page(target)
                self._update_screen(self._current_screen())
            else:
                if self._current_page in (None, Page.MAIN, Page.STARTING):
                    self.show_page(Page.STARTING)

    def _sync_plr(self) -> None:
        if self.state.fake_print or self.state.dry_run:
            self.plr.detect(self.state)
            return
        for script in self.plr.sync(self.state):
            self.run_gcode(script)

    def _sync_overlays(self) -> None:
        prompt = self.state.prompt
        message = self.state.messages.current
        if prompt.visible:
            if self.message_overlay.active:
                self.message_overlay.clear()
            if not self.prompt_overlay.active or self.prompt_overlay.revision != prompt.revision:
                self.prompt_overlay.draw(prompt)
            self._display_page = None
            return
        if self.prompt_overlay.active:
            self.prompt_overlay.clear()
            if self.message_overlay.active:
                self.message_overlay.clear()
            self._redraw_current()
        if message is not None and message.severity == "info" and is_layer_message(message.text):
            if self.message_overlay.active:
                self.message_overlay.clear()
                self._redraw_current()
            return
        if (
            self._current_page == Page.PRINTING
            and message is not None
            and message.severity != "error"
        ):
            if self.message_overlay.active:
                self.message_overlay.clear()
                self._redraw_current()
            self.printing.show_message(message.text, message.source)
            self._print_message_active = True
            return
        if self._print_message_active and self._current_page != Page.PRINTING:
            self._print_message_active = False
        if message is not None:
            inline = self.message_overlay.can_inline(message)
            if (
                inline
                and self._current_page == Page.MOVE
                and time.monotonic() - getattr(self.move, "homing_started", 0.0) < 30.0
            ):
                return
            if not self.message_overlay.active or self.message_overlay.revision != message.revision:
                if self.message_overlay.active and not self.message_overlay.inline and inline:
                    self._redraw_current()
                self.message_overlay.draw(message, inline=inline)
                if not inline:
                    self._display_page = None
        elif self.message_overlay.active:
            self.message_overlay.clear()
            self._redraw_current()
            self._overlay_touch_guard_until = time.monotonic() + 0.3

    def _update_screen(self, screen: Optional[Screen]) -> None:
        if screen is None:
            return
        screen.update()
        message = self.state.messages.current
        if self.message_overlay.active and self.message_overlay.inline and message is not None:
            self.message_overlay.draw(message, inline=True)

    def _overlay_active(self) -> bool:
        return self.prompt_overlay.active or (
            self.message_overlay.active and not self.message_overlay.inline
        )

    def _redraw_current(self) -> None:
        if self._current_page is not None:
            self._display_page = None
            current = self._current_page
            self._current_page = None
            self.show_page(current)

    def _current_screen(self) -> Optional[Screen]:
        if self._current_page is None:
            return None
        return self._screens.get(self._current_page)
