"""Removable drive detection on Windows — no external dependencies."""

import ctypes
import string
from pathlib import Path

DRIVE_REMOVABLE = 2


def list_removable() -> list[tuple[str, str]]:
    """Return [(path, display_label), ...] for all removable drives."""
    result = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for letter in string.ascii_uppercase:
        if bitmask & 1:
            path = f"{letter}:\\"
            if ctypes.windll.kernel32.GetDriveTypeW(path) == DRIVE_REMOVABLE:
                label = _volume_label(path) or "Removível"
                result.append((path, f"{letter}:  [{label}]"))
        bitmask >>= 1
    return result


def latest_removable() -> tuple[str, str] | None:
    """Return the drive with the highest letter (most recently inserted), or None."""
    drives = list_removable()
    return drives[-1] if drives else None


def _volume_label(path: str) -> str:
    buf = ctypes.create_unicode_buffer(256)
    ctypes.windll.kernel32.GetVolumeInformationW(path, buf, 256, None, None, None, None, 0)
    return buf.value
