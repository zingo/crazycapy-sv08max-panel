# AGENTS.md — CrazyCapy SV08 Max Panel

Guidance for AI agents working in this repository. Keep this file in sync as the
project grows, and add reusable skills under `skills/` as we discover them.

## Project

A shareable **Python client for the stock Sovol SV08 Max 4.3" TJC panel**,
driven through Moonraker. It replaces the original Sovol `makerbase-client` /
`zhongchuang_klipper` while keeping the stock panel usable.

- Repo: https://github.com/zingo/crazycapy-sv08max-panel
- License: **MIT** (`LICENSE`)
- Plan/spec: `PLAN.md`
- Target: Sovol SV08 Max (SPI-XI host, Debian 11 Bullseye, aarch64)
- Panel: **TJC4827X243_011C**, 480×272, 16 MB flash, `/dev/ttyS4` @ 115200 8N1
- Integration: **Moonraker** only. This is a standalone service, not a Klipper
  plugin.
- Compatibility goal: a nice, responsive stock-panel experience on:
  - latest mainline Klipper + Moonraker;
  - the stock Sovol Klipper + Moonraker;
  - either stack **with or without** `Demon_Klipper_Essentials_Unified` macros.
- Treat Demon macros as optional: never require them. Prefer standard
  Klipper/Moonraker objects and feature-detect optional extras.
- Status: **compatibility mode implemented** — serial/TJC, Moonraker
  client/state, main page, temperature keypad, move/jog/homing, printing,
  operate, filament, Wi-Fi/IP, fan/LED, and message overlays; on-printer tested.

### Supported hardware / scope

- **v1 target:** Sovol SV08 Max stock **TJC4827X243_011C** (480×272, TJC).
- **Not this stack:** SV08 and Zero stock LCD + rotary-knob screens; the M1D's
  5" Linux RGB/DSI display (Klipper + Mainsail → KlipperScreen/HelixScreen);
  optional 5" HDMI KlipperScreens.
- Keep the **core generic** (TJC protocol, serial, Moonraker, state, UI
  primitives) and put printer/page mappings in `compat/sv08max/`.
- Keep the product/repo name `crazycapy-sv08max-panel` for v1. A future
  `klipper-tjc-panel` / `tjc-panel` can add other TJC4827X243-based printers
  with different page maps/TFTs. Avoid “Sovol panel” as a broad name.

## Current state

- `PLAN.md` — full spec: panel facts, feature inventory, Moonraker mapping,
  architecture, milestones, security, licensing.
- `docs/developer.md` — optional local TFT decompile/page-map workflow.
- `LICENSE` — MIT.
- Python package `crazycapy_sv08max_panel/` with protocol/serial/Moonraker/state/main page.
- `tests/` — 378 unit tests (protocol parser/encoding, state merge/ranges,
  compat mapping, themes/screens, overlay/app behavior).
- `requirements.txt`, `pyproject.toml`, `install.sh`, `systemd/`, config example.
- CI runs unit tests, Ruff, and Mypy on Python 3.9 and 3.12; on-printer
  verification uses `tools/test-panel.sh`.

## Strategy

1. **Compatibility mode first (v1):** Python rewrite that reuses the stock TFT
   pages/objects. No flashing, no canvas.
   - Vendor page IDs/object names live in `compat/sv08max/`.
   - Component events: `0x65` (page/widget/event), `0x70` (Wi-Fi keyboard),
     `0x71` (slider/numeric set).
   - Update existing objects: `.txt`, `.val`, `.picc`, `.pco`, `vis`, `tsw`.
2. **Canvas mode (in use for custom Main):** stock page 1
   (`TJC_PAGE_STARTING`) as canvas, `sendxy=1`, raw `0x67` touch; page 10
   (`MAIN`) + fill as fallback.
3. **Custom TFT (future):** MIT Slate `none_10` or Apache-2.0 KlipperLCD HMI,
   recompiled for `TJC4827X243_011C`. Keep the stock TFT as rollback.

