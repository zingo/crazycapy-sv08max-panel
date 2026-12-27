# CrazyCapy SV08 Max Panel

[![CI](https://github.com/zingo/crazycapy-sv08max-panel/actions/workflows/ci.yml/badge.svg)](https://github.com/zingo/crazycapy-sv08max-panel/actions/workflows/ci.yml)

A maintainable, open-source **Python client for the stock Sovol SV08 Max 4.3"
TJC panel** (`TJC4827X243_011C`), driven through **Moonraker**. It keeps the
stock screen usable, needs no TFT flashing, and replaces static or stuck stock
behaviour with live, config-aware controls. A themeable screen layer lets you
pick stock or the custom canvas UI on the panel, with per-page overrides and
automatic stock fallback. It is a standalone service, not a Klipper plugin.

The goal is a **nicer, live screen** on both **latest mainline Klipper** and the
**stock Sovol Klipper**, with or without `Demon_Klipper_Essentials_Unified`
macros. Demon macros are supported but never required.

- Full spec and roadmap: [`PLAN.md`](PLAN.md)
- Agent guidance: [`AGENTS.md`](AGENTS.md)
- License: MIT

## What you get

**Themes**

- **Stock** theme: original Sovol-style pages with live behaviour and fixes.
- **Dark** theme: custom canvas Main dashboard with the live 30-minute thermal
  graph; dark canvas printing, Adjust and Move pages (progress, temperatures,
  speed/flow/fan, Z-offset, position DRO, XY/Z jog, homing and motor unlock);
  and dark canvas special pages — temperature keypad with quick presets,
  stop confirm, stopping, print finished, filament/move errors, filament
  load/tools and pause prompt, fan/light, homing, chamber tip, shared chamber
  temperature setup, the full Settings/System set (Settings with Chamber/3D-box
  display entry, About, Language, Theme selection, Calibration + progress/save,
  and Wi-Fi list/dialog/keyboard/status pages), plus the legacy Wi-Fi/IP popup.
- **Themed popups**: Klipper/Moonraker message and macro-prompt overlays use
  the active theme palette with severity-colored borders, headers and body
  tints (info/warning/error). Short auto-dismissing messages (up to 6 wrapped
  lines; 6 s, or 10 s over 120 chars) appear as an inline toast without a
  source prefix; persistent or longer popups use the full-screen modal with
  the source in the title. Stock and dark share the same behavior, with a
  300 ms guard against accidental touch-through after dismissal.
- Switch themes directly on the panel from **Setup → Theme**; no config editing
  or restart needed. The choice is saved to
  `printer_data/config/crazycapy-sv08max-panel.cfg` beside `printer.cfg`,
  editable in Mainsail, and reloads automatically if edited externally.
- Theme folders live at `crazycapy_sv08max_panel/themes/<theme>/`; add an
  `__init__.py` and only the page files that differ (e.g. `dark/main.py`).
  Missing pages fall back to stock, so new themes can be added incrementally
  and broken/missing overrides never break the UI. `theme = "stock"` forces
  stock pages everywhere.

**Main / idle page**

- Temperature keypad tailored per heater: **Nozzle**, **Bed**, and **Chamber**.
- Dark keypad adds quick presets: Demon-style load/unload nozzle temperatures
  (`PLA 220`, `PETG 235`, `ABS/ASA 250`, `TPU 235`), **Cool plate 35°C** and
  **Normal plate 60°C** bed presets, plus chamber presets from Demon’s
  `_FILAMENT_VARIABLES` when available (safe built-in defaults otherwise).
- Temperature ranges come from **Klipper config**, and entered values and
  presets are clamped.
- Heater **power percentage** plus heat colours.
- **Auto-detected temperature sensors** (`temperature_sensor`, `temperature_host`,
  `temperature_fan`, `temperature_generic`). Without a chamber heater, the
  Chamber slot defaults to up to two `chamber`-named sensors, then
  Toolhead + Host CPU, showing plain values (`29 | 31`) without `/` or a power
  bar; with a chamber heater it shows heater current/target as before.
- **Long-press** the Chamber card on Main or Printing (~0.7 s) to open the
  shared setup page: tap sensors to assign slots **1** and **2**, or select
  **Chamber heater** / **AUTO**. The card title follows the selected sensors,
  the choice is stored as `chamber_display` in `crazycapy-sv08max-panel.cfg`,
  and the page uses the stock or dark palette to match the active theme.
  Long-press opens automatically while held; short-press without a chamber
  heater still opens the hint popup. Missing chamber heater with no sensors
  shows `X`.
- The UI settings file beside `printer.cfg`
  (`crazycapy-sv08max-panel.cfg`) stores `theme`, `chamber_display`,
  `language`, and `ignored_errors`, with a comment above each setting. Changes
  are written atomically, mirrored to `crazycapy-sv08max-panel.cfg.bak`, synced
  to disk, and external edits are picked up live. The TOML file still supplies
  defaults/fallbacks.
- Main and Printing switch automatically with the print state: Main jumps to
  Printing when a print starts/pauses, Printing returns to Main when idle, and
  finished/cancelled prints open the Print Finished summary first.

**Fan and LED page**

- The stock fan/light page could get stuck and show static values; this version
  stays navigable and refreshes live from Moonraker.
- Automatic fan discovery: `fan` and every `fan_generic *` are found and
  labelled; unused stock slots are hidden and the dark page resizes to show
  only detected fans.
- Fan sliders control the actual discovered fans, with live percentages and
  touch-drag support on the dark canvas page.
- LED toggle drives all detected light objects (`led *`, `neopixel *`,
  `dotstar *`), e.g. `Printer_Lights` or NeoPixel strips; stock and dark fan
  pages share the same discovery and control helpers.

**Files and recent prints**

- Custom canvas **Files** / **USB** / **Recent** page opened from the Main Files menu.
- 64×64 thumbnails are decoded from the existing Moonraker `.thumbs` PNGs and
  drawn directly on the canvas with compact run/rectangle `fill` commands.
- 2 columns × 3 rows per page; each row shows filename, estimated time, layer
  count/height, filament type, file size, and slicer.
- **Files** pages through internal `gcodes` sorted by modified time;
  **Recent** shows up to 10 existing unique Moonraker history prints, newest
  first; **USB** lists G-code files from the auto-mounted USB stick
  (`gcodes/sda1`, mounted by Sovol `makerbase-automount`, including
  subfolders).
- Tap an item to open a **File Details** page with a larger thumbnail
  (up to 160×160 from the pregenerated `.thumbs`), filename, estimated time,
  layers, layer height, material, size, slicer, modified time/status, plus
  **READY TO PRINT** state and explicit **Print** / **Back** buttons. Nothing
  prints from the list directly, preventing accidental prints. Print uses
  `SDCARD_PRINT_FILE` and is refused while the printer is busy or not ready.
- **Delete** on the details page opens a confirmation popup (`CANCEL` /
  red `DELETE`); confirming sends the websocket-only
  `server.files.delete_file` RPC, updates the local lists, and refreshes free
  space. Moonraker still protects the currently loaded print file.
- USB files are scanned in the background with Moonraker `server.files.metascan`
  when metadata is missing, so embedded slicer thumbnails (e.g. OrcaSlicer
  `; thumbnail begin ...`) and metadata appear for USB files too. Moonraker
  writes the extracted `.thumbs` cache beside the USB file, like it does for
  internal G-code files.
- USB file details offer **COPY + PRINT** (and direct **PRINT**): copy runs
  through `server.files.copy` from `gcodes/sda1/...` to the printer's internal
  `gcodes` root, then starts `SDCARD_PRINT_FILE` from that internal copy. This
  prints faster from eMMC and lets the USB stick be removed safely.
- Missing metadata/thumbnails fall back to placeholders without breaking the
  page; rename/move and copy-only without printing remain future work.

**Klipper/Demon prompts**

- Draws Moonraker `action:prompt_*` dialogs on the TFT and sends the selected
  command back to Klipper.
- Prompt titles, text, and buttons come from macros — for example Demon's
  filament temperature selection — so new macro prompts work without hardcoding
  them in the app.

**Filament (temporary limitation)**

- Only these three commands are supported for now: `LOAD_FILAMENT`,
  `UNLOAD_FILAMENT`, and `BUFFER_LONG_UNLOAD_FILAMENT`.
- Long unload is allowed only when `buffer_stepper filament_buffer` and its macro
  are detected; otherwise pressing it shows a message and sends nothing.
- The stock multi-step filament state machine is not implemented yet.
- **TODO:** decide whether the direct macro flow is good enough or port the
  stock filament state machine.

**Printing lifecycle**

- The printing page keeps a scrolling Klipper message log in the wide left
  panel instead of interrupting with a popup.
- The log keeps the last 32 wrapped lines and displays the latest 8.
- **Layer HUD:** shows `current/total` above the percent cell.
- Slicer `Layer n/total` messages are suppressed from the log, so the layer HUD
  remains the compact source for layer progress.
- Its content survives popups, pause, stop, and returning to print page.
- Shutdown/cancel shows the stopping page and queues one `CANCEL_PRINT`
  request, waiting while Klipper is busy with a long macro/heat-soak sequence
  (up to 10 min per attempt) instead of resending duplicates, with live
  status. If the cancel macro fails (cold nozzle, missing Demon/macro, etc.),
  it falls back to `CANCEL_PRINT_BASE` + `TURN_OFF_HEATERS`; it works with or
  without Demon Tools. The dark stopping page has a **Back** button to return
  and retry stop later. When the cancel completes it shows the automatic
  print-finished summary with filename, duration, Done, and Reprint.
- The print-finished page only appears after a real printing/paused transition.
- **Filament sensors:** detects every Klipper `filament_switch_sensor *` and
  `filament_motion_sensor *`, not just the stock Sovol buffer switch. That
  includes added runout and stuck-filament/encoder sensors.
- The filament error screen uses different text for switch runout vs
  encoder/no-movement. Confirm returns to the printing page while the print is
  active.

**Live Klipper/Moonraker messages**

- Shows `M117`/`SET_DISPLAY_TEXT` status text, `M118`/`RESPOND` info, and
  `RESPOND TYPE=error` failures from Demon and other macros.
- Short transient info messages draw as an inline toast over the current page
  (no page flip, no source prefix); long or persistent messages use the
  full-screen modal with paging, `OK` and severity styling.
- Macro prompts use the same full-screen overlay with dark/stock themed
  buttons, paging and `X` dismiss; action commands run unchanged.
- A 300 ms touch guard after overlay dismissal prevents accidental button
  presses on the page underneath.
- The buffer-unavailable warning auto-dismisses after 5 seconds.
- Demon `BED_CHECKER` / `BED CHECKER` progress messages are treated as
  5-second info and go to the printing-page log when printing.
- Normal page updates pause while an overlay is open, so live widgets cannot
  paint over it.
- Print, webhook, connection, service, CPU-throttle, sudo, and update alerts use
  the same message path.
- Live state clears itself: reconnecting removes the disconnect warning, a
  ready Klipper removes shutdown errors, and normal service/CPU/display values
  clear their stale warnings.

**System and versions**

- **Settings** opens the stock System page.
- **About** shows Klipper, the latest Klipper version from Moonraker’s update
  manager, the panel version, and the detected Demon/Moonraker version.
- The panel exposes its own version with `crazycapy-sv08max-panel --version`.
- Language opens the stock language page; the TFT’s translated UI labels switch and are persisted by the screen.
- **Jump to Stock screen code** replaces the old Obico row: it closes the panel serial port, starts `makerbase-client` for the current boot only, and exits this client without changing systemd enable state.
- The System row that used to be factory reset is now **Theme**; factory reset remains intentionally not offered so nothing unsafe can be triggered.

**Calibration**

- Stock calibration page runs **Gantry Level**, **Vibration**, and **Temp PID**
  one action at a time.
- Successful results are marked; **Save** runs `SAVE_CONFIG`, **Back** cancels without saving.
- **Eddy** is marked **TBD Eddy current Calibration** and points to the Demon or
  Klipper setup guide.
- Manual full-bed mesh remains available through Mainsail/Fluidd.

**Network setup**

- Full on-panel Wi-Fi setup: scan, enter passwords, connect, toggle Wi-Fi, and
  forget saved networks without a phone or web page.
- **System → Network** opens the stock Wi-Fi list with signal, band, and lock
  icons.
- The page header shows read-only **ETH IP/link status** and **WLAN IP/SSID**
  information.
- First open scans automatically; the scan button forces a fresh scan.
- Supports pagination, Wi-Fi on/off, and selecting a network.
- Long-press a network row to **forget** its saved NetworkManager profile
  (page 3 confirmation).
- Secure networks open the stock password keyboard; connecting and success/fail
  screens use NetworkManager (`nmcli`).
- The main/printing Wi-Fi dialog shows **ETH IP**, link speed/duplex, **WLAN IP**,
  Wi-Fi signal, and **SSID**, with **Setup** to open the network page and **Back**.

**Serial speed**

- Starts at 115200 baud, negotiates the tested **512000-baud** link for drawing
  (about 2.5× the measured frame rate at 115200), and falls back to 115200 if
  fast negotiation fails.
- Restores 115200 and disables raw touch on shutdown, rollback, or Jump to Stock
  so the stock UI remains usable.

**Safe to try**

- Reuses the stock TFT and service, with a one-command test mode that restores
  the previous UI on exit (even on Ctrl+C or an abrupt kill).

## Latest Klipper and Demon Tools

Capabilities are detected from `printer.objects.list`; nothing keys off a
Klipper or Demon version number. Demon is considered present when
`gcode_macro _AUTO_LIGHTS` or `gcode_macro _LOADING_LIGHT` is available, and its
version comes from the Update Manager component whose name contains `demon`.

| Area | Behaviour here | Command(s) sent |
|---|---|---|
| Gantry level | Uses `quad_gantry_level` when present, otherwise `z_tilt` | `G28` then `QUAD_GANTRY_LEVEL` or `Z_TILT_ADJUST` |
| Vibration | Enabled only with `resonance_tester` | `G28` then `SHAPER_CALIBRATE` |
| Temp PID | Needs `extruder` and `heater_bed` | `PID_CALIBRATE HEATER=extruder TARGET=200` and `PID_CALIBRATE HEATER=heater_bed TARGET=60` |
| Save calibration | Enabled after a marked success | `SAVE_CONFIG` |
| Eddy calibration | Not implemented; message points to the Demon or Klipper guide | none |
| Bed mesh | Detected but not exposed on the panel; use Mainsail/Fluidd | none |
| Load / unload filament | Direct macros; stock multi-step flow is not implemented | `LOAD_FILAMENT`, `UNLOAD_FILAMENT` |
| Long unload | Allowed only with `BUFFER_LONG_UNLOAD_FILAMENT` and `buffer_stepper filament_buffer`; otherwise warns and sends nothing | `BUFFER_LONG_UNLOAD_FILAMENT` |
| Fan control | Discovers `fan` and each `fan_generic *`; hides unused slots | `M106 S<0-255>` or `SET_FAN_SPEED FAN=<name> SPEED=<0.0-1.0>` |
| LED toggle | Drives all detected `led *`, `neopixel *` and `dotstar *` objects | `SET_LED LED=<name> WHITE=<0-or-1> SYNC=0 TRANSMIT=1` (one per light) |
| Demon prompts | Generic `action:prompt_*` support; button command is returned unchanged | selected prompt button command |
| Demon `BED_CHECKER` | `!!` messages containing `BED_CHECKER` / `BED CHECKER` become 5-second info | none |
| G-code responses | `!!` classified as info/warning/error; `echo:` and `//` surfaced | none |
| Print cancel / stop | Queues one cancel request and waits while Klipper is busy (up to 10 min, no duplicate spam) for the print state to change; if the macro fails (cold nozzle, missing Demon/macro, etc.), automatically falls back to the direct base cancel. Works with or without Demon Tools. | `CANCEL_PRINT`; fallback `CANCEL_PRINT_BASE` + `TURN_OFF_HEATERS` |
| Move out of range | Opens the Move Error page with a restart button | `FIRMWARE_RESTART` |
| Klipper state | Calibration requires Klipper `ready` and an idle print; shutdown/error is sticky until ready | none |

Unsupported macros or commands (for example `LOAD_FILAMENT` on a bare mainline
Klipper) are sent as-is and Klipper's error is shown in the message log.

## Power-loss recovery (PLR)

Stock-compatible PLR is supported when the original Sovol patched Klipper and
the stock `plr.cfg`/`plr.sh` macros are installed and enabled. The panel
autodetects the required macros and patched `gcode_move.py`; if either is
missing it does not write PLR state, prompt, or send PLR commands.

When enabled, the panel keeps a tiny runtime state file
`printer_data/config/crazycapy-plr.state` (interrupted flag, Z, E,
absolute-extrusion mode), prompts on startup, and uses the existing
`sovol_plr_height`, `save_last_file`, `RESUME_INTERRUPTED`, `clear_last_file`
and `clear_plr` flow. State is saved only on print start/end and Z changes,
not every refresh tick.

Missing, zero-sized or corrupt PLR files are handled defensively: broken
state data falls back to no pending prompt, missing/zero/invalid PLR scripts
or patch disable PLR, and Resume is refused with a panel warning if
`sovol_plr_height` is missing/zero/malformed. The display still starts and
Cancel remains available to clear state to a safe idle page.

Mainline/unpatched Klipper PLR is not implemented. For those setups use a
third-party Klipper PLR project instead. Verify the bed, nozzle, and part
before resuming any interrupted print.

**Not fully tested:** Zingo does not run stock Klipper, so this stock-PLR
integration has not yet been tested end-to-end on real stock firmware. If you
run stock Sovol Klipper with PLR enabled, please try a few tests with a small
print and report back how it went (including the panel log and printer state
before/after resume).

## Supported hardware

This is a **TJC / Nextion serial-panel client**, not a generic “Sovol panel”
client. Stock Sovol displays differ:

| Printer | Stock display | This project? |
|---|---|---|
| **SV08 Max** | 4.3" TJC4827X243_011C, 480×272 | **Yes — v1 target** |
| SV08 / Zero | LCD + rotary knob | No |
| M1D | 5" RGB/DSI Linux display (Klipper + Mainsail) | No — KlipperScreen/HelixScreen stack |
| Optional 5" HDMI screens | 800×480 HDMI | No — KlipperScreen |

The core is kept generic; printer-specific page maps live in
`crazycapy_sv08max_panel/compat/sv08max/` so a future `tjc-panel` can support other
TJC4827X243 printers.

## Strategy

1. **Compatibility "stock" mode (v1):** reuse the stock TFT pages/objects and reimplement
   the existing client in Python. No screen flashing.
2. **Canvas mode:** stock page 1 is the drawing canvas for the
   custom main dashboard; other pages stay compatibility-mode for now.

## Install on the printer

Run on the printer as user `sovol`. This needs Python 3.9+ with `venv`, `git`, and network access for the clone/pip install.

```bash
cd /home/sovol
git clone https://github.com/zingo/crazycapy-sv08max-panel.git
cd crazycapy-sv08max-panel
./install.sh
```

Optional: review settings; the defaults match the stock SV08 Max.

```bash
nano crazycapy-sv08max-panel.toml
```

To switch boot over to this panel, run the following. If you want to try it first without changing boot, see “Try without changing boot” below.

```bash
sudo tools/install-service.sh
```

- `install.sh` creates the Python venv and the editable config; it does not touch systemd.
- No config edits are normally needed. The defaults use `/dev/ttyS4` at `115200` (fast link `512000`), canvas page `1`, and `localhost:7125`. Edit only for a non-standard serial port/remote Moonraker, or to change fallback UI defaults such as language or ignored errors.
  Theme, chamber display, language, and ignored errors are stored in the UI
  config file next to `printer.cfg` and take precedence over config defaults.
  Each setting has a comment in the file. Each change is written atomically,
  mirrored to `crazycapy-sv08max-panel.cfg.bak`, and synced to disk.
- `install-service.sh` installs `crazycapy-sv08max-panel.service`, disables the stock service's autostart, and enables this panel.
- The service log is written to `/home/sovol/printer_data/logs/crazycapy-sv08max-panel.log`, beside `moonraker.log` and `klippy.log`.
- If the installed checkout loses `venv/` or its config (for example after a hard recovery), the systemd unit runs `install.sh` automatically before starting.
- Stock files remain untouched in `/home/sovol/zhongchuang`; `makerbase-client` stays installed but disabled.
- Rollback: `sudo tools/install-service.sh --rollback`

### Try without changing boot

```bash
sudo tools/test-panel.sh
```

This temporarily stops the active UI (installed panel, stock service, and any dev process), runs the client from the current checkout, and restores the boot-enabled UI on exit or Ctrl+C: the installed panel when `crazycapy-sv08max-panel.service` is enabled, otherwise stock `makerbase-client`. Logs go to `/tmp/crazycapy-sv08max-panel_dev.log`.

### Enable Mainsail/Moonraker updates

This is optional, but it lets Mainsail/Fluidd keep the panel code up to date.

Run the setup script:

```bash
sudo tools/enable-moonraker-update.sh --restart
```

Or configure it by hand. Add the base section to `/home/sovol/printer_data/config/moonraker.conf` if it is missing:

```ini
[update_manager]
channel: dev
refresh_interval: 168
```

Then add the panel entry:

```ini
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

Add `crazycapy-sv08max-panel` to `/home/sovol/printer_data/moonraker.asvc` if it is not already listed, then restart Moonraker:

```bash
sudo systemctl restart moonraker
```

The script backs up `moonraker.conf` first. With `channel: dev`, merged PRs on `main` are picked up by Mainsail's Update Manager. For `stable`/`beta`, create a semantic tag/release per version.

The service log is available from Mainsail/Fluidd’s logs page if enabled.

### Development deploy from PC

```bash
# rsync if available, otherwise tar over ssh
tools/deploy.sh
REMOTE=sovol@192.168.0.5 DEST=/home/sovol/crazycapy-sv08max-panel_dev tools/deploy.sh
```

`tools/deploy.sh` defaults to the development copy `/home/sovol/crazycapy-sv08max-panel_dev`, so it can coexist with the installed copy in `/home/sovol/crazycapy-sv08max-panel`. It excludes `.git`, so an update-manager install must use `git clone`.

`tools/test-panel.sh` and `tools/probe-page.sh` stop the installed service, stock service, and any running dev process, then restore the boot-enabled UI (installed panel if enabled, otherwise stock).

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

These also run for every pull request in GitHub Actions (Python 3.9 and 3.12).

## Status

Compatibility mode v1 is working on the printer: serial/TJC protocol, Moonraker
client/state, stock main page, temperature keypad with configured ranges, heater
power display, move/jog/homing page, Wi-Fi/IP popup, fan/LED page, and safe
switching back to the stock UI, including the printing dashboard,
operate/fine-tune page, filament tools and load/unload pages, stopping and
print-finished pages, print page scrolling messages, Moonraker/Demon prompt
overlays, live Klipper/Moonraker messages, dark special pages, preset keypad,
and auto-detected fan/light controls.
345 unit tests. See `PLAN.md` for remaining milestones.
