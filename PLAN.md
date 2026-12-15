# CrazyCapy SV08 Max Panel — Python client for the stock TJC screen

**Status:** compatibility mode v1 (M0/M1/M2 complete, M2a printing-lifecycle follow-up pending; System/About, language, Wi-Fi setup and Gantry/Vibration/PID calibration added; Eddy calibration, files, network extras and canvas milestones remain)
**Target:** Sovol SV08 Max (SPI-XI host, Debian 11 Bullseye, aarch64)
**Panel:** TJC4827X243_011C, 480×272, 16 MB flash, capacitive, `/dev/ttyS4` @ 115200 8N1
**License:** MIT
**Integration:** Moonraker only — this is a standalone service, **not** a Klipper plugin.

> This project is a clean-room reimplementation. It does not copy the vendor
> `zhongchuang` source (unlicensed) or GPLv3 code from `display_connector` /
> `klipmi`.

---

## 1. Goals and non-goals

### Goals

- Deliver a **nicer, live screen** than the stock client, not just parity.
- Replace the stock vendor `makerbase-client` with a maintainable, shareable
  Python client for the stock 4.3" TJC panel.
- Work on **latest mainline Klipper + Moonraker** and on the **stock Sovol
  Klipper + Moonraker**, both **with and without**
  `Demon_Klipper_Essentials_Unified` macros. Demon macros must remain optional,
  never a hard dependency.
- Keep the **existing feature set** as far as practical: temperatures, print
  control, files, filament, movement, fans/LED, calibration, Wi-Fi, updates,
  timelapse, diagnostics, etc.
- **Phase 1:** reuse the stock TFT pages/objects and reimplement the existing
  client in Python (compatibility mode) — no TFT flashing, same screens.
- **Phase 2:** use the panel as a **canvas** for new/revamped screens with plain
  TJC instructions and raw touch coordinates; add/replace screens gradually.
- Provide a clear, secure, well-tested integration with Moonraker.
- Be easy to distribute: Python + `requirements.txt` + `install.sh`; no
  compilation needed on the printer.

### Compatibility targets

| Stack | Target |
|---|---|
| Latest mainline Klipper + Moonraker | Primary |
| Stock Sovol Klipper + Moonraker | Primary |
| Above with `Demon_Klipper_Essentials_Unified` macros | Supported |
| Above without Demon macros | Supported |

Prefer standard Klipper/Moonraker objects and feature-detect optional macros or
objects. A printer with no Demon macros must not lose core screen functionality.

### Non-goals for v1

- Not a Klipper plugin (`klippy/extras`) and not a Moonraker component.
- Not a full Mainsail/Fluidd replacement (no G-code console editor, no full
  config editor).
- Not a camera streaming client on the panel (camera snapshots are later).
- Not a replacement for the Klipper/Moonraker update manager. But should be updatable by it down the line if possible.

---

### Supported hardware and scope

The stock screens across Sovol's current printers are **not the same**:

| Printer | Stock display | Stack | This project? |
|---|---|---|---|
| **Sovol SV08 Max** | 4.3" **TJC4827X243_011C**, 480×272 | TJC/Nextion serial | **Yes — v1 target** |
| **Sovol SV08** | LCD + rotary knob | Knob/LCD | No |
| **Sovol Zero** | Same LCD + rotary knob as SV08 | Knob/LCD | No |
| **Sovol M1D** | 5" RGB/DSI display on the SOC board | Linux framebuffer (Klipper + Mainsail) | No — KlipperScreen/HelixScreen territory |
| Optional SV08/Zero 5" HDMI screen | 800×480 HDMI | Linux framebuffer | No — KlipperScreen |

So this is a **TJC panel client**, not a generic "Sovol panel" client. The
SV08/Zero stock screens and the M1D's Linux display need a different stack.

**Naming and reuse:**

- Keep the product/repo name **`crazycapy-sv08max-panel`** for v1; the stock page maps and
  object names are SV08 Max-specific.
- Keep the **core generic**: TJC protocol, serial transport, Moonraker client,
  state, and UI primitives must not hardcode SV08 Max concepts.
- Put printer/page mapping in `compat/sv08max/` for v1; a later
  `klipper-tjc-panel` / `tjc-panel` can move these to profiles for other
  TJC4827X243-based printers (Elegoo/QIDI/etc.).
- Do not broaden the name to "Sovol panel" — SV08, Zero, and M1D use different
  display architectures.