## Proven panel facts

- `bkcmd=3` → `0x01 FF FF FF` (ack).
- `page 1` = `TJC_PAGE_STARTING`; `page 10` = `TJC_PAGE_MAIN`.
- `sendxy=1` → raw touch:
  `0x67 XH XL YH YL event FF FF FF` (event `0x01` press, `0x00` release).
- Drawing primitives verified: `fill`, `draw`, `line`, `cir`, `cirs`, `xstr`.
- `xstr` background `sta`: 0 = crop of picture `bco`, 1 = solid colour `bco`,
  2 = picture `bco`, 3 = no background. Use `sta=3` for transparent text; the
  nxwright simulator may still draw text with `sta=0` and an invalid picture
  id, while the real TFT drops the command/text.
- Page 1 canvas: fill covers the starting screen, page stays put, only raw
  `0x67` events (no `0x65` component events).
- Watch for parser desync; validate packet boundaries and reject X>479/Y>271.

## Conventions

- Python 3.9 target (Debian 11). Prefer `asyncio`, `pyserial`, `websockets`,
  `aiohttp`, `tomli` (Python <3.11). No compilation on the printer.
- Use SPDX headers in new source files:
  `# SPDX-License-Identifier: MIT` and a copyright line.
- **Do not copy** vendor `zhongchuang` code or GPLv3 code from
  `display_connector` / `klipmi`. Use them as behavioural references only.
- **GitHub changes require explicit approval.** Do not push branches, create,
  update, or merge PRs, upload releases, or post issue/PR comments unless the
  user explicitly asks for that action in the current request. Finishing an
  implementation, fixing a bug, saying "let's do X", naming a PR number, or
  saying "continue/fix it locally/on the PR" is **not** permission to push or
  update a PR. Only an explicit "push", "upload", or "update the PR" authorizes
  GitHub changes. Keep changes local, report them, and wait for approval.
- Do not redistribute the vendor TFT (`众创klipper.tft`).
- Never rsync/manual-deploy a working tree into the installed git checkout
  (`/home/sovol/crazycapy-sv08max-panel`): untracked files there block Moonraker
  Update Manager `git pull` for users. Use `tools/deploy.sh` (`_dev` only) for
  development and Update Manager / `git pull` + service restart for the
  installed copy. `tools/deploy.sh` refuses destinations containing `.git`.
- Never use `shell=True` or build shell strings from file names/UI input.
- Confirm destructive actions (cancel print, reboot, update, flash).
- Do not auto-hide Klipper `shutdown`/`error`/MCU faults.
- Keep Moonraker API calls feature-detected; optional objects are optional.
- Demon macros may differ from stock macros. Detect the active set, use the
  matching commands, and test both with/without Demon going forward.
- Prefer compatibility mode until a feature is explicitly moved to canvas.
- Keep page/widget IDs as page-scoped `IntEnum`s in
  `compat/sv08max/pages.py` (`Page`, `MainWidget`, `FanWidget`, ...).
- Put page-specific behaviour in `screens/<page>.py`; `ui/app.py` should only
  dispatch events, own navigation/tasks, and implement `ScreenContext`.
- Share cached TFT writes through `screens/widgets.py` (`TftWriter`).

### Engineering principles

- Keep code and PRs **KISS** (Keep It Simple, Stupid): make the smallest clear
  change, avoid speculative abstractions, and prefer readable solutions.
- Thrive towards good design: clear boundaries, small screens/helpers, explicit
  data flow, and tests around behaviour rather than implementation details.
- Be resource-conscious on the printer: avoid unnecessary polling, busy loops,
  large dependencies, excessive logging, and repeated allocations. Prefer
  event-driven or low-frequency updates where practical.

## Themes

Short rules (full workflow, screen contracts, hints and checklist:
`skills/create-theme/SKILL.md`):

