from __future__ import annotations

import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from .backend import Zfs  # noqa: E402
from .window import MainWindow  # noqa: E402

APP_ID = "io.github.tak21.ZfsGui"


class ZfsGuiApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.window: MainWindow | None = None

    def do_activate(self):
        if self.window is None:
            self.window = MainWindow(self, Zfs())
        self.window.present()


def main() -> int:
    return ZfsGuiApp().run(sys.argv)
