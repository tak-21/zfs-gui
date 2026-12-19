"""Main window (GTK 3, like the Linux Mint system tools)."""

from __future__ import annotations

import datetime

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

import os  # noqa: E402

from . import catalog, dialogs  # noqa: E402
from .privileged import run_helper  # noqa: E402
from .backend import Prop, Zfs, ZfsError, human_bytes, to_int  # noqa: E402

STATE_ICONS = {
    "ONLINE": "emblem-ok-symbolic",
    "DEGRADED": "dialog-warning-symbolic",
    "FAULTED": "dialog-error-symbolic",
    "UNAVAIL": "dialog-error-symbolic",
    "OFFLINE": "media-playback-pause-symbolic",
    "REMOVED": "dialog-error-symbolic",
}


def fmt_time(ts: int | None) -> str:
    if not ts:
        return "–"
    return datetime.datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")


def root_pool() -> str:
    """Pool holding the running system ("/" mounted from ZFS), or ""."""
    try:
        with open("/proc/self/mounts") as f:
            for line in f:
                src, mnt, fstype = line.split()[:3]
                if mnt == "/" and fstype == "zfs":
                    return src.split("/")[0]
    except OSError:
        pass
    return ""


def fmt_ratio(value: str) -> str:
    return value.rstrip("x").replace(".", ",") + "x"


def fmt_prop(p: Prop) -> str:
    v = p.value
    if p.name in catalog.BYTE_PROPS:
        n = to_int(v)
        if n is not None:
            if n == 0 and p.name in {"quota", "reservation", "refquota", "refreservation"}:
                return "keine"
            return human_bytes(n)
    if p.name in catalog.TIMESTAMP_PROPS:
        return fmt_time(to_int(v))
    if p.name in catalog.PERCENT_PROPS and to_int(v) is not None:
        return f"{v} %"
    if p.name == "ashift" and to_int(v):
        return f"{human_bytes(2 ** int(v))} (ashift {v})"
    if p.name == "dedupratio" or p.name.endswith("compressratio"):
        return fmt_ratio(v)
    if p.name == "mountpoint" and v == "none":
        return "keiner"
    return catalog.VALUE_LABELS.get(v, v)


