"""Dialogs for actions that change something."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango  # noqa: E402

from . import catalog  # noqa: E402
from .backend import Prop  # noqa: E402


def message(parent, text: str, secondary: str = "",
            kind: Gtk.MessageType = Gtk.MessageType.INFO):
    dlg = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=kind,
                            buttons=Gtk.ButtonsType.CLOSE, text=text)
    if secondary:
        dlg.format_secondary_text(secondary)
    dlg.run()
    dlg.destroy()


def confirm(parent, text: str, secondary: str, ok_label: str,
            danger_check: str | None = None) -> bool:
    """Yes/no question. With danger_check the OK button needs a ticked checkbox first."""
    dlg = Gtk.MessageDialog(transient_for=parent, modal=True,
                            message_type=Gtk.MessageType.WARNING if danger_check
                            else Gtk.MessageType.QUESTION,
                            text=text)
    dlg.format_secondary_markup(secondary)
    dlg.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
    ok = dlg.add_button(ok_label, Gtk.ResponseType.OK)
    dlg.set_default_response(Gtk.ResponseType.CANCEL)
    if danger_check:
        ok.get_style_context().add_class(Gtk.STYLE_CLASS_DESTRUCTIVE_ACTION)
        check = Gtk.CheckButton(label=danger_check)
        ok.set_sensitive(False)
        check.connect("toggled", lambda c: ok.set_sensitive(c.get_active()))
        dlg.get_message_area().pack_start(check, False, False, 6)
        check.show()
    else:
        ok.get_style_context().add_class(Gtk.STYLE_CLASS_SUGGESTED_ACTION)
    result = dlg.run() == Gtk.ResponseType.OK
    dlg.destroy()
    return result


def _dialog(parent, title: str, ok_label: str) -> tuple[Gtk.Dialog, Gtk.Box]:
    dlg = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    dlg.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
    ok = dlg.add_button(ok_label, Gtk.ResponseType.OK)
    ok.get_style_context().add_class(Gtk.STYLE_CLASS_SUGGESTED_ACTION)
    dlg.set_default_response(Gtk.ResponseType.OK)
    box = dlg.get_content_area()
    box.set_border_width(12)
    box.set_spacing(8)
    return dlg, box


def ask_passphrase(parent, dataset: str) -> str | None:
    dlg, box = _dialog(parent, "Entsperren", "Entsperren")
    box.pack_start(Gtk.Label(label=f"Passphrase für „{dataset}“:", xalign=0), False, False, 0)
    entry = Gtk.Entry(visibility=False, activates_default=True, width_chars=40)
    entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    box.pack_start(entry, False, False, 0)
    dlg.show_all()
    result = entry.get_text() if dlg.run() == Gtk.ResponseType.OK else None
    dlg.destroy()
    return result


class ImportDialog(Gtk.Dialog):
    """Choose a pool to import, and where to mount it."""

    def __init__(self, parent, pools: list[dict]):
        super().__init__(title="Pool importieren", transient_for=parent, modal=True)
        self.set_default_size(640, 480)
        self.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
        self.ok = self.add_button("Importieren", Gtk.ResponseType.OK)
        self.ok.get_style_context().add_class(Gtk.STYLE_CLASS_SUGGESTED_ACTION)
        box = self.get_content_area()
        box.set_border_width(12)
        box.set_spacing(8)

        self.store = Gtk.ListStore(str, str, str, str, str)  # name, state, id, status, config
        for p in pools:
            if p.get("name_in_use"):
                p["status"] = ("Ein importierter Pool heißt bereits so. Import nur unter "
                               "anderem Namen möglich (noch nicht unterstützt). "
                               + p.get("status", ""))
            self.store.append([p["name"], p["state"], p["id"],
                               p.get("status", "").strip(), p.get("config", "")])
        view = Gtk.TreeView(model=self.store)
        for i, title in enumerate(["Pool", "Zustand", "ID"]):
            view.append_column(Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i))
        self.selection = view.get_selection()
        self.selection.connect("changed", self._on_selected)
        sc = Gtk.ScrolledWindow(min_content_height=110)
        sc.add(view)
        box.pack_start(Gtk.Label(label="Gefundene Pools, die nicht importiert sind:", xalign=0),
                       False, False, 0)
        box.pack_start(sc, False, True, 0)

        self.details = Gtk.Label(xalign=0, yalign=0, selectable=True, wrap=True)
        self.details.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        dsc = Gtk.ScrolledWindow(vexpand=True)
        dsc.add(self.details)
        box.pack_start(dsc, True, True, 0)

        self.use_altroot = Gtk.CheckButton(label="An einem anderen Ort einhängen (altroot):")
        self.use_altroot.set_active(True)
        self.altroot = Gtk.Entry(hexpand=True)
        browse = Gtk.Button(label="Auswählen…")
        browse.connect("clicked", self._browse)
        self.use_altroot.connect("toggled", lambda c: (self.altroot.set_sensitive(c.get_active()),
                                                       browse.set_sensitive(c.get_active())))
        row = Gtk.Box(spacing=6)
        row.pack_start(self.altroot, True, True, 0)
        row.pack_start(browse, False, False, 0)
        box.pack_start(self.use_altroot, False, False, 0)
        box.pack_start(row, False, False, 0)
        hint = Gtk.Label(xalign=0, wrap=True)
        hint.set_markup("<small>Alle Einhängepunkte des Pools werden unter diesem Ordner "
                        "angelegt. Das verhindert, dass ein fremdes System z. B. über "
                        "„/“ eingehängt wird.</small>")
        box.pack_start(hint, False, False, 0)

        self.mount = Gtk.CheckButton(label="Datasets nach dem Import einhängen")
        self.mount.set_active(True)
        self.readonly = Gtk.CheckButton(label="Nur lesend importieren")
        box.pack_start(self.mount, False, False, 0)
        box.pack_start(self.readonly, False, False, 0)

        self._auto_altroot = ""
        if len(self.store):
            self.selection.select_iter(self.store.get_iter_first())
        self.show_all()

    def _on_selected(self, sel):
        model, it = sel.get_selected()
        self.ok.set_sensitive(it is not None)
        if not it:
            return
        name, state, _id, status, config = model[it]
        text = f"Zustand: {state}"
        if status:
            text += f"\n{status}"
        if config:
            text += f"\n\n{config}"
        self.details.set_text(text)
        # Suggest /mnt/<pool> unless the user typed something else
        if self.altroot.get_text() in ("", self._auto_altroot):
            self._auto_altroot = f"/mnt/{name}"
            self.altroot.set_text(self._auto_altroot)

    def _browse(self, _btn):
        dlg = Gtk.FileChooserDialog(title="Ordner wählen", transient_for=self,
                                    action=Gtk.FileChooserAction.SELECT_FOLDER)
        dlg.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL,
                        "Auswählen", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            self.altroot.set_text(dlg.get_filename())
        dlg.destroy()

    def get_args(self) -> list[str] | None:
        """Helper arguments for the chosen pool, or None if invalid."""
        model, it = self.selection.get_selected()
        if not it:
            return None
        name, pool_id = model[it][0], model[it][2]
        args = ["import", pool_id or name]
        if self.use_altroot.get_active():
            path = self.altroot.get_text().strip()
            if not path.startswith("/"):
                message(self, "Ungültiger Ort",
                        "Bitte einen absoluten Pfad angeben, z. B. /mnt/pool.",
                        Gtk.MessageType.ERROR)
                return None
            args += ["--altroot", path]
        if not self.mount.get_active():
            args.append("--no-mount")
        if self.readonly.get_active():
            args.append("--readonly")
        return args

    def pool_name(self) -> str:
        model, it = self.selection.get_selected()
        return model[it][0] if it else ""


class EditPropertyDialog(Gtk.Dialog):
    """Change one property. Result: ("set", value), ("inherit", None) or None."""

    def __init__(self, parent, target: str, prop: Prop, label: str, can_inherit: bool):
        super().__init__(title="Eigenschaft ändern", transient_for=parent, modal=True)
        self.prop = prop
        self.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
        if can_inherit and prop.source_type == "LOCAL":
            self.add_button("Zurücksetzen (erben)", 1)
        ok = self.add_button("Übernehmen", Gtk.ResponseType.OK)
        ok.get_style_context().add_class(Gtk.STYLE_CLASS_SUGGESTED_ACTION)
        self.set_default_response(Gtk.ResponseType.OK)

        grid = Gtk.Grid(column_spacing=12, row_spacing=6, border_width=12)
        rows = [("Objekt", target), ("Eigenschaft", f"{label} ({prop.name})"
                                     if label != prop.name else prop.name),
                ("Aktueller Wert", prop.value), ("Herkunft", prop.source_label)]
        for i, (k, v) in enumerate(rows):
            grid.attach(Gtk.Label(label=k, xalign=0), 0, i, 1, 1)
            grid.attach(Gtk.Label(label=v, xalign=0, selectable=True), 1, i, 1, 1)

        choices = catalog.VALUE_CHOICES.get(prop.name)
        if choices:
            self.input = Gtk.ComboBoxText.new_with_entry()
            for c in choices:
                self.input.append_text(c)
            self.input.get_child().set_text(prop.value)
            self.input.get_child().set_activates_default(True)
        else:
            self.input = Gtk.Entry(text=prop.value, activates_default=True, width_chars=36)
        grid.attach(Gtk.Label(label="Neuer Wert", xalign=0), 0, len(rows), 1, 1)
        grid.attach(self.input, 1, len(rows), 1, 1)
        self.get_content_area().add(grid)
        self.show_all()

    def value(self) -> str:
        w = self.input.get_child() if isinstance(self.input, Gtk.ComboBoxText) else self.input
        return w.get_text().strip()

    def ask(self):
        resp = self.run()
        value = self.value()
        self.destroy()
        if resp == 1:
            return ("inherit", None)
        if resp == Gtk.ResponseType.OK and value and value != self.prop.value:
            return ("set", value)
        return None