---

## 2. Panel facts and proven protocol

Confirmed on the live printer:

```text
comok 2,1073-0,TJC4827X243_011C,159,10201,EED6340110C2FB32,16777216-0
```

| Item | Value |
|---|---|
| Model | TJC4827X243_011C (Nextion-compatible) |
| Resolution | 480 × 272 |
| Flash | 16 MB |
| Touch | Capacitive; raw coordinates work |
| Serial | `/dev/ttyS4`, 115200 8N1 |
| Vendor service | `makerbase-client.service` (runs `start.sh` → `zhongchuang_klipper`) |

Proven commands:

- `bkcmd=3` → `0x01 0xFF 0xFF 0xFF` (command accepted)
- `page 10` → main page (vendor `TJC_PAGE_MAIN`)
- `sendxy=1` → raw touch events
- `thup=1` → wake on touch
- Drawing: `fill`, `draw`, `line`, `cir`, `cirs`, `xstr` (tested)
- Raw touch packet:

```text
0x67  X_hi X_lo  Y_hi Y_lo  event  FF FF FF
event: 0x01 = press, 0x00 = release
```

Example: `67 00DD 003F 01 FF FF FF` = press at (221, 63).

Other known return codes:

| Code | Meaning |
|---|---|
| `0x65` | Component touch: page, component, event |
| `0x66` | Current page (after `sendme`) |
| `0x67` | Raw touch coordinate (awake) |
| `0x68` | Raw touch coordinate (sleep) |
| `0x01` | Successful command (with `bkcmd=3`) |

Fonts: the stock TFT exposes at least the fonts used by the vendor UI. The
`neptune-ui` project uses `1 = 16 px ASCII`, `0 = 16 px large charset`,
`2 = 18 px with degree`. **Verify font IDs on the stock TFT before relying on
them.** Text can also be drawn with `xstr`.

> **Canvas decision (confirmed by test):** use the stock **page 1
> (`TJC_PAGE_STARTING`)** as the canvas. A full-screen `fill` covers the
> “printer is starting” screen, the page stayed put during testing, and it
> produced only raw `0x67` touches (no `0x65` component events). **Fallback:**
> page 10 (`TJC_PAGE_MAIN`) + full-screen fill if page 1 ever proves
> unreliable. **Future clean option:** a custom TFT based on the MIT Slate HMI
> with its empty `none_10` page and custom fonts/icons, flashed once via the
> panel's firmware-update mechanism.

### Open HMI / TFT sources found

The vendor `.tft` is in `Sovol3d/SV08MAX` (and on the Sovol wiki/Google Drive),
but **no vendor `.HMI` is public**; Sovol forum posts state the display
firmware is not open source. However, the panel is the standard
**TJC4827X243_011C (480×272)**, and open-source HMIs for the same panel family
exist:

| Project | Files | License | Notes |
|---|---|---|---|
| `OpenNeptune3D/display_firmware` | `Themes/Slate/HMI/Slate_Neptune_4.HMI` (22.5 MB), `Themes/Slate/tft/OpenNeptuneUi.tft` (12 MB), `dev-resources/elegoo_neptune_klipper.HMI` (32.9 MB), fonts | **MIT** | Slate/Neptune 4 UI; this is the firmware `neptune-ui` expects (`none_10` empty canvas page). Best base for a blank canvas/fonts. |
| `joakimtoe/KlipperLCD` | `LCD/LCD_program.HMI` (17.6 MB), `LCD/20240129.tft` (6.6 MB) | **Apache-2.0** | KlipperLCD HMI/firmware for TJC4827X243-family panels; 160★; good permissive base. |
| `judokan9/KlipperTFT_UART` | Python service (no HMI) | **Apache-2.0** | Anycubic TFT service; useful reference, not the TJC HMI. |
| `frap129/klipmi` | `hmi/openq1/Q1_UI.HMI`, `.tft` | GPL-3.0 | Not for a permissive project; reference only. |
| `klack/Luxuri` | `luxuri.HMI` | GPL-3.0 | Not for a permissive project; reference only. |

Recommended approach:
1. **Use stock page 1 (`TJC_PAGE_STARTING`) as the canvas.** Confirmed: the
   full-screen fill covers the starting screen, the page stays put, and only
   raw `0x67` touches were observed (no `0x65` component events). No flashing.
