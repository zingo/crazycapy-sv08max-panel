"""Shared contracts for compatibility screens."""

from __future__ import annotations

from typing import Protocol

from ..compat.sv08max.pages import Page


class ScreenContext(Protocol):
    def show_page(self, page: Page) -> None: ...

    def return_page(self) -> None: ...

    def run_gcode(self, script: str) -> None: ...

    def resume_plr(self) -> None: ...

    def cancel_plr_prompt(self) -> None: ...

    def request_files(self, tab: int, page: int) -> None: ...

    def request_file_detail(self, entry: object) -> None: ...

    def delete_file(self, entry: object) -> None: ...

    def copy_and_print_file(self, entry: object) -> None: ...

    def start_calibration(self, action: str) -> None: ...

    def switch_to_stock(self) -> None: ...

    def set_keypad_target(self, heater: str, range_key: str, label: str) -> None: ...

    def set_theme(self, theme: str) -> None: ...

    def set_language(self, language: str) -> None: ...

    def set_chamber_display(self, selection: object) -> None: ...

    def start_wifi_connect(self, ssid: str, password: str) -> None: ...


class Screen(Protocol):
    page: Page

    def reset(self) -> None: ...

    def update(self) -> None: ...

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool: ...

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool: ...


class BaseScreen:
    page: Page

    def reset(self) -> None:
        pass

    def update(self) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
