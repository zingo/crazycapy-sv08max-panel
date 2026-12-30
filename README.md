# CrazyCapy SV08 Max Panel

[![CI](https://github.com/zingo/crazycapy-sv08max-panel/actions/workflows/ci.yml/badge.svg)](https://github.com/zingo/crazycapy-sv08max-panel/actions/workflows/ci.yml)

A modern, open-source touch UI for the **stock Sovol SV08 Max TJC panel**,
running through **Moonraker** — no screen flashing, no Klipper plugin, and no
Demon Tools required.

Stock pages stay compatible, while the optional **Dark** and derived themes turn
the panel into a fast, custom canvas interface with live controls for printing,
temperatures, files, Wi-Fi, calibration, filament and more. Pick a theme
directly on the panel; pages never get stuck or leave you stranded.

- Works with **stock Sovol Klipper** and **latest mainline Klipper**
- **Demon Tools supported, never required**
- Local-first: talks to your printer's Moonraker, no accounts or cloud service
- Safe to try: temporary test mode restores your previous UI on exit

- Full spec and roadmap: [`PLAN.md`](PLAN.md)
- Agent guidance: [`AGENTS.md`](AGENTS.md)
- License: MIT

## Highlights

- **Themes for every taste** — Stock, Dark and **Industrial**. Derived
  themes recolor inherited Dark pages automatically, while each has its own
  Main and Printing layouts and heat palette.
- **Live dashboard** — nozzle, bed and chamber temperatures with a 30-minute
  thermal graph, heater power, heat colors and touch keypads.
- **Handy temperature presets** — filament load/unload temperatures plus bed
  plate and chamber presets.
- **Full on-panel Wi-Fi setup** — scan networks, enter passwords, connect,
  toggle Wi-Fi and forget saved networks without a phone or browser.
- **Files, USB and recent prints** — thumbnails, print-ready details, delete
  with confirmation, and USB **Copy + Print**.
- **Complete printing controls** — pause/resume, stop, print-finished summary,
  calibration routines, filament load/unload and error handling.
- **3D Move and Printing views** — isometric bed preview with a live print-head
  marker, scaled print thumbnails, KAMP mesh bounds, buildplate outline/tab,
  local coordinate labels and front indicator on both Move and Printing pages
  (Dark and Industrial themes).
- **Clean notifications** — inline toasts for short messages, full-screen
  dialogs for important ones, and native Moonraker/Klipper macro prompts.
- **Power-loss recovery** — integrates with stock Sovol PLR when present.

## Screenshots

Stock, Dark and **Industrial** themes on the same 480×272 panel.

| Screen | Stock | Dark | Industrial |
|---|---|---|---|
| **Dashboard** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-dashboard.png" width="170" alt="Stock Dashboard">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-dashboard.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-dashboard.png" width="170" alt="Dark Dashboard">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-dashboard.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-dashboard.png" width="170" alt="Industrial Dashboard">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-dashboard.png) |
| **Printing** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-printing.png" width="170" alt="Stock Printing">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-printing.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-printing.png" width="170" alt="Dark Printing">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-printing.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-printing.png" width="170" alt="Industrial Printing">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-printing.png) |
| **Files / USB / Recent** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-files.png" width="170" alt="Stock Files / USB / Recent">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-files.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-files.png" width="170" alt="Dark Files / USB / Recent">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-files.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-files.png" width="170" alt="Industrial Files / USB / Recent">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-files.png) |
| **Wi-Fi** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-wifi.png" width="170" alt="Stock Wi-Fi">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-wifi.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-wifi.png" width="170" alt="Dark Wi-Fi">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-wifi.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-wifi.png" width="170" alt="Industrial Wi-Fi">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-wifi.png) |
| **Settings** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-settings.png" width="170" alt="Stock Settings">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-settings.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-settings.png" width="170" alt="Dark Settings">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-settings.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-settings.png" width="170" alt="Industrial Settings">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-settings.png) |
| **Chamber display** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-chamber.png" width="170" alt="Stock Chamber display">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-chamber.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-chamber.png" width="170" alt="Dark Chamber display">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-chamber.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-chamber.png" width="170" alt="Industrial Chamber display">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-chamber.png) |
| **Move** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-move.png" width="170" alt="Stock Move">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-move.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-move.png" width="170" alt="Dark Move">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-move.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-move.png" width="170" alt="Industrial Move">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-move.png) |
| **Theme selector** | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-theme.png" width="170" alt="Stock Theme selector">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/stock-theme.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-theme.png" width="170" alt="Dark Theme selector">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/dark-theme.png) | [<img src="https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-theme.png" width="170" alt="Industrial Theme selector">](https://github.com/zingo/crazycapy-sv08max-panel/releases/download/v0.9.0/industrial-theme.png) |

## Features

### Themes

- **Stock** theme keeps the familiar Sovol layout with live data and fixes.
- **Dark** theme adds custom canvas pages across Main, Printing, Adjust, Move,
  Files, Settings/System, Theme, Wi-Fi, Calibration, About, Filament and
  related dialogs.
- **Industrial** builds on Dark: it defines a palette, colors and heat
  stops plus custom Main, Move and Printing dashboards and its own navigation,
  and inherits all other pages with automatic palette remapping (including
  overlays and heat/target colors). Industrial uses bottom numbered tabs across its
  pages.
- Switch themes on the panel from **Setup → Theme**. The choice is saved beside
  `printer.cfg` in `printer_data/config/crazycapy-sv08max-panel.cfg` and reloads
  automatically if edited in Mainsail.

### Main dashboard and temperatures

- Live **Nozzle**, **Bed** and **Chamber** cards with power bars, heat colors
  and per-heater keypads.
- **Nozzle presets**: `PLA 220`, `PETG 235`, `ABS/ASA 250`, `TPU 235`.
- **Bed presets**: Cool plate `35°C`, Normal plate `60°C`.
- **Chamber presets** from Demon settings when available, with safe defaults
  otherwise.
- Auto-detected chamber sensors: `chamber` sensors, or Toolhead + Host CPU
  fallback; or use a chamber heater when configured.
- **Long-press the Chamber card** to choose up to two sensors, heater, or Auto.
- Main and Printing switch automatically with print state.

### Printing, filament and calibration

- Printing dashboard with progress, ETA, layer HUD, temperatures, fan shortcuts,
  pause/resume, stop confirmation and a scrolling message log.
- **3D print telemetry** — cached thumbnail and KAMP-bounded mesh preview,
  moving head marker, buildplate orientation cues and Klipper log lines.
- Print-finished summary with duration, **Print again** and **Done**.
- Calibration page runs **Gantry Level**, **Vibration** and **Temp PID** one at
  a time, marks successful steps and saves with `SAVE_CONFIG`. Eddy
  calibration points to Mainsail/Fluidd until a native flow is added.
- **About** shows Klipper, panel and add-on versions in one dialog and explains
  that updates are installed from the Mainsail/Fluidd WebUI.
- Filament load/unload and long unload; long unload is enabled only when the
  buffer macro is configured, otherwise it warns safely.
- Filament runout and encoder/no-movement error screens, plus automatic
  filament-sensor discovery.

### Files, USB and recent prints

- Custom canvas **Files / USB / Recent** browser with thumbnails and metadata:
  print time, layers, material, size and slicer.
- **File Details** page before printing — no accidental prints from the list.
- Print from internal storage or USB; **Copy + Print** copies a USB file to
  internal storage first, then prints it.
- Delete with confirmation, and background metadata extraction for USB files.

### Wi-Fi and network

- Full Wi-Fi management on the panel: scan, pagination, connect, toggle radio,
  and long-press to forget a saved network.
- ETH/WLAN IP, link status, signal and SSID shown on the network page and
  Wi-Fi dialog.
- **Background connecting** — press Back while connecting and return to the
  network list; the connection continues and reports its result.
- Current Wi-Fi state is shown on the **Network** tile in Settings
  (`Wi-Fi: ON` / `Wi-Fi: OFF`).

### Messages, prompts and recovery

- Short Klipper messages appear as inline toasts; long or important messages
  open a full-screen dialog.
- Moonraker/Klipper `action:prompt_*` dialogs are supported natively, so macros
  can ask for choices on the panel.
- Stop/cancel queues one request, waits while Klipper is busy, and falls back
  safely if the normal cancel macro fails.
- **Power-loss recovery (PLR)** works with the stock Sovol PLR patch and
  `plr.cfg` macros. Mainline Klipper PLR is not included.

### Safe and compatible

- Reuses the stock TFT and service; no panel firmware changes.
- One-command test mode restores the boot-enabled UI on exit, even on Ctrl+C
  or an abrupt kill.
- **Jump to Stock** returns to the original UI for the current boot only.
- UI settings (`theme`, `chamber_display`, `language`, `ignored_errors`) live
  in `crazycapy-sv08max-panel.cfg` beside `printer.cfg`, with backup and atomic
  writes.
- Fast serial link negotiates **512000 baud** and falls back safely to 115200.
- Language selection is only shown in **Stock** Settings and applies to the Stock theme only; Dark and Industrial labels are English-only.

## Supported hardware

This is a **TJC / Nextion serial-panel client**, not a generic Sovol panel
client.

| Printer | Stock display | Supported? |
|---|---|---|
| **SV08 Max** | 4.3" TJC4827X243_011C, 480×272 | **Yes — v1 target** |
| SV08 / Zero | LCD + rotary knob | No |
| M1D | 5" Linux display | No — use KlipperScreen/HelixScreen |
| Optional 5" HDMI screens | 800×480 | No — use KlipperScreen |

## Install on the printer

Run as user `sovol` on the printer. Needs Python 3.9+ with `venv`, `git`, and
network access for clone/pip install.

```bash
cd /home/sovol
git clone https://github.com/zingo/crazycapy-sv08max-panel.git
cd crazycapy-sv08max-panel
./install.sh
```

Defaults match a stock SV08 Max: `/dev/ttyS4` at `115200` (fast link
`512000`), canvas page `1`, Moonraker at `localhost:7125`. Edit
`crazycapy-sv08max-panel.toml` only for a non-standard serial port or remote
Moonraker.

Enable boot at startup:

```bash
sudo tools/install-service.sh
```

- Installs `crazycapy-sv08max-panel.service` and disables stock
  `makerbase-client` autostart.
- Logs: `/home/sovol/printer_data/logs/crazycapy-sv08max-panel.log`.
- Stock files remain untouched in `/home/sovol/zhongchuang`.
- Rollback: `sudo tools/install-service.sh --rollback`.

### Try without changing boot

```bash
sudo tools/test-panel.sh
```

Runs the panel from the current checkout and restores the boot-enabled UI
(installed panel if enabled, otherwise stock) when it exits.

### Mainsail/Moonraker updates

Recommended:

```bash
sudo tools/enable-moonraker-update.sh --restart
```

Or add this to `printer_data/config/moonraker.conf` manually:

```ini
[update_manager]
channel: dev
refresh_interval: 168

[update_manager crazycapy-sv08max-panel]
type: git_repo
channel: dev
path: /home/sovol/crazycapy-sv08max-panel
origin: https://github.com/zingo/crazycapy-sv08max-panel.git
primary_branch: main
virtualenv: /home/sovol/crazycapy-sv08max-panel/venv
requirements: requirements.txt
managed_services: crazycapy-sv08max-panel
```

Add `crazycapy-sv08max-panel` to `/home/sovol/printer_data/moonraker.asvc` if
needed, then restart Moonraker. For stable releases, use semantic tags with
`channel: stable` or `beta`.

If an update fails with
`error: The following untracked working tree files would be overwritten by merge`,
something copied files into the installed git checkout outside git (for example
a manual rsync of a development tree). Check what is there and remove only the
conflicting untracked files, then retry the update in Mainsail:

```bash
cd /home/sovol/crazycapy-sv08max-panel
git status --short
```

Do not remove `crazycapy-sv08max-panel.toml` or `venv/` (they are ignored
local runtime files). To avoid this entirely, never deploy over the installed
checkout — use a separate `_dev` copy for manual development deploys.

### Development deploy from PC

```bash
tools/deploy.sh
```

Copies to `/home/sovol/crazycapy-sv08max-panel_dev` so it can coexist with the
installed copy. Override with `REMOTE=... DEST=...`. The script refuses to copy
into a git checkout so it cannot pollute the installed copy or block Mainsail
updates. Then test on the printer:

```bash
cd /home/sovol/crazycapy-sv08max-panel_dev
sudo tools/test-panel.sh
```

## Development checks

```bash
python3 -m pip install -e '.[dev]'
ruff check .
mypy crazycapy_sv08max_panel
python3 -m unittest discover -s tests -v
```

CI runs the same checks on Python 3.9 and 3.12 for every pull request.

## Status

The SV08 Max v1 feature set is complete: custom canvas Stock/Dark themes plus
derived Industrial theme,
dashboard and thermal graph, printing and calibration, filament controls,
Files/USB/Recent browser, full on-panel Wi-Fi setup, macro prompts, live
messages, PLR integration and safe stock fallback.

**364 unit tests.** See [`PLAN.md`](PLAN.md) for longer-term milestones.

## Credits

- Dark sidebar icons: [Bootstrap Icons](https://icons.getbootstrap.com/)
  (MIT, Copyright (c) 2019-2024 The Bootstrap Authors), converted to 24×24
  monochrome bitmaps. Source SVGs are in `docs/icons/bootstrap/`; full licence
  notice is in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
