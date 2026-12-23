#!/usr/bin/env python3
"""Regenerate the Windows shortcut icon from the Common-Python SVG.

Developer tool only: requires Inkscape on PATH, not on installer build runners.
"""
import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SIZES = (16, 24, 32, 48, 64, 128, 256)


def generate(svg: Path, destination: Path) -> None:
    svg = svg.resolve(strict=True)
    source = svg.read_bytes().replace(b'\r\n', b'\n').replace(b'\r', b'\n')
    with tempfile.TemporaryDirectory() as directory:
        images = []
        # Render the same immutable bytes for all sizes.
        local_svg = Path(directory) / "source.svg"
        local_svg.write_bytes(source)
        for size in SIZES:
            png = Path(directory) / f"{size}.png"
            subprocess.run(
                ["inkscape", str(local_svg), f"--export-filename={png}",
                 f"--export-width={size}", f"--export-height={size}"],
                check=True,
            )
            images.append(png.read_bytes())

    # ICO directory with lossless PNG entries (supported by Windows Vista+).
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries = []
    for size, data in zip(SIZES, images, strict=True):
        dim = size % 256
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(header + b"".join(entries) + b"".join(images))
    destination.with_suffix(".svg.sha256").write_text(
        hashlib.sha256(source).hexdigest() + "\n", encoding="ascii"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path, help="Common-Python mt5-data-manager.svg")
    args = parser.parse_args()
    generate(args.svg, ROOT / "packaging/windows/marketforge-data-manager.ico")
