#!/usr/bin/python3 -I
"""Privileged helper for ZFS-Verwaltung. Runs as root via pkexec.

Only a fixed set of operations is accepted and every argument is checked
before it is passed to zpool/zfs. Output is one JSON object on stdout.

    scan                                  list importable pools
    import <name|id> [--altroot DIR] [--no-mount] [--readonly]
    load-key <dataset>                    passphrase on stdin (if keyformat=passphrase/hex
                                          and keylocation=prompt), then mount its datasets
    set-dataset <dataset> <prop> <value>
    inherit-dataset <dataset> <prop>
    set-pool <pool> <prop> <value>
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/ -]*$")
PROP_RE = re.compile(r"^[a-z][a-z0-9_]*$|^[a-z0-9_.-]+:[a-z0-9_.:-]+$", re.IGNORECASE)
ZPOOL = "/usr/sbin/zpool"
ZFS = "/usr/sbin/zfs"

# Pool properties the GUI may change. Everything else is refused.
SETTABLE_POOL_PROPS = {
    "autotrim", "autoexpand", "autoreplace", "comment", "failmode", "listsnapshots",
    "delegation", "multihost", "compatibility", "bootfs", "cachefile",
}


class HelperError(Exception):
    pass


def _bin(path: str) -> str:
    # Ubuntu installs to /usr/sbin; fall back to /sbin on other layouts.
    return path if os.path.exists(path) else path.replace("/usr/sbin", "/sbin")


def run(argv: list[str], stdin: str | None = None) -> str:
    proc = subprocess.run(argv, input=stdin, capture_output=True, text=True, check=False,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
    if proc.returncode != 0:
        raise HelperError(proc.stderr.strip() or f"{' '.join(argv)} fehlgeschlagen")
    return proc.stdout


def check_name(name: str) -> str:
    if not NAME_RE.match(name) or ".." in name or "@" in name or len(name) > 255:
        raise HelperError(f"Ungültiger Name: {name!r}")
    return name


def check_prop(prop: str) -> str:
    if not PROP_RE.match(prop) or len(prop) > 255:
        raise HelperError(f"Ungültige Eigenschaft: {prop!r}")
    return prop


def check_value(value: str) -> str:
    if "\n" in value or "\0" in value or len(value) > 1024:
        raise HelperError("Ungültiger Wert")
    return value


def check_dir(path: str) -> str:
    if not path.startswith("/") or "\n" in path or "/../" in path + "/":
        raise HelperError(f"Ungültiger Pfad: {path!r}")
    return os.path.normpath(path)


def parse_import_listing(text: str) -> list[dict]:
    """Parse the text of `zpool import` (no JSON output exists for it)."""
    pools: list[dict] = []
    cur: dict | None = None
    key = None
    for line in text.splitlines():
        m = re.match(r"^\s*(pool|id|state|status|action|see|config|comment):\s?(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if key == "pool":
                cur = {"name": val, "id": "", "state": "", "status": "", "action": "",
                       "config": ""}
                pools.append(cur)
            elif cur is not None and key in cur:
                cur[key] = val
            continue
        if cur is None or key is None:
            continue
        if key == "config":
            if line.strip():
                cur["config"] += line.rstrip().replace("\t", "    ") + "\n"
        elif key in ("status", "action") and line.strip():
            cur[key] += " " + line.strip()
    return pools


def imported_pools() -> tuple[set[str], set[str]]:
    """Names and GUIDs of the pools that are already imported."""
    names, guids = set(), set()
    for line in run([_bin(ZPOOL), "list", "-H", "-o", "name,guid"]).splitlines():
        if "\t" in line:
            name, guid = line.split("\t", 1)
            names.add(name)
            guids.add(guid)
    return names, guids


def op_scan(_args) -> dict:
    """List pools that can be imported. Only reads: `zpool import` without a pool name."""
    proc = subprocess.run([_bin(ZPOOL), "import"], capture_output=True, text=True,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
    # "no pools available to import" goes to stderr with exit code 1
    names, guids = imported_pools()
    pools = [p for p in parse_import_listing(proc.stdout)
             if p["id"] not in guids]  # zpool never lists them, but be sure
    for p in pools:
        p["name_in_use"] = p["name"] in names
    return {"pools": pools}


def op_import(args) -> dict:
    if not args:
        raise HelperError("Pool fehlt")
    pool = check_name(args[0])
    argv = [_bin(ZPOOL), "import"]
    rest = args[1:]
    while rest:
        opt = rest.pop(0)
        if opt == "--altroot" and rest:
            argv += ["-R", check_dir(rest.pop(0))]
        elif opt == "--no-mount":
            argv.append("-N")
        elif opt == "--readonly":
            argv += ["-o", "readonly=on"]
        else:
            raise HelperError(f"Unbekannte Option: {opt}")
    names, guids = imported_pools()
    if pool in names or pool in guids:
        raise HelperError(f"Der Pool {pool} ist bereits importiert.")
    run(argv + [pool])
    return {"ok": True}


def op_load_key(args, stdin: str) -> dict:
    ds = check_name(args[0])
    zfs = _bin(ZFS)
    run([zfs, "load-key", ds], stdin=stdin or None)
    pool = ds.split("/")[0]
    out = run([zfs, "list", "-H", "-r", "-t", "filesystem", "-o",
               "name,canmount,mountpoint,mounted,encryptionroot", pool])
    mounted, failed = [], []
    for line in sorted(out.splitlines()):
        name, canmount, mountpoint, is_mounted, encroot = line.split("\t")
        if (encroot == ds and canmount == "on" and is_mounted == "no"
                and mountpoint not in ("none", "legacy", "-")):
            try:
                run([zfs, "mount", name])
                mounted.append(name)
            except HelperError as exc:
                failed.append(f"{name}: {exc}")
    return {"ok": True, "mounted": mounted, "mount_errors": failed}


def op_set_dataset(args) -> dict:
    ds, prop, value = check_name(args[0]), check_prop(args[1]), check_value(args[2])
    run([_bin(ZFS), "set", f"{prop}={value}", ds])
    return {"ok": True}


def op_inherit_dataset(args) -> dict:
    ds, prop = check_name(args[0]), check_prop(args[1])
    run([_bin(ZFS), "inherit", prop, ds])
    return {"ok": True}


def op_set_pool(args) -> dict:
    pool, prop, value = check_name(args[0]), check_prop(args[1]), check_value(args[2])
    if "/" in pool:
        raise HelperError("Ungültiger Pool-Name")
    if prop not in SETTABLE_POOL_PROPS:
        raise HelperError(f"Die Pool-Eigenschaft {prop} kann hier nicht geändert werden")
    run([_bin(ZPOOL), "set", f"{prop}={value}", pool])
    return {"ok": True}


ARITY = {"scan": 0, "load-key": 1, "set-dataset": 3, "inherit-dataset": 2, "set-pool": 3}


def main(argv: list[str]) -> int:
    try:
        if not argv:
            raise HelperError("Keine Operation angegeben")
        op, args = argv[0], argv[1:]
        if op in ARITY and len(args) != ARITY[op]:
            raise HelperError(f"Falsche Anzahl Argumente für {op}")
        if op == "scan":
            result = op_scan(args)
        elif op == "import":
            result = op_import(args)
        elif op == "load-key":
            result = op_load_key(args, sys.stdin.read() if not sys.stdin.isatty() else "")
        elif op == "set-dataset":
            result = op_set_dataset(args)
        elif op == "inherit-dataset":
            result = op_inherit_dataset(args)
        elif op == "set-pool":
            result = op_set_pool(args)
        else:
            raise HelperError(f"Unbekannte Operation: {op}")
    except HelperError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
