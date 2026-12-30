# CrazyCapy SV08 Max Panel — Plan and Status

**Current release:** v0.9.0
**Target:** Sovol SV08 Max (SPI-XI host, Debian 11 Bullseye, aarch64)
**Panel:** TJC4827X243_011C, 480×272, 16 MB flash, capacitive, `/dev/ttyS4` @ 115200 8N1
**License:** MIT
**Integration:** Moonraker only — standalone service, not a Klipper plugin

> Clean-room reimplementation. Do not copy the vendor `zhongchuang` source
> (unlicensed) or GPLv3 code from `display_connector` / `klipmi`.

## Goals

- Reuse the stock TFT pages without flashing the screen firmware, but make
  the UI live and maintainable.
- Replace the vendor `makerbase-client` while keeping the stock client easy to
  restore.
- Work with latest mainline Klipper and stock Sovol Klipper, with or without
  `Demon_Klipper_Essentials_Unified`; Demon must remain optional.
- Capability-detect Klipper objects/macros instead of hardcoding one Klipper
  version or printer configuration.
- Keep the core generic (TJC protocol, serial, Moonraker, state, overlays) and
  isolate SV08 Max page/object maps in `compat/sv08max/`.

## Non-goals

- Not a Klipper plugin or Moonraker component.
- Not a Mainsail/Fluidd replacement (no config editor or G-code console).
- No vendor OTA, factory reset, or screen-firmware flashing.
- No camera streaming or timelapse UI yet.
- Not a generic Sovol panel: SV08/Zero use knob/LCD and M1D uses an HDMI/DSI
  Linux display.

## Hardware facts

- Target: Sovol SV08 Max, SPI-XI host (Debian 11 Bullseye, aarch64).
- Panel: TJC4827X243_011C, 480×272, 16 MB flash, capacitive.
- Serial: `/dev/ttyS4`, 115200 8N1; service user needs `dialout`.
- Stock service: `makerbase-client.service` → `zhongchuang/build/start.sh` →
  `zhongchuang_klipper`.
- Reverse-engineered page/widget IDs, object names, and event packet formats
  are already encoded and tested in `compat/sv08max/` and `panel/protocol.py`;
  they do not need to be duplicated here.

## Current architecture

| Path | Responsibility |
|---|---|
| `__main__.py` | CLI (`--config`, `--log-level`, `--log-file`, dry-run/fake-print options), startup |
| `config.py` | TOML config with stock/default values; env config-path override |
| `logging.py` | stderr logging plus optional rotating file log |
| `panel/protocol.py` | TJC command encoding and return packet parsing |
| `panel/serial.py` | Serial open/read/write, connect handshake, 115200↔512000 speed switch/restore, reconnect loop |
| `moonraker/client.py` | WebSocket JSON-RPC, identify/subscriptions, HTTP metadata |
| `moonraker/state.py` | Typed printer state, capability/macro detection, messages |
| `messages.py`, `prompt.py` | Transient/persistent messages and Demon/Moonraker prompts |
| `network.py` | NetworkManager (`nmcli`) Wi-Fi scans/connect/forget/switch |
| `compat/sv08max/pages.py`, `objects.py` | Stock page/widget IDs and object names |
| `screens/*.py` | Per-page behavior and TFT writes; `themes/<theme>/theme.py` palette/base/heat metadata plus optional `<page>.py` overrides; derived themes inherit their base theme and recolor via `COLOR_MAP` |
| `themes/__init__.py`, `themes/shared/` | Theme discovery/fallback and shared canvas primitives (`CoordinateCube`, `PrintPreview`, `ThermalGraph`, glyphs, touch/action helpers) |
| `ui/app.py` | Composition root, event loop, navigation, `ScreenContext` façade |
| `ui/{theme,print,files}_controller.py`, `ui/screen_factory.py` | Theme/config/screen construction, print thumbnail/cancel controller, file-browser async actions |
| `ui/message_overlay.py`, `ui/prompt_overlay.py` | Full-screen paged overlays and info-banner handling |
| `system_info.py`, `formatting.py`, `theme.py` | Version/diagnostic strings, duration/distance formatting, colours |
| `plr.py` | Autodetected stock-PLR controller, tiny runtime state, resume/cancel commands and prefix handling |
| `file_browser.py` | Moonraker file/history/USB fetch cache, pure-Python PNG thumbnail decoder, compact rectangle rendering |
| `screens/files.py` | Custom canvas Files/USB/Recent selector with 64×64 thumbnails, metadata, copy/print, delete and disk footer |
| `systemd/crazycapy-sv08max-panel.service` | Installed boot service |
| `tools/install-service.sh` | Install/restart/rollback systemd service |
| `tools/enable-moonraker-update.sh` | Configure Moonraker Update Manager and `moonraker.asvc` |
| `tools/test-panel.sh`, `tools/probe-page.sh` | Temporary dev/test runs with previous-UI restore |
| `tools/deploy.sh` | Local development deployment to `_dev` |

