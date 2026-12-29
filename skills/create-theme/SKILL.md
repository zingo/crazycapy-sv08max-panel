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
    ├── __init__.py          # discovery + metadata/page loader
    ├── shared/              # shared helpers used by canvas themes
    │   ├── coordinate_cube.py
    │   ├── print_preview.py
    │   ├── move_glyphs.py
    │   ├── thermal_graph.py
    │   ├── custom_common.py # base classes + heater readouts
    │   └── touch.py         # pressed-action touch helper
    ├── dark/                # base custom canvas theme
    │   ├── __init__.py
    │   ├── main.py
    │   └── ...
    └── industrial/          # derived theme example
        ├── theme.py         # BASE, PALETTE, COLOR_MAP, HEAT_PALETTE
        ├── common/nav.py    # optional theme navigation override
        ├── main.py
        └── printing.py
```

- One directory per theme: `themes/<theme>/`. Use letters, digits and `_`
  (lowercase recommended). `stock` is reserved and means “use `screens/`”.
- Add an empty/docstring `__init__.py` in every theme directory. Namespace
  packages work without it, but explicit regular packages are safer for
  packaging/tools and clearer for contributors.
- Override a page by adding `<module>.py` with the same module name and class
  name as stock, e.g. `themes/dark/main.py` exports `MainScreen` to override
  `screens/main.py`.
- Derived themes should define `theme.py` and do **not** need to copy any page
  files they do not want to change:
  ```python
  BASE = "dark"          # inherit missing pages/overlays from this theme
  PALETTE = {"accent": rgb565(...)}  # partial overrides merge with base
  COLOR_MAP = {dark.BG: rgb565(...)} # extra/overlay colors to recolor
  HEAT_PALETTE = {"off": rgb565(...)} # HeatPalette or partial field mapping
  ```
  `PALETTE`, `COLOR_MAP` and `HEAT_PALETTE` are optional and merge with the base
  chain (ending at stock/dark defaults). Inherited Dark pages are recolored at
  the panel boundary by `PalettePanel`, which rewrites color arguments in
  `fill`/`line`/`draw`/`cir`/`cirs`/`xstr` and `.pco`/`.bco` commands.
  In custom theme pages use `P = load_theme_palette("industrial")` (or package name)
  or import the resolved palette through `themes/__init__.py`; the current
  `HEAT_PALETTE` is applied globally by the app so `heat_color()` and
  `target_color()` follow the selected theme automatically.
  Import any page/overlay of the base theme if useful; only add overrides for
  layout/behavior that genuinely differs.
- Themes are discovered from folder names automatically; the Theme page and
  config comment update without a registry change.
- Put shared non-page helpers in `themes/<theme>/common/` (for example
  `style.py`, `heaters.py`, `nav.py`) so page override files stay visually
  separate. The loader only looks for page modules directly in
  `themes/<theme>/`.
- Shared canvas primitives live in `themes/shared/`: `CoordinateCube` / `PrintPreview` for 3D views, `ThermalGraph` for history plots, move/button glyphs, and `TouchActionMixin` for pressed-action screens. Use them instead of copying layout/redraw logic.
- Thermal history graphs should reuse `themes/shared/thermal_graph.py` (`ThermalGraph`)
  so custom Main/Printing pages get the same incremental 30-minute updates as
  Dark instead of repainting the whole graph each tick. Shared canvas pages can
  also set palette fields such as `TempSetupPalette.back_label` (defaults to
  `BACK`; the keypad page also has a top-left Back button for non-Stock themes).
- Optional navigation theming: add `themes/<theme>/common/nav.py` exporting the
  sidebar interface (`draw_sidebar`, `nav_hotspots`, `redraw_nav_button`,
  `hit_nav`, `activate_nav`, `draw_nav_button`, `nav_index`). The app sets the
  active theme before building screens; `themes/dark/common/nav.py` dispatches
  to the active theme's module and falls back to `nav_base.py` otherwise. Theme
  nav modules can reuse `themes/dark/common/nav_base.py` for `NAV_BUTTONS`,
  `NAV_PAGES`, geometry, and `_ICON_BITMAPS`. The default sidebar slots are
  `x=4..56`, `y=8/72/136/200`, `h=58`; the pages using it are `main`, `move`,
  `settings`, `language`, `about`, `calibration`, `wifi_setup`, `filament`.
  Restyling the rail is drop-in; moving it outside the left 62 px column also
  requires overriding/reflowing those pages' layouts. See `themes/industrial/common/nav.py`
  (bottom numbered tabs) and `themes/industrial/{move,settings,language,about,calibration,wifi_setup,filament}.py`
  for the reflowed pages and relocated Back button.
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

- Prefer subclassing the stock or base screen class in theme overrides and
  reusing its `handle_component`/`handle_slider`/action helpers; override only
  drawing and touch handling so behavior stays shared and disk/code size stays
  small. `themes/shared/custom_common.py` holds shared helpers and base classes
  for derived custom Main/Printing pages (heater readouts, thermal graph,
  hotspots, buttons).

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
- Resolution per page: `themes/<selected>/<module>.py`, else the selected
  theme's `BASE` chain (e.g. `themes/dark/<module>.py`), else
  `screens/<module>.py`. The same base fallback applies to
  `common/overlays.py` and `theme.py` metadata; partial `PALETTE`,
  `COLOR_MAP` and `HEAT_PALETTE` values inherit from their base.
- Missing override is normal and silently uses the base (or stock). Constructor/import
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
3. For a derived theme, start with only `theme.py` (`BASE = "dark"`) and add
   custom `main.py`/`printing.py` only if the layout should differ; verify
   `load_theme_color_map()`/`load_heat_palette()`/`load_theme_palette()`.
4. Test on desktop:
   - import the class from
     `crazycapy_sv08max_panel.themes.<name>.<module>`;
   - test rendering/touch/state transitions with `FakePanel`, including
     inherited pages wrapped in `PalettePanel` with the theme color map;
   - test theme lookup/fallback and that tests never read/write the real
     `~/printer_data/config/crazycapy-sv08max-panel.cfg` (use a temp
     `theme_file` or env override).
5. Run from repo root:
   ```bash
   python3 -m unittest discover -s tests
   ruff check .
   mypy crazycapy_sv08max_panel
   ```
6. Deploy to printer dev checkout and verify with `sudo tools/test-panel.sh`
   (see `skills/deploy-and-test/SKILL.md`). Check log line shows expected page
   theme/fallback and navigate back and forth to verify `reset()` redraws.
7. Keep changes local; commit/push/PR only when explicitly asked.
