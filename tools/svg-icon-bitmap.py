#!/usr/bin/env python3
"""Render an SVG icon to 24x24 monochrome bitmap rows for the TFT canvas."""

from __future__ import annotations

import argparse
import io
from pathlib import Path
from typing import List


def render_rows(path: Path, size: int, threshold: int) -> List[str]:
    try:
        import cairosvg
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - developer-only tool
        raise SystemExit(
            "Install developer dependencies first: "
            "python3 -m pip install cairosvg pillow"
        ) from exc

    svg = path.read_text(encoding="utf-8").replace("currentColor", "#ffffff")
    scale = 4
    png = cairosvg.svg2png(
        bytestring=svg.encode("utf-8"),
        output_width=size * scale,
        output_height=size * scale,
    )
    alpha = Image.open(io.BytesIO(png)).convert("RGBA").getchannel("A")
    alpha = alpha.resize((size, size), Image.LANCZOS)
    return [
        "".join(
            "#" if alpha.getpixel((x, y)) > threshold else "."
            for x in range(size)
        )
        for y in range(size)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path)
    parser.add_argument("--name", default="")
    parser.add_argument("--size", type=int, default=24)
    parser.add_argument("--threshold", type=int, default=70)
    args = parser.parse_args()

    rows = render_rows(args.svg, args.size, args.threshold)
    if args.name:
        print(f'    "{args.name}": (')
    for row in rows:
        print(f'        "{row}",')
    if args.name:
        print("    ),")


if __name__ == "__main__":
    main()