2. **Backup/fallback:** page 10 (`TJC_PAGE_MAIN`) + full-screen fill, if page 1
   ever proves unreliable or a future stock TFT changes page 1.
3. **Future clean option:** use the **MIT Slate HMI** (empty `none_10` page,
   Roboto fonts) or the **Apache-2.0 KlipperLCD HMI** as a base, recompile for
   the exact panel model (`TJC4827X243_011C`, 480×272, 16 MB) in USART
   HMI/Nextion Editor, and flash once. Keep the stock `众创klipper.tft` backup
   for rollback.
4. Verify the panel model and touch variant before flashing; do not assume the
   Elegoo/Slate TFT is binary-compatible without recompiling for `_011C`.

> `none_10` is a page name from the **OpenNeptune Slate HMI**, not a universal
> TJC page. In the stock Sovol TFT, page 10 is `MAIN`, not a blank canvas.
> `none_10` is therefore the future custom-TFT option, not the current stock
> canvas. The test produced one malformed `x=65535` event, a parser-desync
> artifact; the production parser must validate packet boundaries and reject
> out-of-range coordinates.

---

## 3. Architecture

```text
+---------------------------------------------------------------+
| Sovol SPI-XI / SV08 Max host (Debian 11, aarch64)             |
|                                                               |
|   Klipper  <------>  Moonraker   HTTP :7125 / WS :7125/ws     |
|                          ^                                    |
|                          | JSON-RPC + HTTP                    |
|                 +--------+---------+                          |
|                 |  crazycapy-sv08max-panel (this) |  Python asyncio service |
|                 +--+-----------+---+                          |
|                    |           |                              |
|            /dev/ttyS4      NetworkManager / OS                |
|            115200 8N1      (Wi-Fi / Ethernet)                 |
|                    |                                          |
|              +-----+------+                                   |
|              | TJC 480x272|                                   |
|              +------------+                                   |
+---------------------------------------------------------------+
```

### Runtime components

To be determin but maybe something like:

| Module | Responsibility |
|---|---|
| `panel/serial.py` | Open `/dev/ttyS4`, handshake, `bkcmd`, `sendxy`, ACK pipeline, reconnect |
| `panel/protocol.py` | TJC command builder and return-data parser (`0x67`, `0x65`, `0x66`, errors) |
| `panel/draw.py` | Primitives: `fill`, `draw`, `line`, `cir`, `cirs`, `xstr`, `picq`, colours |
| `panel/touch.py` | Raw touch parser, debounce, tap/long-press/swipe gestures |
| `moonraker/client.py` | WebSocket JSON-RPC + HTTP client, reconnect, request IDs |
| `moonraker/state.py` | Typed printer state, object subscriptions, change events |
| `moonraker/files.py` | File operations, metadata, thumbnails, roots |
| `moonraker/machine.py` | System info, services, reboot/shutdown, update manager |
| `ui/app.py` | Screen stack, event loop, input routing, notifications |
| `ui/frame.py` | Frame diffing and batched redraw |
| `ui/widgets.py` | Cards, buttons, sliders, lists, dialogs, toggles, progress bars |
| `screens/*.py` | One module per screen |
| `services/network.py` | Wi-Fi/Ethernet via NetworkManager (`nmcli`) |
| `services/updater.py` | Moonraker updates; optional vendor OTA; screen TFT flashing |
| `services/camera.py` | Optional webcam snapshots (later) |
| `services/timelapse.py` | Timelapse listing/export/delete via file manager |
| `config.py` | TOML/JSON configuration |
| `logging.py` | Structured logs, redaction of passwords/tokens |

### Event flow

```text
Moonraker WS ──► state.py ──► app.py ──► frame diff ──► panel command queue
                                   ▲
raw touch 0x67 ──► touch.py ───────┘
```

Serial writes are queued and pipelined; ACKs (`bkcmd=3`) free the window.
Frame diffing avoids full-screen redraws, which is important at 115200 baud.

### Screen strategy: compatibility mode first, canvas later

The first version should be a **Python rewrite of the existing client** that
reuses the stock TFT pages/objects as they are. This is the lowest-risk path and
keeps the entire current UI while we port features.

**Compatibility mode (v1):**

- Page/widget IDs are page-scoped enums in `compat/sv08max/pages.py`.
- Page behaviour lives in `screens/<page>.py`, with shared cached writes in
  `screens/widgets.py`; `ui/app.py` dispatches and owns navigation.
