"""Entry point."""

from __future__ import annotations

import argparse
import asyncio
from typing import List, Optional

from . import __version__
from .config import load_config
from .logging import setup_logging
from .moonraker.state import PrinterState


async def _run(
    config,
    fake_print: bool = False,
    dry_run: bool = False,
    real_gcode: bool = False,
    start_page: int | None = None,
) -> None:
    from .ui.app import App

    # Build the app inside the running loop: Python 3.9 binds asyncio
    # primitives (Queue/Lock) to the loop that exists at creation time.
    state = PrinterState()
    state.messages.configure(
        config.ui.ignored_errors, config.ui.error_auto_dismiss_sec
    )
    state.fake_print = fake_print
    state.dry_run = dry_run
    state.real_gcode = real_gcode
    app = App(config, state, start_page)
    await app.run()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="crazycapy-sv08max-panel")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument("--config", default=None, help="TOML config path")
    parser.add_argument("--log-level", default="INFO")
    parser.add_argument(
        "--log-file",
        default=None,
        help="write logs to this file in addition to stderr",
    )
    parser.add_argument(
        "--fake-print",
        action="store_true",
        help="keep a fake printing state for UI/control testing",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="log gcode instead of sending it to the printer",
    )
    parser.add_argument(
        "--real-gcode",
        action="store_true",
        help="allow real gcode while fake-print state is active",
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=None,
        help="open this page on startup for developer testing",
    )
    args = parser.parse_args(argv)

    setup_logging(args.log_level, args.log_file)
    config = load_config(args.config)
    try:
        asyncio.run(
            _run(
                config,
                args.fake_print,
                args.dry_run,
                args.real_gcode,
                args.start_page,
            )
        )
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
