# Skill: map a stock TFT page

Use when mapping a page/object layout for compatibility mode.

1. Do not commit the vendor `.tft`, `.HMI`, extracted pictures, or generated
   HTML with vendor assets. For SV08 Max, the newer screen firmware is the
   separate `SV08 MAX screen firmware klipper-1.0.8.tft` link in
   `docs/developer.md`; the 2.2.0 `.deb` contains an older TFT.
2. Install `nxwright` locally if needed (Python 3.11+; Apache-2.0/OFL):
   `pip install "nxwright @ git+https://github.com/nixiewright/nxwright.git"`.
3. Render a page:
   `python3 tools/tft-page-html.py /path/to/printer.tft <page> -o page.html`
4. Inspect names/code with:
   `nxwright tft-listing /path/to/printer.tft`
5. Use `tools/probe-page.sh <page>` on the printer when the TFT is unavailable
   or to verify current flashed object names.
6. Move only the minimal page/widget IDs needed into
   `crazycapy_sv08max_panel/compat/sv08max/`; keep vendor assets out of git.