## Implemented

### UI

- Themes
  stock theme - Stock style with some nice surprise improvements
  dark theme - Base custom canvas theme: Main dashboard, printing page, Adjust page, Move page and special pages (keypad with Demon load-temp material presets and Cool/Normal bed-plate presets, stop confirm, stopping, print finished, filament/move errors, fan/light, homing, chamber tip, filament load/tools, pause prompt, full Settings/System incl. Chamber/3D-box display entry, About, Language, Theme selection, Calibration progress/save, Wi-Fi setup and legacy Wi-Fi/IP popup); themed Klipper/Moonraker popups (inline transient toast up to 6 lines / severity-styled full-screen modal for stock and dark palettes; 300 ms touch-through guard); stopping page retries cancel, falls back to direct base cancel on cold-extrude macro errors, and dark page has Back
  industrial theme - Industrial: warm dark canvas with cream/orange accents, segmented power bars and bottom numbered navigation across Move/Settings/Language/About/Calibration/Wi-Fi/Filament; custom Main/Printing, reflowed bottom-nav pages and per-theme heat stops

### Main, printing, and controls

- Custom canvas main dashboard on stock page 1 (replaces stock page 10):
  Home/Move/Files/Setup icon sidebar, horizontal temperature window titled with
  the Mainsail printer name / hostname fallback (Nozzle/Bed/Chamber
  or auto-detected chamber sensor pairs, with long-press selection stored in
  config) and top-right FAN/LIGHT and WIFI
  buttons beside it, and full-width live Thermal
  history plot with a 30-minute scale (background per-second samples across all
  pages, minute scroll, rightmost 1-minute live gap, redraw on return).
  Temperature keypads with configured ranges and clamping; auto-detected
  read-only temperature sensors for the chamber slot (long-press setup with
  numbered 1/2 slots, AUTO/heater modes, config backup + sync); missing chamber shown
  as X/X.
- Printing dashboard, progress/ETA/layer HUD, filename, scrolling message log,
  pause/resume, fan/light shortcuts, stop confirmation, stopping and
  print-finished pages.
- Operate/fine-tune controls, speed/flow/fan/Z-offset controls.
- Move/jog page with relative moves, homing, motors-off/unlock, Z clamping,
  move-error and homing pages.
- Fan discovery (`fan`, all `fan_generic *`) and LED control via first real
  `led *` object.
- Filament load/unload buttons; long unload only when
  `BUFFER_LONG_UNLOAD_FILAMENT` and `buffer_stepper filament_buffer` exist.
- Filament runout/motion sensor discovery and error overlay for switch vs
  encoder/no-movement sensors.
- Files / USB / Recent canvas page (stock + dark palettes): Moonraker gcode
  list and history, auto-mounted USB browsing (`gcodes/sda1`, recursive
  directory scan of USB only with mounted/removed states and refresh on tab
  open, background Moonraker metadata scan for embedded USB thumbnails),
  64×64 `.thumbs` PNGs drawn as compact fill rectangles,
  per-file metadata, pagination, footer free/total space for internal `gcodes`
  or the active USB tab,
  per-file details with larger thumbnail, explicit Print/Back buttons, safe
  print gating, confirmed Delete (`server.files.delete_file`) with list/disk
  refresh, and USB Copy + Print (`server.files.copy` to internal `gcodes`,
  then print from the internal copy). Detail/copy/delete return to the same
  tab/page; Files reset preserves the last tab/page.
  Rename/move and copy-only without printing remain pending.
