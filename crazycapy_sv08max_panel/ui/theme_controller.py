"""Theme selection, palette, UI-file settings and reload handling."""

from __future__ import annotations

import logging
from typing import Callable, Dict, List, Optional

from .. import themes
from ..chamber import normalize_selection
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
from ..moonraker.state import PrinterState
from ..screens.base import Screen
from ..theme import set_heat_palette
from .palette_panel import PalettePanel

log = logging.getLogger(__name__)


class ThemeController:
    def __init__(
        self,
        config: Config,
        state: PrinterState,
        panel,
        rebuild_screens: Callable[[], None],
        redraw_current: Callable[[], None],
    ) -> None:
        self.config = config
        self.state = state
        self.panel = panel
        self._rebuild_screens = rebuild_screens
        self._redraw_current = redraw_current
        self._default_language = config.ui.language
        self._default_ignored_errors = list(config.ui.ignored_errors)
        self.ignored_errors = list(self._default_ignored_errors)
        self.theme = "stock"
        self.note: Optional[str] = None
        self.fallbacks: Dict[str, str] = {}
        self.file_mtime: Optional[int] = None

        path = self.config.ui.theme_file
        self.apply_file_settings(path)
        loaded = load_theme_file(path)
        self.theme, self.note = themes.resolve_theme_info(loaded or config.ui.theme)
        state.ui_theme = self.theme
        state.chamber_selection = load_chamber_display(path)
        ensure_ui_settings_file(
            path,
            theme=self.theme,
            chamber_display=state.chamber_selection,
            language=config.ui.language,
            ignored_errors=self.ignored_errors,
        )
        self.file_mtime = theme_file_mtime(path)
        self.apply_palette()

    def apply_file_settings(self, path: str) -> None:
        language = load_language_file(path)
        self.config.ui.language = language if language is not None else self._default_language
        self.state.language = self.config.ui.language
        ignored = load_ignored_errors_file(path)
        self.ignored_errors = (
            list(ignored) if ignored is not None else list(self._default_ignored_errors)
        )
        self.state.messages.configure(self.ignored_errors, self.config.ui.error_auto_dismiss_sec)

    def apply_palette(self) -> None:
        themes.set_active_theme(self.theme)
        if isinstance(self.panel, PalettePanel):
            self.panel.set_color_map(themes.load_theme_color_map(self.theme))
        set_heat_palette(themes.load_heat_palette(self.theme))

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.apply_palette()
        self._rebuild_screens()
        self._redraw_current()

    def set_theme(self, theme: str) -> None:
        selected, note = themes.resolve_theme_info(theme)
        self.state.ui_theme = selected
        self.note = note
        if selected != self.theme:
            self.apply_theme(selected)
        path = self.config.ui.theme_file
        if save_theme_file(path, selected):
            self.file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save theme to %s", path)

    def set_chamber_display(self, selection: object) -> None:
        normalized = normalize_selection(selection)
        self.state.chamber_selection = normalized
        path = self.config.ui.theme_file
        if save_chamber_display(path, normalized):
            self.file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save chamber display to %s", path)

    def set_language(self, language: str) -> None:
        value = str(language).strip()
        if not value:
            return
        self.config.ui.language = value
        self.state.language = value
        path = self.config.ui.theme_file
        if save_language_file(path, value):
            self.file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save language to %s", path)

    def set_ignored_errors(self, errors: List[str]) -> None:
        normalized = [
            str(item).strip() for item in errors if isinstance(item, str) and item.strip()
        ]
        self.ignored_errors = normalized
        self.state.messages.configure(normalized, self.config.ui.error_auto_dismiss_sec)
        path = self.config.ui.theme_file
        if save_ignored_errors_file(path, normalized):
            self.file_mtime = theme_file_mtime(path)
        else:
            log.warning("panel: could not save ignored errors to %s", path)

    def sync(self) -> None:
        path = self.config.ui.theme_file
        mtime = theme_file_mtime(path)
        if mtime != self.file_mtime:
            self.file_mtime = mtime
            loaded = load_theme_file(path)
            self.state.ui_theme = loaded if loaded is not None else self.config.ui.theme
            self.state.chamber_selection = load_chamber_display(path)
            self.apply_file_settings(path)
        requested = self.state.ui_theme or self.config.ui.theme
        if requested == self.theme:
            return
        selected, note = themes.resolve_theme_info(requested)
        self.note = note
        if selected != self.state.ui_theme:
            self.state.ui_theme = selected
        if selected != self.theme:
            self.apply_theme(selected)

    def page_log_info(self, screen: Optional[Screen]) -> tuple[str, Optional[str]]:
        fallback = self.fallbacks.get(type(screen).__name__) if screen is not None else None
        theme = "stock" if fallback else self.theme
        notes: list[str] = []
        if self.note:
            notes.append(self.note)
        if fallback:
            notes.append(fallback)
        note = "; ".join(dict.fromkeys(notes)) if notes else None
        return theme, note