- Drive the existing text/value/picture/visibility objects:
  `.txt`, `.val`, `.picc`, `.pco`, `vis`, `tsw`, etc.
- Handle component events:
  - `0x65` page/widget/event (buttons, page IDs, widget IDs)
  - `0x70` Wi-Fi keyboard return
  - `0x71` slider/numeric set
- Port the per-page refresh logic and handlers from the vendor C++ client to
  Python, feature by feature.
- No TFT flashing, no canvas drawing; page 1 remains the stock starting page.

**Canvas mode (later):**

- Use stock page 1 (`TJC_PAGE_STARTING`) as the canvas (confirmed) with
  `sendxy=1`, or page 10 (`TJC_PAGE_MAIN`) as the documented fallback.
- Draw new screens/overlays and handle raw `0x67` touch coordinates.
- Add/replace screens one at a time; compatibility and canvas modes can coexist
  behind a mode switch.

**Custom TFT (future):**

- MIT Slate `none_10` or Apache-2.0 KlipperLCD HMI if we want custom fonts,
  icons, and real widgets.

The vendor source is a **reference for page IDs, object names, and behaviour
only** — do not copy its code. Generate a page/object map from it and verify
each page on the printer. This lets us ship a Python drop-in replacement with
the same screens early, then evolve the UI.

---

## 4. Existing vendor feature inventory → new client

The tables below map the current `zhongchuang` UI to data/actions and the
Moonraker/OS APIs that replace them.

Legend: **P0** = core, **P1** = important, **P2** = later/optional.

### 4.1 Dashboard / main

| Vendor feature | Data / action | New source |
|---|---|---|
| Nozzle, bed, chamber temperature + target | `extruder`, `heater_bed`, `heater_generic chamber_temp` | `printer.objects.subscribe` |
| LED / chamber / Wi-Fi icons | `output_pin caselight`, `heater_generic`, network info | Moonraker objects / OS |
| Print state / progress | `print_stats`, `display_status`, `virtual_sdcard`, `idle_timeout` | subscription |
| Quick actions (heat, LED, home) | G-code | `printer.gcode.script` |

### 4.2 Printing

| Vendor feature | Data / action | New source |
|---|---|---|
| Filename, progress, elapsed/remaining | `print_stats`, `display_status`, metadata | subscription + `server.files.metadata` |
| Speed, flow, Z-offset/babystep | `gcode_move` | subscription + G-code |
| Pause / Resume / Cancel / Stop | print control | `printer.print.pause/resume/cancel` |
| Tune (flow/speed/fan) | G-code | `printer.gcode.script` |
| Filament change during print | macros / G-code | configurable macro |
| Chamber control | `heater_generic` | G-code |

### 4.3 Operate / Tune

| Vendor feature | New source |
|---|---|
| Z-offset / babystep step and +/- | `SET_GCODE_OFFSET`, `gcode_move` |
| Flow / speed percentages | `M221`, `M220`, `gcode_move` |
| Fan speed | `M106`, `fan_generic` |
| Save Z-offset | `Z_OFFSET_APPLY_PROBE` / `SAVE_CONFIG` (confirm) |

### 4.4 Move

| Vendor feature | New source |
|---|---|
| Step size (0.1/1/5/10/50 mm) | UI state |
| Jog X/Y/Z | `printer.gcode.script` (`G91`, `G1`, `G90`) |
| Home all / XY / Z | `G28` |
| Motor release | `M84` |

### 4.5 Temperature / filament

| Vendor feature | New source |
|---|---|
| Set nozzle/bed/chamber temperature | `M104`/`M140`/`SET_HEATER_TEMPERATURE` |
| Preheat PLA/ABS, cool down | G-code macros or direct commands |
| Load / unload / purge | configurable macros (`LOAD_FILAMENT`, `UNLOAD_FILAMENT`) |
| Filament runout sensor | `filament_switch_sensor` |

### 4.6 Files / preview

| Vendor feature | New source |
|---|---|
| Local file list | `server.files.list` / `get_directory` |
| USB file list | Moonraker file root for USB (`sda1`) or OS mount discovery |
| Timelapse file list | `timelapse` file root (if configured) or filesystem |
| Metadata (time/filament/height/thumbnails) | `server.files.metadata`, `server.files.thumbnails` |
| Start print | `printer.print.start` |
| Delete/rename/move/copy | `server.files.delete_file`, `move`, `copy` |
| Preview thumbnail | metadata thumbnail; conversion to TJC image later |