- Stock-compatible power-loss recovery (PLR): autodetects the Sovol patched
  `gcode_move.py` and PLR macros, keeps a tiny runtime state file with
  interrupted flag/Z/E/absolute-E, shows the recovery prompt at boot, resumes
  via `G92 E`/`M83`/`RESUME_INTERRUPTED`, and clears via `clear_last_file` +
  `clear_plr` on completion/cancel. No writes or prompt when PLR is absent.
  Missing, zero-sized or corrupt state/height/script files are rejected
  safely; the display still starts, Resume refuses bad height data, and
  Cancel clears to a safe idle state.

### System, network, and messages

- Stock System, About, Language pages; About shows current/latest Klipper,
  panel version, and Demon/Moonraker version when available.
- Wi-Fi setup through NetworkManager: scan/rescan, pagination, signal/band/lock
  icons, password keyboard, connect/success/failure, Wi-Fi on/off, long-press
  forget with page-3 confirmation, ETH/WLAN status dialog.
- Generic `action:prompt_*` dialogs and Klipper/Moonraker message overlays
  (compact info banner for short text, paged full-screen dialog for long text).
- Demon-specific BED_CHECKER messages as short info; Demon version detection.
- **Jump to Stock screen code** exits the panel and starts `makerbase-client`
  for the current boot without changing systemd enable state.
- Editable config defaults match a stock SV08 Max; UI theme/language/
  ignored-error options; no config edits normally needed. Per-page theme
  overrides use `themes/<theme>/<page>.py` with base-theme then
  `screens/<page>.py` fallback; `theme = "stock"` forces stock screens. The UI settings file beside
  `printer.cfg` stores commented theme, chamber_display, language, and
  ignored_errors values with atomic writes, a `.bak` mirror, and sync;
  in-app selection is available from
  Setup → Theme and persisted in
  `printer_data/config/crazycapy-sv08max-panel.cfg` beside `printer.cfg`, editable in
  Mainsail and reloaded when changed. Fallback details ride on the existing
  page-transition log line instead of separate warnings.

### Calibration

- Calibration page 68: Gantry Level (`QUAD_GANTRY_LEVEL` or `Z_TILT_ADJUST`
  fallback), Vibration (`SHAPER_CALIBRATE` with resonance-tester check), Temp
  PID (extruder + bed), Save (`SAVE_CONFIG`) and Back.
- Capability and idle/ready checks, long timeouts, success marks, error
  messages. Manual bed mesh remains in Mainsail/Fluidd.
- Eddy is intentionally disabled and points to the Klipper/Demon guide.
- The former factory-reset row on System is repurposed as Theme selection; factory reset remains intentionally not offered.

### Service, logging, and boot

- `install.sh` creates a Python 3.9+ venv and config (non-root).
- `tools/install-service.sh` installs/restarts the unit, manages `dialout`,
  disables stock autostart, and supports verified rollback.
- `tools/enable-moonraker-update.sh` adds update-manager config (with backup)
  and `moonraker.asvc`; manual instructions are in the README too.
- Logs go to `/home/sovol/printer_data/logs/crazycapy-sv08max-panel.log`
  (rotating), beside Moonraker/Klipper logs.
- Serial starts at 115200, negotiates the tested 512000 fast baud via `connect`,
  and restores 115200 with raw touch off on graceful stop/stock switch.
- Boot-time Moonraker connection popup suppressed until a successful connection
  has existed; reconnect backoff capped at 5 s.
- Overlay component events on page 5 are consumed/dismissed instead of raising
  “page 5 not implemented”.
- `sync` after install/deploy/update config changes; test/probe scripts stop
  the active UI and restore the boot-enabled UI (installed panel if enabled,
  otherwise stock).

### Tests and CI

- 378 unit tests; CI on Python 3.9 and 3.12 (Ruff, Mypy, unittest).
- Hardware-verified: install, reboot, logging, rollback, stock restoration,
  UI navigation/calibration/network on the SV08 Max.

## Remaining work

### Next — UI navigation/control consistency pass

- Define one shared canvas button/header style for stock and dark palettes:
  same button face, typography, height, pressed/active states and touch padding.
- Standardize full-screen page navigation around top-left `BACK` (matching
  Adjust/Operate and the Files/USB/Recent page): review whether Fan/Light
  should replace its top-right `X` with top-left `BACK` while keeping the
  light toggle on the right.