- Stock pages live in `crazycapy_sv08max_panel/screens/<module>.py`; theme
  overrides live in `crazycapy_sv08max_panel/themes/<theme>/<module>.py`.
- Keep an explicit `__init__.py` in each theme directory. Theme names come from
  directory names (`[A-Za-z0-9_]+`, lowercase recommended); `stock` is reserved
  and means “use `screens/` everywhere” (no `themes/stock/`).
- Derived themes add `theme.py` with `BASE = "dark"`, optional `PALETTE`,
  `COLOR_MAP` and `HEAT_PALETTE` metadata. Missing pages and overlays inherit
  from the base theme; inherited Dark pages are recolored at panel output by
  `PalettePanel` using the composed color map. Partial metadata (palette
  values, color map entries, heat fields) falls back to the base theme/stock.
  Built-in themes: `dark` (base), `industrial`. Shared theme primitives live
  in `themes/shared/` (`coordinate_cube`, `print_preview`, `thermal_graph`,
  `move_glyphs`, `custom_common`, `touch`).
- Navigation is themeable too: `themes/<theme>/common/nav.py` can override the
  Dark sidebar interface (`draw_sidebar`, `nav_hotspots`,
  `redraw_nav_button`, `hit_nav`, `activate_nav`, `draw_nav_button`). The app
  sets the active theme; `themes/dark/common/nav.py` dispatches to the active
  theme override or falls back to `nav_base.py`. Sidebar pages are `main`,
  `move`, `settings`, `language`, `about`, `calibration`, `wifi_setup`,
  `filament` (plus custom Main/Printing pages). Moving the rail outside the
  left 62 px column also requires reflowing those page layouts; Industrial does this
  with bottom numbered tabs and theme-owned Move/Settings/Language/About/
  Calibration/Wi-Fi/Filament overrides.
- An override must match the stock module/class name and constructor signature.
  Resolution falls back per page to the base theme, then `screens/<module>.py`;
  missing override is normal, import errors log a warning and fall back with an
  inline note on the existing `panel: page -> ...` log line.
- Custom canvas pages draw on stock page 1, set `display_page`, hide `t0`, use
  raw `TouchEvent`, and must avoid full-screen redraws every 0.5 s tick.
- Theme selection is **Setup → Theme** (`screens/theme_select.py`), persisted
  in `printer_data/config/crazycapy-sv08max-panel.cfg` with a generated
  `# Available themes: ...` comment; UI file overrides config `[ui] theme`;
  default is `dark`, explicit `stock` forces stock.
- Do not hardcode printer/user values in themes or tests. Add focused tests
  with temp `theme_file`, run unit tests + Ruff + Mypy, then verify on printer
  via `tools/test-panel.sh`.

## Icons

- Dark sidebar icons are 24×24 monochrome bitmaps in `_ICON_BITMAPS` in
  `themes/dark/common/nav.py`. Each `#` becomes horizontal `fill` runs sent
  over serial, so no runtime image/font dependency is needed and transfers stay
  tiny. Keep every row exactly 24 characters and every icon exactly 24 rows.
- Current icons are derived from Bootstrap Icons (MIT). Source SVGs live in
  `docs/icons/bootstrap/`, with the licence in `docs/icons/bootstrap/LICENSE`
  and `THIRD_PARTY_NOTICES.md`. Keep README and About credits in sync when
  changing them.
- To add or replace an icon:
  1. Put the SVG in `docs/icons/bootstrap/` (or another folder with a clear
     compatible licence and notice).
  2. Render it to paste-ready rows:
     `python3 tools/svg-icon-bitmap.py docs/icons/bootstrap/gear-fill.svg --name gear`
     (host-side `cairosvg` and `Pillow` are developer-only; do not add them to
     the printer requirements).
  3. Replace the matching entry in `_ICON_BITMAPS` in
     `themes/dark/common/nav.py`, update `NAV_BUTTONS` if adding a new icon,
     then run unit tests + Ruff + Mypy and render a dark sidebar screenshot.