class PropertyView(Gtk.Box):
    """Property table with a switch between common and all properties."""

    def __init__(self, common: dict[str, str], editable=None, on_edit=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.common = common
        self.props: dict[str, Prop] = {}
        self.editable = editable or (lambda p: False)  # Prop -> bool
        self.on_edit = on_edit  # callback(Prop, label)

        self.store = Gtk.ListStore(str, str, str, str)  # label, value, source, name
        view = Gtk.TreeView(model=self.store)
        for i, title in enumerate(["Eigenschaft", "Wert", "Herkunft"]):
            r = Gtk.CellRendererText()
            if i == 1:
                r.set_property("ellipsize", Pango.EllipsizeMode.END)
            col = Gtk.TreeViewColumn(title, r, text=i)
            col.set_resizable(True)
            col.set_expand(i == 1)
            col.set_sort_column_id(i)
            view.append_column(col)
        view.set_tooltip_column(3)
        view.connect("row-activated", lambda *_: self._edit())
        self.view = view
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.add(view)

        self.show_all_check = Gtk.CheckButton(label="Alle Eigenschaften anzeigen")
        self.show_all_check.connect("toggled", lambda *_: self._fill())
        self.edit_button = Gtk.Button(label="Ändern…", sensitive=False)
        self.edit_button.connect("clicked", lambda *_: self._edit())
        view.get_selection().connect("changed", lambda *_: self.edit_button.set_sensitive(
            bool(self.on_edit) and (p := self._selected()) is not None and self.editable(p)))
        bottom = Gtk.Box(spacing=6)
        bottom.pack_start(self.show_all_check, False, False, 0)
        if on_edit:
            bottom.pack_end(self.edit_button, False, False, 0)

        self.pack_start(scroller, True, True, 0)
        self.pack_start(bottom, False, False, 0)

    def _selected(self) -> Prop | None:
        model, it = self.view.get_selection().get_selected()
        return self.props.get(model[it][3]) if it else None

    def _edit(self):
        p = self._selected()
        if p and self.on_edit and self.editable(p):
            self.on_edit(p, self.common.get(p.name, p.name))

    def set_props(self, props: dict[str, Prop]):
        self.props = props
        self._fill()

    def _fill(self):
        self.store.clear()
        if self.show_all_check.get_active():
            for name in sorted(self.props):
                p = self.props[name]
                self.store.append([self.common.get(name, name), fmt_prop(p),
                                   p.source_label, name])
        else:
            for name, label in self.common.items():
                if p := self.props.get(name):
                    self.store.append([label, fmt_prop(p), p.source_label, name])


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, zfs: Zfs):
        super().__init__(application=app, title="ZFS-Verwaltung")
        self.zfs = zfs
        self._restore_size()
        self.connect("delete-event", self._save_size)
        self.set_icon_name("drive-harddisk")

        # Toolbar
        toolbar = Gtk.Toolbar()
        toolbar.get_style_context().add_class(Gtk.STYLE_CLASS_PRIMARY_TOOLBAR)
        refresh = Gtk.ToolButton(icon_name="view-refresh-symbolic", label="Aktualisieren")
        refresh.set_tooltip_text("Aktualisieren")
        refresh.connect("clicked", lambda *_: self.reload())
        toolbar.insert(refresh, -1)
        toolbar.insert(Gtk.SeparatorToolItem(), -1)
        imp = Gtk.ToolButton(icon_name="document-open-symbolic", label="Pool importieren…")
        imp.set_is_important(True)
        imp.set_tooltip_text("Nach Pools suchen, die noch nicht importiert sind, "
                             "und einen davon importieren")
        imp.connect("clicked", lambda *_: self.import_pool())
        toolbar.insert(imp, -1)
        self.unlock_button = Gtk.ToolButton(icon_name="changes-allow-symbolic",
                                            label="Entsperren…")
        self.unlock_button.set_is_important(True)
        self.unlock_button.set_tooltip_text("Gesperrte verschlüsselte Datasets entsperren")
        self.unlock_button.set_sensitive(False)
        self.unlock_button.connect("clicked", lambda *_: self.unlock_pool())
        toolbar.insert(self.unlock_button, -1)
        self.root_pool = root_pool()
        self._datasets: list = []

        # Pool list (left)
        self.pool_store = Gtk.ListStore(str, str, str)  # icon, name, subtitle
        self.pool_view = Gtk.TreeView(model=self.pool_store, headers_visible=False)
        col = Gtk.TreeViewColumn("Pool")
        icon = Gtk.CellRendererPixbuf()
        text = Gtk.CellRendererText()
        col.pack_start(icon, False)
        col.pack_start(text, True)
        col.add_attribute(icon, "icon-name", 0)
        col.add_attribute(text, "markup", 2)
        self.pool_view.append_column(col)
        self.pool_view.get_selection().connect("changed", self._on_pool_selected)
        left = Gtk.ScrolledWindow(width_request=230)
        left.add(self.pool_view)

        # Details (right)
        self.notebook = Gtk.Notebook()
        self.overview = self._build_overview()
        self.pool_props = PropertyView(
            catalog.COMMON_POOL_PROPS,
            editable=lambda p: p.name in catalog.POOL_EDITABLE,
            on_edit=lambda p, label: self.edit_property(self._selected_pool(), p, label, True))
        self.datasets_page = self._build_datasets()
        self.snapshots_page = self._build_snapshots()
        for page, title in [(self.overview, "Status"), (self.pool_props, "Eigenschaften"),
                            (self.datasets_page, "Datasets"),
                            (self.snapshots_page, "Snapshots")]:
            page.set_border_width(8)
            self.notebook.append_page(page, Gtk.Label(label=title))

        paned = Gtk.Paned()
        paned.pack1(left, False, False)
        paned.pack2(self.notebook, True, False)

        self.infobar = Gtk.InfoBar(message_type=Gtk.MessageType.ERROR, show_close_button=True)
        self.infobar_label = Gtk.Label(wrap=True, xalign=0)
        self.infobar.get_content_area().add(self.infobar_label)
        self.infobar.connect("response", lambda bar, _r: bar.hide())
        self.infobar.set_no_show_all(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(toolbar, False, False, 0)
        box.pack_start(self.infobar, False, False, 0)
        box.pack_start(paned, True, True, 0)
        self.add(box)
        self.show_all()
        self.reload()

    # ---------- window size ----------
    _CONFIG = os.path.join(GLib.get_user_config_dir(), "zfs-gui", "window.ini")

    def _restore_size(self):
        kf = GLib.KeyFile()
        try:
            kf.load_from_file(self._CONFIG, GLib.KeyFileFlags.NONE)
            self.set_default_size(kf.get_integer("window", "width"),
                                  kf.get_integer("window", "height"))
            if kf.get_boolean("window", "maximized"):
                self.maximize()
        except GLib.Error:
            self.set_default_size(1400, 900)

    def _load_keyfile(self) -> GLib.KeyFile:
        kf = GLib.KeyFile()
        try:
            kf.load_from_file(self._CONFIG, GLib.KeyFileFlags.KEEP_COMMENTS)
        except GLib.Error:
            pass
        return kf

    def _settings_get(self, key: str, default: str) -> str:
        try:
            return self._load_keyfile().get_string("settings", key)
        except GLib.Error:
            return default

    def _write_keyfile(self, kf: GLib.KeyFile):
        try:
            os.makedirs(os.path.dirname(self._CONFIG), exist_ok=True)
            kf.save_to_file(self._CONFIG)
        except (GLib.Error, OSError):
            pass

    def _on_name_mode_changed(self, combo):
        kf = self._load_keyfile()
        kf.set_string("settings", "device_names", combo.get_active_id())
        self._write_keyfile(kf)
        if name := self._selected_pool():
            try:
                self._show_status(name)
            except ZfsError as exc:
                self._error(exc)

    def _save_size(self, *_):
        kf = self._load_keyfile()
        w, h = self.get_size()
        kf.set_integer("window", "width", w)
        kf.set_integer("window", "height", h)
        kf.set_boolean("window", "maximized", self.is_maximized())
        self._write_keyfile(kf)
        return False

    # ---------- pages ----------
    def _build_overview(self) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.summary_grid = Gtk.Grid(column_spacing=16, row_spacing=4)
        box.pack_start(self.summary_grid, False, False, 0)

        names_row = Gtk.Box(spacing=6)
        names_row.pack_start(Gtk.Label(label="Gerätenamen:"), False, False, 0)
        self.name_mode = Gtk.ComboBoxText()
        for key, label in [("dev", "Kurzname (z. B. nvme0n1p1)"),
                           ("by-id", "Name unter /dev/disk/by-id"),
                           ("path", "Vollständiger Pfad")]:
            self.name_mode.append(key, label)
        self.name_mode.set_active_id(self._settings_get("device_names", "dev"))
        self.name_mode.connect("changed", self._on_name_mode_changed)
        names_row.pack_start(self.name_mode, False, False, 0)
        box.pack_start(names_row, False, False, 0)
        self.status_label = Gtk.Label(wrap=True, xalign=0, selectable=True)
        box.pack_start(self.status_label, False, False, 0)

        # vdev tree: name, state, read, write, cksum, icon
        self.vdev_store = Gtk.TreeStore(str, str, str, str, str, str)
        view = Gtk.TreeView(model=self.vdev_store)
        col = Gtk.TreeViewColumn("Gerät")
        icon = Gtk.CellRendererPixbuf()
        text = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.MIDDLE)
        col.pack_start(icon, False)
        col.pack_start(text, True)
        col.add_attribute(icon, "icon-name", 5)
        col.add_attribute(text, "text", 0)
        col.set_expand(True)
        col.set_resizable(True)
        view.append_column(col)
        for i, title in enumerate(["Zustand", "Lesefehler", "Schreibfehler", "Prüfsummenfehler"], 1):
            view.append_column(Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i))
        self.vdev_view = view
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.add(view)
        box.pack_start(scroller, True, True, 0)
        return box

    def _build_datasets(self) -> Gtk.Paned:
        # name (short), type, used, available, mountpoint, mounted, encryption/key, full name
        self.ds_store = Gtk.TreeStore(str, str, str, str, str, str, str, str)
        view = Gtk.TreeView(model=self.ds_store)
        for i, title in enumerate(["Name", "Typ", "Belegt", "Verfügbar", "Einhängepunkt",
                                   "Eingehängt", "Verschlüsselung"]):
            r = Gtk.CellRendererText()
            if i == 4:
                r.set_property("ellipsize", Pango.EllipsizeMode.MIDDLE)
            col = Gtk.TreeViewColumn(title, r, text=i)
            col.set_resizable(True)
            col.set_expand(i == 4)
            view.append_column(col)
        view.set_tooltip_column(7)
        view.get_selection().connect("changed", self._on_dataset_selected)
        top = Gtk.ScrolledWindow(vexpand=True)
        top.add(view)
        self.ds_view = view
        self.ds_props = PropertyView(
            catalog.COMMON_DATASET_PROPS,
            editable=lambda p: p.name not in catalog.DATASET_READONLY
            and (p.source_type != "NONE" or ":" in p.name),
            on_edit=lambda p, label: self.edit_property(self._selected_dataset(), p, label,
                                                         False))
        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        paned.pack1(top, True, False)
        paned.pack2(self.ds_props, True, False)
        return paned

    def _build_snapshots(self) -> Gtk.ScrolledWindow:
        # dataset, snapshot, created, used, referenced, sort key
        self.snap_store = Gtk.ListStore(str, str, str, str, str, int)
        view = Gtk.TreeView(model=self.snap_store)
        for i, title in enumerate(["Dataset", "Snapshot", "Erstellt", "Belegt", "Referenziert"]):
            r = Gtk.CellRendererText()
            if i == 0:
                r.set_property("ellipsize", Pango.EllipsizeMode.START)
            col = Gtk.TreeViewColumn(title, r, text=i)
            col.set_expand(i == 0)
            col.set_resizable(True)
            col.set_sort_column_id(5 if i == 2 else i)
            view.append_column(col)
        view.set_tooltip_column(0)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.add(view)
        return scroller

    # ---------- data ----------
    def _error(self, exc: Exception):
        self.infobar.set_message_type(Gtk.MessageType.ERROR)
        self.infobar_label.set_text(str(exc))
        self.infobar.set_no_show_all(False)
        self.infobar.show_all()

    def reload(self, select: str | None = None):
        selected = select or self._selected_pool()
        self.pool_store.clear()
        try:
            pools = self.zfs.pools()
        except ZfsError as exc:
            self._error(exc)
            return
        for pool in sorted(pools, key=lambda p: p.name):
            health = pool.props.get("health")
            state = health.value if health else pool.state
            cap = pool.num("capacity")
            sub = (f"<b>{pool.name}</b>\n<small>{state} · {human_bytes(pool.num('size'))}"
                   f"{f' · {cap} % belegt' if cap is not None else ''}</small>")
            self.pool_store.append([STATE_ICONS.get(state, "dialog-question-symbolic"),
                                    pool.name, sub])
        # restore selection
        sel = self.pool_view.get_selection()
        for row in self.pool_store:
            if row[1] == selected or selected is None:
                sel.select_iter(row.iter)
                break

    def _selected_pool(self) -> str | None:
        model, it = self.pool_view.get_selection().get_selected()
        return model[it][1] if it else None

    def _on_pool_selected(self, _sel):
        name = self._selected_pool()
        if not name:
            return
        try:
            self._show_status(name)
            self.pool_props.set_props(self.zfs.pool_properties(name))
            self._show_datasets(name)
            self._show_snapshots(name)
        except ZfsError as exc:
            self._error(exc)

    def _show_status(self, name: str):
        st = self.zfs.pool_status(name)
        for child in self.summary_grid.get_children():
            self.summary_grid.remove(child)
        rows = [("Zustand", st.state),
                ("Fehler", "keine bekannten Datenfehler" if not st.error_count
                 else str(st.error_count))]
        if st.scan:
            what = {"SCRUB": "Scrub", "RESILVER": "Resilver"}.get(st.scan.function,
                                                                  st.scan.function)
            if st.scan.state == "FINISHED":
                dur = ""
                if st.scan.start_time and st.scan.end_time:
                    dur = f", Dauer {datetime.timedelta(seconds=st.scan.end_time - st.scan.start_time)}"
                rows.append((f"Letzter {what}",
                             f"{fmt_time(st.scan.end_time)}{dur}, {st.scan.errors or 0} Fehler"))
            elif st.scan.state == "SCANNING":
                pct = ""
                if st.scan.examined and st.scan.to_examine:
                    pct = f" ({100 * st.scan.examined // st.scan.to_examine} %)"
                rows.append((what, f"läuft seit {fmt_time(st.scan.start_time)}{pct}"))
            else:
                rows.append((what, st.scan.state.lower()))
        for i, (k, v) in enumerate(rows):
            self.summary_grid.attach(Gtk.Label(label=k, xalign=0), 0, i, 1, 1)
            lbl = Gtk.Label(label=v, xalign=0, selectable=True)
            self.summary_grid.attach(lbl, 1, i, 1, 1)
        self.summary_grid.show_all()

        text = st.status_text
        if st.action_text:
            text += "\n\n" + st.action_text
        self.status_label.set_text(" ".join(text.split()) if text else "")
        self.status_label.set_visible(bool(text))

        self.vdev_store.clear()

        mode = self.name_mode.get_active_id() or "dev"

        def add(parent, v):
            it = self.vdev_store.append(parent, [
                v.display_name(mode), v.state, str(v.read_errors), str(v.write_errors),
                str(v.checksum_errors), STATE_ICONS.get(v.state, "dialog-question-symbolic")])
            for c in v.children:
                add(it, c)

        if st.root:
            add(None, st.root)
        self.vdev_view.expand_all()

    def _selected_dataset(self) -> str | None:
        model, it = self.ds_view.get_selection().get_selected()
        return model[it][7] if it else None

    def _show_datasets(self, pool: str):
        self.ds_store.clear()
        self.ds_props.set_props({})
        iters: dict[str, Gtk.TreeIter] = {}
        self._datasets = self.zfs.datasets(pool)
        self.unlock_button.set_sensitive(bool(self._locked_roots()))
        for ds in sorted(self._datasets, key=lambda d: d.name):
            parent = iters.get(ds.name.rsplit("/", 1)[0]) if "/" in ds.name else None
            if ds.val("encryption", "off") in ("off", "-", ""):
                enc = "nein"
            else:
                enc = {"available": "entsperrt", "unavailable": "gesperrt"}.get(
                    ds.val("keystatus"), ds.val("keystatus"))
            kind = {"FILESYSTEM": "Dateisystem", "VOLUME": "Volume"}.get(ds.type, ds.type)
            mounted = {"yes": "ja", "no": "nein"}.get(ds.val("mounted"), "–")
            iters[ds.name] = self.ds_store.append(parent, [
                ds.name.rsplit("/", 1)[-1], kind, human_bytes(ds.num("used")),
                human_bytes(ds.num("available")),
                {"none": "keiner", "-": "–"}.get(ds.val("mountpoint"), ds.val("mountpoint", "–")),
                mounted, enc, ds.name])
        self.ds_view.expand_all()

    def _on_dataset_selected(self, sel):
        model, it = sel.get_selected()
        if not it:
            return
        try:
            self.ds_props.set_props(self.zfs.dataset_properties(model[it][7]))
        except ZfsError as exc:
            self._error(exc)

    def _show_snapshots(self, pool: str):
        self.snap_store.clear()
        for s in self.zfs.snapshots(pool):
            created = s.num("creation") or 0
            self.snap_store.append([s.parent_dataset, s.snapshot_name, fmt_time(created),
                                    human_bytes(s.num("used")),
                                    human_bytes(s.num("referenced")), created])

    # ---------- actions ----------
    def _after_action(self, result: dict, success_text: str = "", select: str | None = None):
        if not result.get("ok"):
            if not result.get("cancelled"):
                dialogs.message(self, "Die Aktion ist fehlgeschlagen", result.get("error", ""),
                                Gtk.MessageType.ERROR)
            return False
        self.reload(select)
        if success_text:
            dialogs.message(self, success_text)
        return True

    def _info(self, text: str):
        self.infobar.set_message_type(Gtk.MessageType.INFO if text else Gtk.MessageType.ERROR)
        self.infobar_label.set_text(text)
        self.infobar.set_no_show_all(False)
        self.infobar.show_all()
        if not text:
            self.infobar.hide()

    def import_pool(self):
        # Independent of the pool selected on the left: only searches, imports nothing.
        self._info("Suche nach Pools, die noch nicht importiert sind. Dafür sind "
                   "Administratorrechte nötig; dabei wird nichts importiert oder verändert.")

        def scanned(result):
            self._info("")
            if not result.get("ok", True) and "pools" not in result:
                self._after_action(result)
                return
            pools = result.get("pools", [])
            if not pools:
                dialogs.message(self, "Keine importierbaren Pools gefunden",
                                "Alle angeschlossenen Pools sind bereits importiert.")
                return
            dlg = dialogs.ImportDialog(self, pools)
            args = None
            while dlg.run() == Gtk.ResponseType.OK:
                args = dlg.get_args()
                if args:
                    break
            name = dlg.pool_name()
            dlg.destroy()
            if not args:
                return

            def imported(res):
                if self._after_action(res, select=name) and self._locked_roots():
                    if dialogs.confirm(self, f"Pool „{name}“ wurde importiert",
                                       "Er enthält gesperrte verschlüsselte Datasets. "
                                       "Jetzt entsperren?", "Entsperren"):
                        self.unlock_pool()

            run_helper(args, imported)

        run_helper(["scan"], scanned)

    def _locked_roots(self) -> list:
        """Encryption roots of the selected pool whose key is not loaded."""
        return [d for d in self._datasets
                if d.val("keystatus") == "unavailable" and d.val("encryptionroot") == d.name]

    def unlock_pool(self):
        roots = self._locked_roots()
        pool = self._selected_pool()
        unlocked: list[str] = []

        def next_root():
            if not roots:
                self.reload(pool)
                if unlocked:
                    dialogs.message(self, "Entsperrt", "\n".join(unlocked))
                return
            ds = roots.pop(0)
            stdin = None
            if ds.val("keylocation") in ("prompt", ""):
                stdin = dialogs.ask_passphrase(self, ds.name)
                if stdin is None:
                    return next_root()

            def done(res):
                if res.get("ok"):
                    mounted = res.get("mounted", [])
                    line = f"{ds.name}: entsperrt"
                    if mounted:
                        line += f", eingehängt: {', '.join(mounted)}"
                    for err in res.get("mount_errors", []):
                        line += f"\nFehler beim Einhängen: {err}"
                    unlocked.append(line)
                elif not res.get("cancelled"):
                    dialogs.message(self, f"„{ds.name}“ konnte nicht entsperrt werden",
                                    res.get("error", ""), Gtk.MessageType.ERROR)
                    roots.insert(0, ds)  # let the user retry the passphrase
                    if not dialogs.confirm(self, "Erneut versuchen?", "", "Erneut versuchen"):
                        roots.pop(0)
                else:
                    roots.clear()
                next_root()

            run_helper(["load-key", ds.name], done, stdin=stdin)

        next_root()

    def edit_property(self, target: str | None, prop: Prop, label: str, is_pool: bool):
        if not target:
            return
        dlg = dialogs.EditPropertyDialog(self, target, prop, label, can_inherit=not is_pool)
        choice = dlg.ask()
        if not choice:
            return
        action, value = choice
        pool = target.split("/")[0]
        what = (f"<b>{GLib.markup_escape_text(label)}</b> von "
                f"<b>{GLib.markup_escape_text(target)}</b>")
        if action == "set":
            text = (f"{what} wird von „{GLib.markup_escape_text(prop.value)}“ auf "
                    f"„{GLib.markup_escape_text(value)}“ geändert.")
            cmd = (f"zpool set {prop.name}={value} {target}" if is_pool
                   else f"zfs set {prop.name}={value} {target}")
        else:
            text = f"{what} wird auf den geerbten oder Standardwert zurückgesetzt."
            cmd = f"zfs inherit {prop.name} {target}"
        text += f"\n\n<tt>{GLib.markup_escape_text(cmd)}</tt>"
        danger = None
        if pool == self.root_pool and prop.name in catalog.ROOT_POOL_DANGEROUS:
            text += ("\n\n<b>Achtung:</b> Dieser Pool enthält das laufende System. Eine "
                     "falsche Einstellung kann dazu führen, dass der Rechner nicht mehr startet.")
            danger = "Ich habe verstanden und möchte die Änderung trotzdem"
        if not dialogs.confirm(self, "Eigenschaft ändern?", text, "Ändern", danger):
            return
        if action == "set":
            args = ["set-pool" if is_pool else "set-dataset", target, prop.name, value]
        else:
            args = ["inherit-dataset", target, prop.name]
        run_helper(args, lambda res: self._after_action(res, select=pool))
