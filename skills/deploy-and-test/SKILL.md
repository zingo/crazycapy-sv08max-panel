---
name: deploy-and-test
description: Use when deploying or testing the CrazyCapy SV08 Max Panel client on the Sovol SV08 Max printer over SSH, or when the panel app connects but does not update or keeps disconnecting. Covers rsync deploy, safe test with stock-UI restore, logs, and known Python 3.9/Moonraker pitfalls.
---

# Deploy and test CrazyCapy SV08 Max Panel

## Printer facts

- Development path on printer: `/home/sovol/crazycapy-sv08max-panel_dev`
- Installed path on printer: `/home/sovol/crazycapy-sv08max-panel`
- Stock service: `makerbase-client.service`
- Installed service: `crazycapy-sv08max-panel.service` — test scripts stop it temporarily and restore the boot-enabled UI: installed panel when enabled, otherwise stock `makerbase-client`.
- Panel: TJC4827X243_011C, 480×272, `/dev/ttyS4` @ 115200 8N1
- Only one process can own `/dev/ttyS4`. The stock and new apps cannot run in
  parallel; Mainsail/Moonraker can.

## Deploy from the PC

```bash
tools/deploy.sh
# optional overrides (PRINTER is an example SSH target):
PRINTER="sovol@<printer-ip>"  # replace with your printer SSH target
REMOTE="$PRINTER" DEST=/home/sovol/crazycapy-sv08max-panel_dev tools/deploy.sh
```

`tools/deploy.sh` uses rsync when available on both ends and falls back to tar
over ssh. It excludes `.git/`, `venv/`, `__pycache__/`, `*.pyc`, and
`crazycapy-sv08max-panel.toml` so the printer config is not overwritten. It
also refuses to deploy into a destination containing `.git`, so it cannot
pollute the installed checkout and block Mainsail/Moonraker updates. Never
override `DEST` to `/home/sovol/crazycapy-sv08max-panel`; update installed
copies with Update Manager or `git pull` + service restart.

On the printer, once:

```bash
cd /home/sovol/crazycapy-sv08max-panel_dev
./install.sh
nano crazycapy-sv08max-panel.toml
```

## Safe manual test

```bash
cd /home/sovol/crazycapy-sv08max-panel_dev
sudo tools/test-panel.sh
```

The script:

1. stops `makerbase-client`;
2. runs `venv/bin/python -m crazycapy_sv08max_panel --config crazycapy-sv08max-panel.toml`;
3. restores the boot-enabled UI (`crazycapy-sv08max-panel` when enabled, otherwise `makerbase-client`) on exit, error, or Ctrl+C.

## Automated/remote test (agent use)

Run the test in a new session so it survives the SSH command, wait, then signal
the Python process so the script restores the boot-enabled UI:

```bash
PRINTER="sovol@<printer-ip>"  # replace with your printer SSH target
ssh -o BatchMode=yes "$PRINTER" \
  'cd /home/sovol/crazycapy-sv08max-panel_dev && sudo setsid tools/test-panel.sh >/tmp/crazycapy-sv08max-panel-test.log 2>&1 &'

sleep 30

PRINTER="sovol@<printer-ip>"  # replace with your printer SSH target
ssh -o BatchMode=yes "$PRINTER" \
  'sudo pkill -INT -f "crazycapy_sv08max_panel --config" || true; sleep 3; \
   echo "crazycapy: $(systemctl is-active crazycapy-sv08max-panel)"; \
   echo "makerbase-client: $(systemctl is-active makerbase-client)"; \
   pgrep -af "crazycapy_sv08max_panel --config" || true; \
   echo "--- log ---"; cat /tmp/crazycapy-sv08max-panel-test.log'
```

Expected after cleanup:

- whichever UI is boot-enabled is active (installed panel if enabled, otherwise `makerbase-client`)
- no `crazycapy_sv08max_panel --config` process
- log ends with `Restoring UI (...)` naming the boot-enabled service

If the Python process was already dead, the script has already restored the
boot-enabled UI.

## Expected startup log

```text
moonraker: connected to ws://localhost:7125/websocket
moonraker: identifying
moonraker: response server.connection.identify id=...
moonraker: listing objects
moonraker: response printer.objects.list id=...
moonraker: subscribing to 7 objects: [...]
moonraker: response printer.objects.subscribe id=...
moonraker: subscribed to 7 objects
```

The stock UI looks unchanged by design: compatibility mode drives the existing
TFT pages/objects. Verify the process is running and values update, not that the
layout looks different.

## Known pitfalls / fixes

- **Python 3.9 asyncio loop binding:** `asyncio.Queue`/`Lock` bind to the loop at
  creation. Build `App` inside `asyncio.run()` via `__main__._run()`. Creating it
  before `asyncio.run()` causes
  `got Future attached to a different loop`.
- **Moonraker WebSocket timeouts:** start the receive task before sending
  requests, or responses are never read and every request times out after 10 s.
- **Subscribe hangs with large object set:** subscribe to the minimal set:
  `extruder`, `heater_bed`, `heater_generic chamber_temp`, `gcode_move`,
  `toolhead`, `print_stats`, `display_status`, `webhooks`. Avoid `configfile`,
  `bed_mesh`, and peripherals in the initial subscription.
- **Shutdown warning:**
  `panel: serial read failed: an integer is required (got type NoneType)`
  can appear when the reader thread is torn down during termination. It is
  harmless during a test exit but should be fixed later.
- **Screen looks unmodified:** expected in compatibility mode. Check
  `pgrep -af crazycapy_sv08max_panel` and `systemctl is-active makerbase-client`; during a
  test the stock service must be inactive.
- **Still stuck:** run manually with debug logs:

  ```bash
  sudo systemctl stop makerbase-client
  cd /home/sovol/crazycapy-sv08max-panel_dev
  sudo ./venv/bin/python -m crazycapy_sv08max_panel --config crazycapy-sv08max-panel.toml --log-level DEBUG
  ```

## Permanent switch (only after verification)

```bash
# new
sudo systemctl disable --now makerbase-client
sudo systemctl enable --now crazycapy-sv08max-panel

# back to stock
sudo systemctl disable --now crazycapy-sv08max-panel
sudo systemctl enable --now makerbase-client
```

## Useful checks

```bash
pgrep -af crazycapy_sv08max_panel
systemctl is-active makerbase-client
systemctl is-active crazycapy-sv08max-panel
journalctl -u makerbase-client -b --no-pager | tail
cat /tmp/crazycapy-sv08max-panel-test.log
```