- Default render settings are 24×24 with threshold 70; tune the threshold only
  if an icon needs it, and verify at actual panel size.

## Commands

```bash
# from your PC: copy the working tree to the printer (rsync, tar fallback)
tools/deploy.sh

# on the printer: create venv/config
cd /home/sovol/crazycapy-sv08max-panel && ./install.sh

# on the printer: test the new app, auto-restore boot-enabled UI on exit/Ctrl+C
sudo tools/test-panel.sh
sudo env START_PAGE=22 tools/test-panel.sh       # direct page test
sudo env FAKE_PRINT=1 tools/test-panel.sh        # fake printing UI
sudo env DRY_RUN=1 tools/test-panel.sh           # log gcode only
sudo env FAKE_PRINT=1 REAL_GCODE=1 tools/test-panel.sh  # real gcode, fake UI

# static checks (from repo root; install once with pip install -e '.[dev]')
ruff check .
mypy crazycapy_sv08max_panel

# optional: render a page from a local vendor TFT (requires nxwright; never commit the TFT)
python3 tools/tft-page-html.py /path/to/printer.tft 10 -o page10.html
python3 tools/tft-page-html.py /path/to/printer.tft --all -o ../tft-pages

# probe a stock page for object names/attributes, then restore boot-enabled UI
sudo tools/probe-page.sh 10
sudo tools/probe-page.sh 67 --prefix t --prefix b --max-index 10
# ONLY on a safe page: fake-click component IDs and capture 0x65 responses
sudo tools/probe-page.sh 10 --click-scan 0-250

# render a probed page on your PC
tools/probe-page.sh 10 > /tmp/page10.json
python3 tools/render-page.py /tmp/page10.json -o page10.html
python3 tools/render-page.py /tmp/page10.json --ascii

# syntax check
python3 -m compileall -q crazycapy_sv08max_panel tests

# unit tests (no printer needed)
python3 -m unittest discover -s tests -v

# stop/start the stock client manually
sudo systemctl stop makerbase-client
sudo systemctl start makerbase-client
```

## Testing expectations

- Unit tests for TJC encoding, `0x67`/`0x65` parsing, hit-testing, state merge,
  config, error filtering.
- Fake serial/pty + mock Moonraker for integration tests.
- Hardware checks on the SV08 Max: page navigation, temperatures, print
  start/pause/cancel, files, network, update confirmation.
- Read-only screens must not issue writes.

## Skills

Implemented:

- `create-theme` — `skills/create-theme/SKILL.md`: adding theme overrides,
  screen contracts, canvas hints, fallbacks, config persistence, and tests.
- `deploy-and-test` — `skills/deploy-and-test/SKILL.md`: rsync/tar deploy,
  safe `test-panel.sh` run with boot-UI restore, remote/automated test, logs,
  and known Python 3.9/Moonraker pitfalls.

Planned candidates:

- `panel-protocol` — TJC command/return-data reference and safe helpers.
- `moonraker-api` — verified methods and object subscriptions.
- `hardware-test` — on-printer verification checklist.
- `release` — versioning, CI, GitHub release, changelog.

When adding a skill, keep it short, self-contained, and include exact commands
or code references. Update this section and `PLAN.md` if it affects the spec.

## References

- `PLAN.md`
- Moonraker API docs: https://moonraker.readthedocs.io/
- `b-scherer/neptune-ui` (MIT) — canvas architecture/raw touch reference
- `OpenNeptune3D/display_firmware` (MIT) — Slate `none_10` HMI/TFT base
- `joakimtoe/KlipperLCD` (Apache-2.0) — TJC4827X243 HMI/TFT base
- `cmyfqwq/tjc-hmi-toolkit` (MIT) — `.HMI` editing/repacking
