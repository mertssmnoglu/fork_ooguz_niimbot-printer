"""Zebra QLn320 (QLn series) printing over serial using CPCL graphics."""

from __future__ import annotations

import os
import time
from typing import Callable

import serial

from niimbot_printer.printer import PrinterError

__all__ = ["ZEBRA_QLN320_MAX_WIDTH_PX", "build_cpcl", "print_raster_zebra"]

# QLn320: 203 dpi, 72 mm print width = 576 dots.
ZEBRA_QLN320_MAX_WIDTH_PX = 576


def build_cpcl(width: int, height: int, rows: list[list[int]], copies: int = 1, feed: bool = True) -> bytes:
    """CPCL job: one full-label bitmap (``EG``, ASCII-hex data) at the origin."""
    bpr = width // 8
    hex_data = "".join(f"{b:02X}" for row in rows for b in row)
    lines = [
        f"! 0 203 203 {height} {max(1, min(99, int(copies)))}",
        f"PAGE-WIDTH {width}",
        f"EG {bpr} {height} 0 0 {hex_data}",
    ]
    if feed:
        lines.append("FORM")  # advance to the next label gap / form length
    lines.append("PRINT")
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def print_raster_zebra(
    port_path: str,
    width: int,
    height: int,
    rows: list[list[int]],
    *,
    copies: int = 1,
    baud: int = 19200,
    debug: Callable[[str], None] | None = None,
) -> None:
    if width > ZEBRA_QLN320_MAX_WIDTH_PX:
        raise PrinterError(f"Zebra QLn320 image must be at most {ZEBRA_QLN320_MAX_WIDTH_PX} pixels wide")
    if width % 8:
        raise PrinterError("Image width must be a multiple of 8")
    if len(rows) != height:
        raise PrinterError(f"Expected {height} rows, got {len(rows)}")

    data = build_cpcl(width, height, rows, copies)
    if debug:
        debug(f"zebra CPCL: {len(data)} bytes, {copies} copies, {baud} baud")
    if _is_usb_printer_node(port_path):
        _write_usb_printer(port_path, data)
        return
    s = serial.Serial(port_path, baudrate=int(baud), timeout=2, write_timeout=15)
    try:
        for i in range(0, len(data), 1024):
            s.write(data[i : i + 1024])
        s.flush()
        time.sleep(0.5 + 0.3 * max(1, int(copies)))  # let the job drain before closing
    finally:
        s.close()


def _is_usb_printer_node(path: str) -> bool:
    """``/dev/usb/lpN`` (or a symlink such as ``/dev/zebra-qln320`` to one): USB printer class, not a tty."""
    real = os.path.realpath(path)
    return real.startswith("/dev/usb/lp")


def _write_usb_printer(path: str, data: bytes) -> None:
    """Raw write to a kernel ``usblp`` node (pyserial cannot open these)."""
    try:
        fd = os.open(path, os.O_WRONLY)
    except PermissionError as e:
        raise PrinterError(
            f"No permission for {path}. Install packaging/udev/60-zebra-qln320.rules "
            "(see README: Zebra QLn320 on Linux) or add yourself to the 'lp' group."
        ) from e
    except OSError as e:
        raise PrinterError(f"Cannot open {path}: {e}") from e
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view[:4096])
            view = view[n:]
    finally:
        os.close(fd)  # usblp flushes pending writes on close
