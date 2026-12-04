"""Frozen-app entry point for the portable exe and the installer.

Kept separate from nova/app.py so the package stays importable as a library.
"""
from __future__ import annotations

import ctypes
import multiprocessing
import os
import sys
import traceback


def _show_error(exc: BaseException) -> None:
    detail = traceback.format_exc()
    try:
        from nova.config import APP_DIR

        APP_DIR.mkdir(parents=True, exist_ok=True)
        (APP_DIR / "crash.log").write_text(detail, encoding="utf-8")
    except Exception:
        pass
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(
                None,
                f"Nova could not start.\n\n{exc}\n\n"
                "Details were written to %APPDATA%\\NovaPC\\crash.log",
                "Nova PC",
                0x10,
            )
        except Exception:
            pass


def main() -> int:
    multiprocessing.freeze_support()
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NovaPC.App")
        except Exception:
            pass

    from nova.app import main as app_main

    return app_main()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 - last-resort crash handler
        _show_error(exc)
        sys.exit(1)