### 4.7 Fans / LED / beeper

| Vendor feature | New source |
|---|---|
| Fan sliders (model/aux/exhaust) | `fan_generic`, `heater_fan`, `M106` |
| LED switch | `output_pin caselight` / `SET_PIN` |
| Beeper | `output_pin sound` / `M300` / TJC `beep` |
| GPIO | `output_pin`/`gcode_macro`; avoid direct GPIO in Python |

### 4.8 Calibration

| Vendor feature | New source |
|---|---|
| Gantry level | `QUAD_GANTRY_LEVEL`, `Z_TILT_ADJUST` |
| Z / probe calibration | `PROBE_CALIBRATE`, `Z_OFFSET_APPLY_PROBE`, `SAVE_CONFIG` |
| Bed mesh | `BED_MESH_CALIBRATE`; `bed_mesh` object for heatmap |
| PID | `PID_CALIBRATE HEATER=...`, `SAVE_CONFIG` |
| Input shaper / vibration | `SHAPER_CALIBRATE`, `resonance_tester` data |
| Eddy / Z-offset | vendor-specific macros; optional, discover via `printer.gcode.help` |
| Self-check / hardware test | G-code, `output_pin`, `query_endstops` |

### 4.9 System / settings

| Vendor feature | New source |
|---|---|
| Language | app i18n |
| About / versions | `server.info`, `machine.system_info`, `machine.update.status` |
| Klipper/Moonraker/system updates | `machine.update.status/refresh/full/recover/rollback` |
| Services start/stop/restart | `machine.services.*` (confirm) |
| Reboot / shutdown | `machine.reboot`, `machine.shutdown` (confirm) |
| Emergency stop | `printer.emergency_stop` (confirm) |
| Factory reset | out of scope / explicit dangerous OS action |
| Logs | `server.files` logs root, `server.logs.rollover` |

### 4.10 Network / Wi-Fi

**Moonraker has no Wi-Fi/network-manager API.** It exposes network info in
`machine.system_info.network`; control must be OS-level.

| Vendor feature | New source |
|---|---|
| Current IP/MAC/SSID | `machine.system_info.network`, `nmcli` |
| Wi-Fi scan/list | `nmcli -t -f ... dev wifi list` |
| Wi-Fi connect | `nmcli connection add/up` or `wpa_supplicant` |
| Wi-Fi toggle | `nmcli radio wifi on/off` |
| Ethernet status | `nmcli`/`ip`; `machine.system_info` |
| Static IP/DHCP | NetworkManager connection profile |

Use NetworkManager if present (it is on this image). Otherwise fall back to
`wpa_supplicant` + `dhcpcd`. Store credentials via NetworkManager, never in
plain logs. This feature needs privileges; see Security.

### 4.11 Updates / OTA / screen firmware

| Feature | Approach |
|---|---|
| Klipper/Moonraker/Mainsail/etc. | **Moonraker update manager** (`machine.update.*`) — preferred |
| OS packages | `machine.update.system` (Moonraker) or `apt` with confirmation |
| Vendor Sovol OTA | vendor `ver.json` over HTTPS + MD5 + `dpkg -i` + reboot; **optional, off by default, explicit confirmation** |
| USB package update | `dpkg -i` from USB — **dangerous; off by default** |
| Screen TFT update | TJC `whmi-wri` / `uart`; optional advanced action, require confirmation and checksum |
| Screen project/HMI | not needed for canvas UI; needed later for real widgets/fonts |

### 4.12 Optional / later

| Feature | Notes |
|---|---|
| Timelapse | list/delete/export via file API; rendering not in scope |
| Camera snapshot | webcam URL + image conversion to TJC format; later |
| Obico | external service; no standard Moonraker API; later |
| PLR / reprint | host-side state or macros; defer; vendor PLR is stock-firmware-specific |
| Job queue / history | `server.job_queue.*`, `server.history.*`; useful |
| Announcements | `server.announcements.*`; show in a notification panel |
| Spoolman / MQTT / sensors | optional integrations |
| Macro buttons | discover `gcode_macro` from `configfile`; configurable allowlist |
| Themes / gestures / sounds | see UI plan |

---

## 5. Moonraker object subscription set

Subscribe to the standard objects:

```text
extruder, heater_bed, heater_generic *, gcode_move, toolhead,
print_stats, display_status, idle_timeout, pause_resume, webhooks,
firmware_retraction, bed_mesh, fan_generic *, heater_fan *, output_pin *,
filament_switch_sensor *, probe, configfile, virtual_sdcard,
exclude_object, quad_gantry_level, z_tilt
```

Vendor-specific optional objects (only if present):

```text
gcode_macro variables, gcode_macro _global_var
```

Do **not** require vendor macros for core features. Use them only for optional
Sovol extras (LED, PLR, etc.) and degrade gracefully.

---

## 6. Non-Moonraker operations

### 6.1 Network (Wi-Fi / Ethernet)

Use NetworkManager via `nmcli` (subprocess or D-Bus). Provide:
- Wi-Fi on/off, scan, connect, disconnect
- Ethernet status
- IP/MAC/SSID display (also from `machine.system_info`)
- Optional static IP/DHCP profile editing

This is OS-specific; hide it behind a service interface so it can be replaced.

### 6.2 Updates

- Use Moonraker update manager for git-repo software.
- For vendor OS/screen packages, implement an **explicit, confirmed** update
  path:
  1. fetch vendor metadata over HTTPS
  2. verify checksum
  3. download to a temp file
  4. show package/version and require confirmation
  5. install with `dpkg -i` (privileged helper)
  6. reboot or restart affected services
- Never auto-install packages from USB. If USB update is enabled, require a
  confirmation and validate package name/checksum.

### 6.3 Screen firmware

The panel can be flashed with a `.tft` using TJC `whmi-wri`/`send_cmd_download`
or the vendor `/home/sovol/uart` tool. This is an advanced action:
- back up the current TFT
- identify panel model
- verify file
- require confirmation
- provide recovery instructions

---

## 7. UI/UX plan

> **Two modes:** compatibility mode keeps the existing stock TFT layouts; canvas
> mode introduces the modern look below. The design below applies to new or
> replaced screens, added incrementally.

### Look

- 480×272 landscape; dark theme by default, optional light theme.
- Cards with subtle rounded corners, a small accent palette, clear typography
  using the panel fonts; avoid relying on vendor pictures.
- Primary navigation: Home, Print, Tune, Files, More.
- Large touch targets (min ~44 px), clear pressed states (redraw with accent).
- Progress bars, temperature cards, status chips, dialogs with destructive
  actions in red.

### Interactions

- Tap, long-press, swipe (raw touch gives coordinates).
- Confirm destructive actions (cancel print, reboot, update, factory reset).
- Toast/banner notifications; error overlays with:
  - ignore-list for known harmless messages
  - timed auto-dismiss for non-fatal messages
  - persistent display for `shutdown`/`error`/MCU faults
- Optional screensaver/dim via TJC `dim`/`sleep`/`thup`.

### Cool features (later)

- Temperature graph drawn with `line`/`fill` using `server.temperature_store`.
- Print progress ring / animated indicator.
- Custom dashboards (choose cards).
- Camera snapshot overlaid on a screen.
- Macro buttons with configurable icons/labels.
- Multiple themes.
- Sounds/beeper alerts.
- Quick actions (preheat, home, mesh, load/unload).
- Bed mesh heatmap.

---

## 8. State model

```python
@dataclass
class PrinterState:
    klippy_state: str
    print: PrintState
    heaters: dict[str, Heater]
    toolhead: Toolhead
    move: MoveState
    fans: dict[str, Fan]
    sensors: Sensors
    mesh: BedMesh | None
    ...
```

- Moonraker WebSocket subscription is the primary source.
- `server.temperature_store` / `server.gcode_store` for graphs/console.
- State changes emit events; screens rebuild frames only when relevant data
  changes.
- Keep a small cache with timestamps; reconnect/resubscribe on WS loss.

---

## 9. Configuration

Example `config.toml`:

```toml
[panel]
port = "/dev/ttyS4"
baud = 115200
canvas_page = 1          # stock TJC_PAGE_STARTING; fallback: 10 (MAIN)
fast_baud = 921600        # optional, test reliability
font_small = 1
font_text = 0
font_big = 2

[moonraker]
url = "http://localhost:7125"
websocket = "ws://localhost:7125/websocket"
# or socket = "/home/sovol/printer_data/comms/moonraker.sock"

[ui]
theme = "dark"
language = "en"
start_screen = "home"
error_auto_dismiss_sec = 8
ignored_errors = ["Unknown command: LOG_Z"]

[features]
network = true
vendor_ota = false
usb_update = false
screen_flash = false
camera = false
timelapse = true
```

