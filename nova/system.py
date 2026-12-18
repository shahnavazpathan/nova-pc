"""Lightweight Windows device statistics for the UI and model picker.

Only the standard library is used. Values are in gigabytes (GiB) and are safe
to call from request threads.
"""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
from pathlib import Path


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _gb(value: int | float) -> float:
    return round(float(value) / (1024**3), 2)


def _cpu_name() -> str:
    # platform.processor() is often blank on Windows. The registry value is
    # friendlier ("Intel(R) Core(TM) i5-3330S CPU @ 2.70GHz").
    try:
        import winreg  # type: ignore

        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
        )
        value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        winreg.CloseKey(key)
        if value:
            return str(value).strip()
    except Exception:
        pass
    return (platform.processor() or platform.machine() or "Unknown CPU").strip()


def _memory() -> tuple[float, float, float]:
    try:
        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("GlobalMemoryStatusEx failed")
        total = _gb(status.ullTotalPhys)
        free = _gb(status.ullAvailPhys)
        used = max(0.0, round(total - free, 2))
        return total, free, used
    except Exception:
        # Fallback for non-Windows development environments.
        try:
            total = _gb(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
            free = _gb(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES"))
            return total, free, max(0.0, round(total - free, 2))
        except Exception:
            return 0.0, 0.0, 0.0


def _disk() -> tuple[float, float, float, str]:
    drive = os.environ.get("SystemDrive", "C:").rstrip("\\/") or "C:"
    root = f"{drive}\\"
    try:
        usage = shutil.disk_usage(root)
    except Exception:
        try:
            usage = shutil.disk_usage(Path.home())
            root = str(Path.home())
        except Exception:
            return 0.0, 0.0, 0.0, root
    total = _gb(usage.total)
    free = _gb(usage.free)
    return total, free, max(0.0, round(total - free, 2)), root


def snapshot() -> dict:
    """Return the current RAM, disk and CPU state."""
    ram_total, ram_free, ram_used = _memory()
    disk_total, disk_free, disk_used, disk_root = _disk()
    return {
        "cpu": _cpu_name(),
        "cores": os.cpu_count() or 0,
        "os": f"Windows {platform.version()}",
        "ram_total_gb": ram_total,
        "ram_free_gb": ram_free,
        "ram_used_gb": ram_used,
        "ram_percent": round((ram_used / ram_total) * 100) if ram_total else 0,
        "disk_root": disk_root,
        "disk_total_gb": disk_total,
        "disk_free_gb": disk_free,
        "disk_used_gb": disk_used,
        "disk_percent": round((disk_used / disk_total) * 100) if disk_total else 0,
    }


def summary() -> str:
    """A short human-readable summary used by the system_info tool."""
    info = snapshot()
    return (
        f"{info['cpu']} - {info['cores']} cores\n"
        f"RAM: {info['ram_free_gb']:.1f} GB free of {info['ram_total_gb']:.1f} GB\n"
        f"{info['disk_root']} {info['disk_free_gb']:.1f} GB free of "
        f"{info['disk_total_gb']:.1f} GB\n"
        f"{info['os']}"
    )
