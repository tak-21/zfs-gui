"""Read-only access to ZFS via the `zpool`/`zfs` command line tools.

Uses the JSON output (`-j -p`) available since OpenZFS 2.3. With `-p` every
value is a string; numbers are converted here where the GUI needs them.
No function in this module changes anything on the system.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from typing import Callable

# A runner takes an argv list and returns stdout. Tests replace it with fixtures.
Runner = Callable[[list[str]], str]


class ZfsError(RuntimeError):
    pass


def default_runner(argv: list[str]) -> str:
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise ZfsError(f"{argv[0]} nicht gefunden. Ist zfsutils-linux installiert?") from exc
    if proc.returncode != 0:
        raise ZfsError(proc.stderr.strip() or f"{' '.join(argv)} fehlgeschlagen")
    return proc.stdout


@dataclass
class Prop:
    name: str
    value: str
    source_type: str  # NONE, DEFAULT, LOCAL, INHERITED, TEMPORARY, RECEIVED
    source_data: str  # "-" or the dataset it is inherited from

    @property
    def source_label(self) -> str:
        return {
            "NONE": "–",
            "DEFAULT": "Standard",
            "LOCAL": "Lokal gesetzt",
            "TEMPORARY": "Temporär",
            "RECEIVED": "Empfangen",
        }.get(self.source_type, f"Geerbt von {self.source_data}"
              if self.source_type == "INHERITED" else self.source_type)


def _props(raw: dict) -> dict[str, Prop]:
    out = {}
    for name, entry in (raw or {}).items():
        src = entry.get("source") or {}
        out[name] = Prop(name, str(entry.get("value", "")),
                         src.get("type", "NONE"), src.get("data", "-"))
    return out


def to_int(value: str | None) -> int | None:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


@dataclass
class Pool:
    name: str
    state: str
    guid: str
    props: dict[str, Prop]

    def num(self, key: str) -> int | None:
        p = self.props.get(key)
        return to_int(p.value) if p else None


@dataclass
class Vdev:
    name: str
    vdev_type: str
    state: str
    read_errors: int
    write_errors: int
    checksum_errors: int
    path: str = ""
    vdev_class: str = "normal"
    children: list["Vdev"] = field(default_factory=list)

    def display_name(self, mode: str = "dev") -> str:
        """Name for display. mode: "dev" (e.g. nvme0n1p2), "by-id" (ZFS name) or "path"."""
        if not self.path:  # root, mirror, raidz ... (parity only visible in the name)
            return self.name
        if mode == "path":
            return self.path
        if mode == "dev":
            real = os.path.realpath(self.path)
            if real.startswith("/dev/"):
                return real[len("/dev/"):]
        return self.name


@dataclass
class ScanInfo:
    function: str
    state: str
    start_time: int | None
    end_time: int | None
    errors: int | None
    examined: int | None
    to_examine: int | None


@dataclass
class PoolStatus:
    name: str
    state: str
    status_text: str
    action_text: str
    error_count: int | None
    scan: ScanInfo | None
    root: Vdev | None


@dataclass
class Dataset:
    name: str
    type: str  # FILESYSTEM, VOLUME, SNAPSHOT, BOOKMARK
    pool: str
    props: dict[str, Prop]
    parent_dataset: str = ""  # snapshots only
    snapshot_name: str = ""   # snapshots only

    def num(self, key: str) -> int | None:
        p = self.props.get(key)
        return to_int(p.value) if p else None

    def val(self, key: str, default: str = "") -> str:
        p = self.props.get(key)
        return p.value if p else default


def _parse_vdev(raw: dict) -> Vdev:
    return Vdev(
        name=raw.get("name", "?"),
        vdev_type=raw.get("vdev_type", "?"),
        state=raw.get("state", "?"),
        read_errors=to_int(raw.get("read_errors")) or 0,
        write_errors=to_int(raw.get("write_errors")) or 0,
        checksum_errors=to_int(raw.get("checksum_errors")) or 0,
        path=raw.get("path", ""),
        vdev_class=raw.get("class", "normal"),
        children=[_parse_vdev(c) for c in (raw.get("vdevs") or {}).values()],
    )


class Zfs:
    def __init__(self, runner: Runner = default_runner):
        self._run = runner

    def _json(self, argv: list[str]) -> dict:
        out = self._run(argv)
        try:
            return json.loads(out)
        except json.JSONDecodeError as exc:
            raise ZfsError(f"Unerwartete Ausgabe von {' '.join(argv)}") from exc

    def pools(self) -> list[Pool]:
        data = self._json(["zpool", "list", "-j", "-p"])
        return [Pool(p["name"], p.get("state", "?"), p.get("pool_guid", ""),
                     _props(p.get("properties")))
                for p in data.get("pools", {}).values()]

    def pool_properties(self, pool: str) -> dict[str, Prop]:
        data = self._json(["zpool", "get", "-j", "-p", "all", pool])
        entry = data.get("pools", {}).get(pool, {})
        return _props(entry.get("properties"))

    def pool_status(self, pool: str) -> PoolStatus:
        data = self._json(["zpool", "status", "-j", "-p", pool])
        p = data.get("pools", {}).get(pool, {})
        scan = None
        if s := p.get("scan_stats"):
            scan = ScanInfo(s.get("function", ""), s.get("state", ""),
                            to_int(s.get("start_time")), to_int(s.get("end_time")),
                            to_int(s.get("errors")), to_int(s.get("examined")),
                            to_int(s.get("to_examine")))
        vdevs = p.get("vdevs") or {}
        root = _parse_vdev(next(iter(vdevs.values()))) if vdevs else None
        return PoolStatus(pool, p.get("state", "?"), (p.get("status") or "").strip(),
                          (p.get("action") or "").strip(), to_int(p.get("error_count")),
                          scan, root)

    def datasets(self, pool: str, types: str = "filesystem,volume") -> list[Dataset]:
        data = self._json(["zfs", "list", "-j", "-p", "-r", "-t", types,
                           "-o", "name,used,available,referenced,mountpoint,"
                           "mounted,encryption,keystatus,encryptionroot,keylocation", pool])
        return [Dataset(d["name"], d.get("type", "?"), d.get("pool", pool),
                        _props(d.get("properties")),
                        d.get("dataset", ""), d.get("snapshot_name", ""))
                for d in data.get("datasets", {}).values()]

    def snapshots(self, pool: str) -> list[Dataset]:
        data = self._json(["zfs", "list", "-j", "-p", "-r", "-t", "snapshot",
                           "-o", "name,used,referenced,creation", pool])
        return [Dataset(d["name"], "SNAPSHOT", d.get("pool", pool),
                        _props(d.get("properties")),
                        d.get("dataset", d["name"].split("@")[0]),
                        d.get("snapshot_name", d["name"].split("@")[-1]))
                for d in data.get("datasets", {}).values()]

    def dataset_properties(self, name: str) -> dict[str, Prop]:
        data = self._json(["zfs", "get", "-j", "-p", "all", name])
        entry = data.get("datasets", {}).get(name, {})
        return _props(entry.get("properties"))


def human_bytes(n: int | None) -> str:
    if n is None:
        return "–"
    units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
    size = float(n)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}".replace(".", ",")
        size /= 1024
    return str(n)
