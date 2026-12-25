---
name: create-theme
description: Use when adding a new UI theme or overriding a page under crazycapy_sv08max_panel/themes/<theme>/<page>.py, including theme selection, fallbacks, canvas drawing hints, config persistence, and tests.
---

# Create a panel theme

Themes override individual stock screens. The stock implementation always lives
in `crazycapy_sv08max_panel/screens/<module>.py`; a theme only adds the page
modules it wants to change.

## Layout

```text
crazycapy_sv08max_panel/
├── screens/
│   ├── main.py              # stock MainScreen (page 10)
│   ├── move.py              # stock MoveScreen
│   └── ...
└── themes/
    ├── __init__.py          # discovery + loader
    └── dark/
        ├── __init__.py      # explicit package marker
        └── main.py          # custom canvas MainScreen (page 1)
```

- One directory per theme: `themes/<theme>/`. Use letters, digits and `_`
  (lowercase recommended). `stock` is reserved and means “use `screens/`”.
- Add an empty/docstring `__init__.py` in every theme directory. Namespace
  packages work without it, but explicit regular packages are safer for
  packaging/tools and clearer for contributors.
- Override a page by adding `<module>.py` with the same module name and class
  name as stock, e.g. `themes/dark/main.py` exports `MainScreen` to override
  `screens/main.py`.
- Themes are discovered from folder names automatically; the Theme page and
  config comment update without a registry change.
- Put shared non-page helpers in `themes/<theme>/common/` (for example
  `style.py`, `heaters.py`, `nav.py`) so page override files stay visually
  separate. The loader only looks for page modules directly in
  `themes/<theme>/`.
- Optional Klipper/Moonraker popup theming: add
  `themes/<theme>/common/overlays.py` exporting `OVERLAY_STYLE = OverlayStyle(...)`
  using `ui.overlay_style.OverlayStyle`. Stock defaults to the same canvas
  toast/modal behavior with `STOCK_OVERLAY_STYLE`; themes override the palette
  (and may set `compact_canvas`/`inline_toast` false for a different style).
  Short auto-dismissing messages (up to 6 wrapped lines) draw as a bottom toast
  over the current page without a source prefix; persistent or longer popups
  use the full-screen modal with the source in the title.
  A 300 ms touch-through guard protects against pressing a button just as an
  overlay disappears. Modal severity styles default to the palette's
  info/warning/error color as a border; themes can set `info_modal`,
  `warning_modal` and `error_modal` with `OverlaySeverityStyle(accent, panel,
  border, body, border_width)` for distinct header/body tints and borders.

- Prefer subclassing the stock screen class in theme overrides and reusing its
  `handle_component`/`handle_slider`/action helpers; override only drawing and
  touch handling so behavior stays shared and disk/code size stays small.

## Screen contract

- Match the stock constructor:
  - most pages: `(panel, state)`
  - stateless pages: `(panel)`
  - main: `(panel, state, ui, display_page=...)`
  - theme selector: `(panel, state, display_page=1)`
- Keep `page = Page.<LOGICAL>` from the stock class or a new unused `Page`
  value in `compat/sv08max/pages.py`.
- Set `display_page` only when the physical TFT page differs from `page.value`
  (e.g. custom canvas pages use `display_page=1`; stock main uses page 10).
- Implement `reset()`, `update()`, `handle_component()`, `handle_slider()`;
  add `handle_touch(event, ctx)` for raw canvas touch pages.
- `reset()` runs when navigating to the page: clear drawn/cache flags so the
  first `update()` redraws.
- `update()` runs every 0.5 s while current. Draw chrome once, then send only
  changed values/text (use `TftWriter` or your own cache). Do not fill the
  whole screen on every tick unless the page genuinely needs it.
- Use `ScreenContext` for actions: `show_page`, `return_page`, `run_gcode`,
  `start_calibration`, `switch_to_stock`, `set_keypad_target`, `set_theme`.
  Do not import or reach into `App` internals.
- From `themes/<theme>/<module>.py`, relative imports need three dots to reach
  the package root:
  `from ...screens.base import ScreenContext`,
  `from ...screens.fan import FanScreen as StockFanScreen`.
  Subclass stock screens for small changes or write a full replacement.

## Canvas page hints

- Custom canvas pages draw on stock page 1 (`config.panel.canvas_page`, default
  1) and receive raw `TouchEvent`s; only act when `event.pressed` is true.
- Hide the stock page-1 `t0` object with `visibility("t0", 0)` before drawing.
- Screen is 480×272. Use helpers from `ui/draw.py`: `fill`, `line`, `circle`,
  `filled_circle`, `text`, `text_font`, `wrap_lines`. Colours are RGB565 via
  `theme.rgb565(...)`.
- Keep layout constants near the top of the module and explicit touch hotspots
  (see `themes/dark/main.py` and `screens/theme_select.py`).
- Text sent to the TFT must be ASCII-safe; draw helpers sanitize it, but avoid
  relying on wide Unicode/emoji.
- Never hardcode printer names, hostnames, temperatures, Wi-Fi names or model
  state. Read from `PrinterState`/config and feature-detect optional state.
- No blocking I/O, network calls, subprocesses, or sleeps in `update()`.

## Resolution, fallback and logging

- `themes/__init__.py` provides `available_themes()`, `normalize_theme()`,
  `resolve_theme_info()` and `load_screen_class()`.
- Resolution per page: `themes/<selected>/<module>.py`, else
  `screens/<module>.py`.
- Missing override is normal and silently uses stock. Constructor/import
  failures in an override also fall back to stock instead of crashing the app.
  Normal pages log:
  - `panel: page -> 10 "dark"` (override loaded)
  - `panel: page -> 48 "stock" (no "dark" version)` (no override)
  - import/missing class: `panel: page -> 10 "stock" ("dark/main" import failed)`
- Bad/unknown theme config resolves to `stock` with a note on the page line.

## Selection and config

- Themes are chosen in-app at **Setup → Theme** (`screens/theme_select.py`,
  calls `ctx.set_theme(name)`). Changing theme rebuilds screens and redraws the
  current page.
- Persisted in `/home/sovol/printer_data/config/crazycapy-sv08max-panel.cfg`
  (or `[ui] theme_file` path / `CRAZYCAPY_SV08MAX_PANEL_THEME_FILE` override):
  ```toml
  [ui]
  # Available themes: stock, dark
  theme = "dark"
  ```
- The app updates the file atomically with a top warning header (the app also
  edits this file), the generated `# Available themes:` comment, preserves
  other sections/comments, and reloads on external mtime changes. Default is
  `dark`; explicit `stock` forces stock everywhere. Avoid editing in the app
  and the file simultaneously; reload before manual edits.

## Adding a theme — checklist

1. Create `themes/<name>/__init__.py`.
2. Add only the page overrides needed, e.g. `themes/<name>/move.py`.
3. Test on desktop:
   - import the class from
     `crazycapy_sv08max_panel.themes.<name>.<module>`;
   - test rendering/touch/state transitions with `FakePanel`;
   - test theme lookup/fallback and that tests never read/write the real
     `~/printer_data/config/crazycapy-sv08max-panel.cfg` (use a temp
     `theme_file` or env override).
4. Run from repo root:
   ```bash
   python3 -m unittest discover -s tests
   ruff check .
   mypy crazycapy_sv08max_panel
   ```
5. Deploy to printer dev checkout and verify with `sudo tools/test-panel.sh`
   (see `skills/deploy-and-test/SKILL.md`). Check log line shows expected page
   theme/fallback and navigate back and forth to verify `reset()` redraws.
6. Keep changes local; commit/push/PR only when explicitly asked.
