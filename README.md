# CrazyCapy SV08 Max Panel

[![CI](https://github.com/zingo/crazycapy-sv08max-panel/actions/workflows/ci.yml/badge.svg)](https://github.com/zingo/crazycapy-sv08max-panel/actions/workflows/ci.yml)

A maintainable, open-source **Python client for the stock Sovol SV08 Max 4.3"
TJC panel** (`TJC4827X243_011C`), driven through **Moonraker**. It keeps the
stock screen usable, needs no TFT flashing, and replaces static or stuck stock
behaviour with live, config-aware controls. It is a standalone service, not a
Klipper plugin.

The goal is a **nicer, live screen** on both **latest mainline Klipper** and the
**stock Sovol Klipper**, with or without `Demon_Klipper_Essentials_Unified`
macros. Demon macros are supported but never required.

- Full spec and roadmap: [`PLAN.md`](PLAN.md)
- Agent guidance: [`AGENTS.md`](AGENTS.md)
- License: MIT

## What you get

**Main / idle page**

- Temperature keypad tailored per heater: **Nozzle**, **Bed**, and **Chamber**.
- Temperature ranges come from **Klipper config**, and entered values are clamped.
- Heater **power percentage** plus subtle heat/pulse colours.
- Missing chamber heater shows a clear `X/` `X` instead of misleading `0/0`.

**Fan and LED page**

- The stock fan/light page could get stuck and show static values; this version
  stays navigable and refreshes live from Moonraker.
- Automatic fan discovery: `fan` and every `fan_generic *` are found and labelled.
- Fan sliders control the actual discovered fans.
- LED toggle drives the first available real `led *` object, e.g. `Printer_Lights`.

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
- Shutdown/cancel shows the stopping page, then an automatic print-finished
  summary with filename, duration, Done, and Reprint.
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
- Compact info, short warnings/errors, and buttonless prompts use the compact
  message screen with the stock `Sure` button; tap anywhere also dismisses.
- The buffer-unavailable warning auto-dismisses after 5 seconds.
- Demon `BED_CHECKER` / `BED CHECKER` progress messages are treated as
  5-second info and go to the printing-page log when printing.
- Longer info/alerts and prompts with buttons use a full-screen overlay with
  paging; dialogs have `OK`, and prompts have an `X`.
- Normal page updates pause while a full-screen overlay is open, so live widgets
  cannot paint over it.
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
- Factory reset is marked “Not implemented” on the System page and shows a popup instead of doing anything unsafe.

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

**Safe to try**

- Reuses the stock TFT and service, with a one-command test mode that restores the
  stock UI on exit (even on Ctrl+C or an abrupt kill).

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

1. **Compatibility mode (v1):** reuse the stock TFT pages/objects and reimplement
   the existing client in Python. No screen flashing.
2. **Canvas mode (later):** use the panel as a canvas for new/revamped screens.
3. **Custom TFT (future):** optional, if custom fonts/icons/widgets are needed.

## Deploy from your PC

```bash
# rsync if available, otherwise tar over ssh
tools/deploy.sh

# override defaults if needed
REMOTE=sovol@192.168.0.5 DEST=/home/sovol/crazycapy-sv08max-panel tools/deploy.sh
```

## Quick start (target)

```bash
cd /home/sovol/crazycapy-sv08max-panel
./install.sh
nano crazycapy-sv08max-panel.toml                 # review config

# test without changing boot: stop stock, run new, Ctrl+C restores stock
sudo tools/test-panel.sh
```

`tools/test-panel.sh` stops `makerbase-client`, runs the new app, and restarts
the stock UI when the app exits (including Ctrl+C). It must run as root for
`systemctl` and serial access, and its cleanup uses `pkill` as a last-resort
fail-safe for the test app. A detached watchdog also restores the stock UI if
the script is killed abruptly. Logs are written to `/tmp/crazycapy-sv08max-panel.log` and
to the terminal. Because the new systemd service is not enabled, a power cycle
still boots the stock UI.

A sample config is in [`crazycapy-sv08max-panel.toml.example`](crazycapy-sv08max-panel.toml.example).
The systemd unit is in [`systemd/crazycapy-sv08max-panel.service`](systemd/crazycapy-sv08max-panel.service):

```bash
sudo usermod -aG dialout sovol       # serial access (log out/in afterwards)
sudo cp systemd/crazycapy-sv08max-panel.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now crazycapy-sv08max-panel.service
```

Rollback to the stock UI:

```bash
sudo systemctl start makerbase-client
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
overlays, and live Klipper/Moonraker messages. 142 unit tests. See
`PLAN.md` for remaining milestones.