---

## 10. Packaging and service

- Python 3.9 on Debian 11.
- `requirements.txt`: `pyserial`, `websockets`, `aiohttp`, `tomli` (Python <3.11),
  optional `Pillow` for thumbnails.
- Install:
  ```bash
  python3 -m venv /home/sovol/crazycapy-sv08max-panel/venv
  /home/sovol/crazycapy-sv08max-panel/venv/bin/pip install -r requirements.txt
  ```
- systemd unit `crazycapy-sv08max-panel.service`:
  ```ini
  [Unit]
  Description=SV08 Max TJC panel client
  After=network-online.target moonraker.service
  Wants=network-online.target
  Conflicts=makerbase-client.service

  [Service]
  Type=simple
  ExecStart=/home/sovol/crazycapy-sv08max-panel/venv/bin/python -m crazycapy_sv08max_panel
  Restart=always
  RestartSec=3
  # user: see Security

  [Install]
  WantedBy=multi-user.target
  ```
- Disable the vendor client while testing:
  ```bash
  sudo systemctl disable --now makerbase-client.service
  sudo systemctl enable --now crazycapy-sv08max-panel.service
  ```
- Rollback:
  ```bash
  sudo systemctl disable --now crazycapy-sv08max-panel.service
  sudo systemctl enable --now makerbase-client.service
  ```

---

## 11. Security

- Prefer running as a **non-root** user:
  - udev rule / group for `/dev/ttyS4` (e.g. `dialout`)
  - NetworkManager access (group/polkit) for Wi-Fi
  - a small privileged helper for updates/services/reboot, or a narrow
    sudoers file
- If root is unavoidable initially, still:
  - never build shell strings from file names or user input;
  - use `subprocess` with argument lists, not `shell=True`;
  - validate paths and package names;
  - never log passwords/tokens;
  - require confirmation for destructive actions.
- Do not auto-hide Klipper `shutdown`/`error` states.
- Do not auto-install packages from USB.
- Keep the vendor client as a fallback; keep a backup of the stock TFT.

---

## 12. Testing

- **Unit tests:** TJC command encoding, 0x67 parser, hit-testing, frame diff,
  state merge, error filter, config parsing.
- **Protocol tests:** fake serial device (pty) with canned return data.
- **Integration:** mock Moonraker WebSocket/HTTP server; test subscribe,
  reconnect, file list, print actions.
- **Hardware:** canvas/button test, home, temps, print start/pause/cancel,
  file list, network, update confirmation.
- **Regression:** no unintended writes during read-only screens.

---

## 13. Milestones

### M0 — scaffold + compatibility protocol (P0)
- Repo, license, config, logging, development setup.
- Panel serial driver, handshake, `bkcmd`, command builder.
- Component event parser (`0x65`, `0x70`, `0x71`) and page/widget map from the
  vendor source (reference only).
- Compatibility-mode page navigation; no canvas yet.
- systemd unit and rollback instructions.
- A way to switch between the used code this or original. Could be via ssh and in the future some config from the printer web ui (later) but as this might not work good it should be easy to run original code if needed in a really easy way.

### M1 — dashboard via stock pages (P0)

**Status: complete.** Page 10 is the idle dashboard; active prints switch to
page 21, which is the intended dashboard transition.

- Moonraker client + state subscription.
- Drive `TJC_PAGE_MAIN` objects: temps, targets, print state, progress, quick
  actions.
- Existing main-page button/event handlers.
- Error notifications with ignore list and timed dismissal.
- Navigation across existing pages.

### M2 — print / tune / temperature / move via stock pages (P0)

**Status: complete.** Move page 37, move-error page 38, and homing page 39 are
implemented, including relative jog, home, motor release, and Z clamping.

- Port `TJC_PAGE_PRINTING`, `TJC_PAGE_OPERATE`, `TJC_PAGE_MOVE`, and the
  temperature pages.
- Pause/resume/cancel, speed/flow/fan/Z-offset, jog/home/motors off.
- Confirmation dialogs for destructive actions.

### M2a — printing lifecycle follow-up (P0)
- [x] Port page 36: print-finished summary (filename, duration, done/reprint).
- [x] Port page 33: stopping progress while cancelling.
- [x] Port page 24: filament error/runout safety page.
- Port pages 23/25–31 only if the stock filament state machine is ported; the
  current direct-macro flow bypasses them.