- Review other full-screen canvas pages (Chamber Setup, Theme Select) and decide
  whether bottom `BACK` buttons should also move to the shared top-left header.
- Keep modal dialogs (PLR, stop confirm, errors) with bottom `CANCEL`/action
  buttons; reserve `CANCEL` for modal abort and `X`/`CLOSE` for popups.
- Standardize page navigation as `< 1/3 >`, with at least ~9 px vertical
  separation between header controls and item rows to avoid accidental taps.
- Files/USB/Recent 64×64 page now follows the standard header/button geometry;
  keep stock/dark geometry identical, differing only in palette.

### P1 — Files and print selection follow-ups

- Basic Files/USB/Recent selector, 64×64 canvas thumbnails, pagination,
  metadata, footer disk space, confirmed print start, confirmed delete, USB
  browsing, and USB Copy + Print to internal storage are implemented.
- Remaining: stock preview/job flow, rename/move/copy-only with confirmations,
  and optional timelapse listing/metadata.

### P1 — Eddy calibration

- Implement probe/object detection and the supported Klipper/Demon Eddy flow.
- Keep it capability-gated; do not assume `probe_eddy_current` vs
  `probe_eddy_current btt_eddy` vs Demon macros.
- Provide safe guidance/limits; keep the Eddy row/button pointing users to
  Mainsail/Fluidd until implemented.

### P2 — Filament flow

- Decide whether direct `LOAD_FILAMENT`/`UNLOAD_FILAMENT`/
  `BUFFER_LONG_UNLOAD_FILAMENT` macros are sufficient, or port the stock
  multi-step filament state machine.
- Improve capability/error messaging when macros are absent.

### P2 — System and updates

- About shows versions and directs updates to the Mainsail/Fluidd WebUI; there
  is no on-panel update button.
- Do not add vendor OTA, USB install, or screen firmware flashing unless a
  clearly guarded requirement emerges.
- Network: Wi-Fi management is implemented; wired configuration and
  diagnostics are read-only for now.

### P3 — extras / later

- Canvas mode/custom screens or custom TFT for new UI beyond stock pages.
- Camera snapshots, timelapse UI, Obico, i18n expansion, graphs.
- Mainline/unpatched-Klipper PLR: if needed later, integrate a maintained
  third-party Klipper PLR project rather than implementing/tuning PLR here.
- Chamber display follow-ups: optional custom short title (reuse the existing Wi-Fi keyboard, no new keyboard UI) and additional display/palette overrides in the `[ui]` config file.
- Screenshots/troubleshooting docs and broader hardware validation.
- Fake-print testing idea (not implemented): let `FAKE_PRINT=1` emulate Adjust
  Speed/Flow/Fan/Z changes in memory so the displayed values change while
  testing buttons. Only add this if it stays small/self-contained; avoid
  test-only code that bloats what is installed on every printer.

## Design constraints and risks

- **Only one process may own `/dev/ttyS4`.** Test/rollback scripts explicitly
  stop other UI services before starting and restore the previous one.
- **Power loss:** the printer root filesystem uses a delayed ext4 commit;
  scripts run `sync` after persistent changes.
- **Moonraker API drift:** feature-detect objects/methods; keep failures
  non-fatal and report through the panel message path.
- **Privileges:** panel runs as `sovol`; NetworkManager/systemctl actions use
  available permissions, and service/system scripts run via `sudo`.
- **Secrets:** passwords are sent to `nmcli` without being logged; config/logs
  must not contain credentials.
- **Clean-room:** vendor/GPLv3 code must not be copied or normalized.
- **Stock compatibility:** keep `makerbase-client` installed and disabled,
  with a reliable rollback path.

## Testing checklist

```bash
python3 -m unittest discover -s tests -v
ruff check .
mypy crazycapy_sv08max_panel
```

Hardware spot checks: install/reboot, panel vs stock rollback, Moonraker
update-manager restart, Wi-Fi connect/forget, temperature keypad, move/jog,
pause/stop/finish, calibration capability gating, log page visibility.

## References

- Moonraker API documentation: https://moonraker.readthedocs.io/
- Klipper documentation (commands/capabilities): https://www.klipper3d.org/
- Clean-room protocol references only: `OpenNeptune3D/display_connector`,
  `frap129/klipmi`, `b-scherer/neptune-ui` (see README/AGENTS for license rules).
