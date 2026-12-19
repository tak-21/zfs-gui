"""Run the root helper through pkexec, without blocking the GTK main loop."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from typing import Callable

from gi.repository import GLib

INSTALLED_HELPER = "/usr/libexec/zfs-gui/zfs-gui-helper"
DEV_HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "helper.py")


def helper_argv() -> list[str]:
    if os.path.exists(INSTALLED_HELPER):
        # The installed polkit policy names this path, so the dialog shows our message
        # and the password is remembered for a few minutes.
        return ["pkexec", INSTALLED_HELPER]
    # Development: run the helper from the source tree (generic polkit dialog).
    return ["pkexec", "/usr/bin/python3", "-I", DEV_HELPER]


def run_helper(args: list[str], on_done: Callable[[dict], None],
               stdin: str | None = None) -> None:
    """Run the helper in a thread; on_done(result) is called in the GTK main loop.

    result always has "ok"; on failure it has "error".
    """

    def work():
        try:
            proc = subprocess.run(helper_argv() + args, input=stdin or "",
                                  capture_output=True, text=True, check=False)
            if proc.returncode in (126, 127) and not proc.stdout.strip():
                result = {"ok": False, "cancelled": proc.returncode == 126,
                          "error": "Die Anmeldung als Administrator wurde abgebrochen."
                          if proc.returncode == 126 else
                          (proc.stderr.strip() or "Nicht berechtigt.")}
            else:
                try:
                    result = json.loads(proc.stdout.strip().splitlines()[-1])
                except (json.JSONDecodeError, IndexError):
                    result = {"ok": False,
                              "error": proc.stderr.strip() or "Unerwartete Antwort des Helfers"}
        except FileNotFoundError:
            result = {"ok": False, "error": "pkexec wurde nicht gefunden (Paket polkitd/pkexec)."}
        GLib.idle_add(lambda: (on_done(result), False)[1])

    threading.Thread(target=work, daemon=True).start()