- Pages 34/35 are not needed and are unused (the save-Z-offset branch is commented out; not applicable to Eddy).

### M3 — files / preview / job queue via stock pages (P1)
- Port `TJC_PAGE_FILE_LIST`, `TJC_PAGE_PREVIEW`, timelapse list.
- Metadata + thumbnails.
- Use page-21 `exp0` (`ram/160.jpg`) for the print-file thumbnail first.
- Start print, delete/rename/move/copy.
- Job queue/history (optional).

### M4 — filament / fans / calibration via stock pages (P1)
- Port filament, fan/LED, calibration, PID, shaper pages.
- Bed mesh heatmap, gantry/Z/PID/shaper screens.
- Macro buttons (configurable).

### M5 — system / network / updates via stock pages (P1)
- Port system/about/update/services pages.
- Wi-Fi/Ethernet screens.
- Moonraker update manager UI.
- Optional vendor OTA / USB / screen flashing (guarded).

### M6 — canvas mode + custom screens (P1/P2)
- Enable raw touch (`0x67`) and canvas page 1 (fallback 10).
- Draw modern custom screens/overlays; add/replace screens gradually.
- Optional custom TFT (`none_10`, Slate/KlipperLCD) for fonts/icons/widgets.
- Themes, gestures, sounds, screensaver.

### M7 — extras + distribution (P1/P2)
- Timelapse, camera snapshots, Obico, PLR.
- i18n, graphs, custom dashboards.
- `install.sh`, venv setup, `.deb` later.
- README, screenshots, troubleshooting, release.

### Saved backlog / later

- **Filament flow:** current implementation uses `LOAD_FILAMENT` and
  `UNLOAD_FILAMENT` directly; `BUFFER_LONG_UNLOAD_FILAMENT` is exposed only when
  its buffer stepper is detected. TODO: evaluate whether this is good enough or
  port the stock multi-step filament state machine.

- `exp0` on page 21 is an external-picture placeholder. First use it for the
  stock print-file thumbnail (`.thumbs`/metadata), then optionally a camera
  snapshot every 30 s.
- Both need the TJC file-upload path: `twfile`, framed binary data, CRC, and
  ACK handling. Camera snapshots are available locally from crowsnest
  (`http://localhost:8080/?action=snapshot`).

---

## 14. Risks and open questions

1. **Fonts/text on the stock TFT**: confirm `xstr` font IDs (0/1/2) and text
   rendering. Fallback: draw text via hidden text objects or a custom TFT.
2. **Canvas page**: stock page 1 is confirmed and selected; page 10 + fill is
   the fallback. A custom TFT (`none_10`) is the future clean option.
3. **Network privileges**: Wi-Fi/ETH need NetworkManager access; decide
   non-root + helper vs root.
4. **Vendor OTA**: security and trust; keep off by default; prefer Moonraker
   update manager. Maybe not wished for when using stock klipper.
5. **Camera**: converting snapshots to TJC image format is non-trivial; defer.
6. **PLR**: generic implementation is risky; defer or keep optional. Not available right now in stock klipper.
7. **Serial speed**: 115200 is safe; 921600 may improve redraw but needs testing.
8. **Moonraker API drift**: pin supported Moonraker versions; feature-detect
   optional APIs.

---

## 15. References

- Moonraker API docs: `https://moonraker.readthedocs.io/` (external API)
- `b-scherer/neptune-ui` — MIT canvas architecture, raw touch, frame diffing
- `OpenNeptune3D/display_connector` — GPLv3, TJC/Moonraker reference (no code copy)
- `frap129/klipmi` — GPLv3, generic TJC/Klipper framework (no code copy)
- `OpenNeptune3D/display_firmware` — MIT Slate/Neptune 4 HMI + TFT for TJC4827X243
- `joakimtoe/KlipperLCD` — Apache-2.0 KlipperLCD HMI + TFT for TJC4827X243 family
- `cmyfqwq/tjc-hmi-toolkit` — MIT `.HMI` editing/repacking
- `t1ngyu/neptune-screen` — Python TJC handshake/firmware reference
- Vendor `zhongchuang` source — proprietary/unlicensed; behaviour reference only

---

## 16. License

This project is licensed under the **MIT License**. See `LICENSE`.

Do not copy GPLv3 code into this project. No vendor source or vendor TFT is
redistributed.
