"""Application loop: panel events, Moonraker state, compatibility screens."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import subprocess
import time
from typing import Any, Dict, List, Optional, Union, cast

from ..compat.sv08max.pages import Page, describe_component
from ..config import (
    Config,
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
from .files_controller import FilesController
from .palette_panel import PalettePanel
from .print_controller import PrintController
from .screen_factory import build_screens
from .theme_controller import ThemeController

log = logging.getLogger(__name__)
RUN_GCODE_TIMEOUT = 120.0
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
    main: Any
    prompt_overlay: Any
    message_overlay: Any
    wifi: Any
    network_ui: Any
    wifi_list: Any
    wifi_scanning: Any
    wifi_keyboard: Any
    wifi_connecting: Any
    wifi_succeed: Any
    wifi_failed: Any
    wifi_dialog: Any
    calibration: Any
    auto_leveling: Any
    vibration_calibrating: Any
    pid_calibrating: Any
    saving: Any
    settings: Any
    language: Any
    about: Any
    fan: Any
    printing: Any
    operate: Any
    move: Any
    move_error: Any
    homing: Any
    stopping: Any
    finish: Any
    filament: Any
    filament_tools: Any
    filament_error: Any
    pause_tip: Any
    stop_confirm: Any
    plr_prompt: Any
    keypad: Any
    chamber_tip: Any
    theme_select: Any
    temp_setup: Any
    files_screen: Any
    _screens: Dict[Page, Screen]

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
        self._tasks: set[asyncio.Task] = set()
        self._current_page: Optional[Page] = None
        self._display_page: Optional[int] = None
        self._panel_session = getattr(self.panel, "session", 0)
        self._overlay_touch_guard_until = 0.0
        self._switching_to_stock = False
        self._last_print_state = state.print_state
        self._page_stack: list[Page] = []
        self._print_message_active = False
        self._calibration_task: Optional[asyncio.Task] = None
        self._wifi_task: Optional[asyncio.Task] = None
        self.plr = PlrController()
        self._plr_resume_pending = False
        self._plr_resume_until = 0.0

        self._theme_controller = ThemeController(
            config, state, self.panel, self._build_screens, self._redraw_current
        )
        self._build_screens()
        self._print_controller = PrintController(
            state,
            self.file_browser,
            self.moonraker,
            self.plr,
            self.spawn_task,
            lambda *args, **kwargs: self.show_page(*args, **kwargs),
            lambda script: self.run_gcode(script),
        )
        self._files_controller = FilesController(
            self.file_browser,
            state,
            self.spawn_task,
            lambda: self._current_page,
            lambda: self._current_screen(),
            lambda: self.files_screen,
            lambda screen: self._update_screen(screen),
            lambda script: self.run_gcode(script),
            lambda *args, **kwargs: self.show_page(*args, **kwargs),
            self._print_controller.note_print_start,
        )

    def _build_screens(self) -> None:
        built, page_screens = build_screens(
            self.panel,
            self.state,
            self.config,
            self.file_browser,
            self._theme_controller.theme,
            self._theme_controller.fallbacks,
        )
        for name, screen in built.items():
            setattr(self, name, screen)
        self._screens = page_screens

    def spawn_task(self, coro) -> Optional[asyncio.Task]:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            coro.close()
            return None
        task = loop.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    @property
    def _theme(self) -> str:
        return self._theme_controller.theme

    @property
    def _theme_fallbacks(self) -> Dict[str, str]:
        return self._theme_controller.fallbacks

    @property
    def _stop_task(self) -> Optional[asyncio.Task]:
        return self._print_controller.stop_task

    def current_theme(self) -> str:
        return self._theme_controller.theme

    def set_theme(self, theme: str) -> None:
        self._theme_controller.set_theme(theme)

    def set_chamber_display(self, selection: object) -> None:
        self._theme_controller.set_chamber_display(selection)

    def _apply_file_settings(self, path: str) -> None:
        self._theme_controller.apply_file_settings(path)

    def set_language(self, language: str) -> None:
        self._theme_controller.set_language(language)

    def set_ignored_errors(self, errors: List[str]) -> None:
        self._theme_controller.set_ignored_errors(errors)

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
        self._theme_controller.sync()

    def _page_log_info(self, screen: Optional[Screen]) -> tuple[str, Optional[str]]:
        return self._theme_controller.page_log_info(screen)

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

    def request_files(self, tab: int, page: int) -> None:
        self._files_controller.request_files(tab, page)

    def request_file_detail(self, entry: object) -> None:
        self._files_controller.request_file_detail(entry)

    def delete_file(self, entry: object) -> None:
        self._files_controller.delete_file(entry)

    def copy_and_print_file(self, entry: object) -> None:
        self._files_controller.copy_and_print_file(entry)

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
        self._print_controller.note_print_start()
        self.show_page(Page.PRINTING)

    def cancel_plr_prompt(self) -> None:
        self.plr.detect(self.state)
        for script in self.plr.clear_prompt():
            self.run_gcode(script)
        self.show_page(Page.MAIN)

    def cancel_print(self) -> None:
        self._print_controller.cancel_print()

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
        self._log_page(page, screen)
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
        self.spawn_task(self.moonraker.gcode(script, timeout=RUN_GCODE_TIMEOUT))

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
        self._wifi_task = self.spawn_task(self._run_wifi_connect(ssid, password))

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
        self._calibration_task = self.spawn_task(self._run_calibration(action))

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

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            self._sync_panel_session()
            self._sync_theme()
            self._print_controller.sync_thumbnail()
            self._sync_activity()
            if self._sync_route():
                continue

    def _sync_activity(self) -> None:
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

    def _sync_route(self) -> bool:
        if self._overlay_active():
            return True
        if self.state.filament_error:
            if self._current_page != Page.FILAMENT_ERROR:
                self.show_page(Page.FILAMENT_ERROR)
            return True
        if self.state.move_error:
            if self._current_page != Page.MOVE_ERROR:
                self.show_page(Page.MOVE_ERROR)
            return True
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
            return True
        self._last_print_state = self.state.print_state
        if self._current_page == Page.HOMING:
            if (
                time.monotonic() - self.move.homing_started >= 1.5
                and self.state.idle_state != "Printing"
            ):
                self.show_page(Page.MOVE)
            return True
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
                and self._print_controller.can_leave_printing()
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
        elif self._current_page in (None, Page.MAIN, Page.STARTING):
            self.show_page(Page.STARTING)
        return False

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
        writes = getattr(self.panel, "write_count", None)
        screen.update()
        message = self.state.messages.current
        if (
            self.message_overlay.active
            and self.message_overlay.inline
            and message is not None
            and (writes is None or getattr(self.panel, "write_count", writes) != writes)
        ):
            self.message_overlay.draw(message, inline=True)

    def _overlay_active(self) -> bool:
        return self.prompt_overlay.active or (
            self.message_overlay.active and not self.message_overlay.inline
        )

    def _log_page(self, page: Page, screen: Optional[Screen]) -> None:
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

    def _redraw_current(self) -> None:
        page = self._current_page
        if page is None:
            return
        screen = self._screens.get(page)
        display_page = (
            getattr(screen, "display_page", page.value)
            if screen is not None
            else page.value
        )
        if display_page != self._display_page:
            if not self.panel.send(page_command(display_page)):
                return
            self._display_page = display_page
        self._log_page(page, screen)
        if screen is None:
            return
        screen.reset()
        if page == Page.FILES:
            self.request_files(self.files_screen.tab, self.files_screen.page_index)
        self._update_screen(screen)

    def _current_screen(self) -> Optional[Screen]:
        if self._current_page is None:
            return None
        return self._screens.get(self._current_page)
