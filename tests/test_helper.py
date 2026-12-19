"""Tests for the root helper: argument checks and command lines (nothing is executed)."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from zfsgui import helper  # noqa: E402

IMPORT_TEXT = """   pool: backup
     id: 1234567890
  state: ONLINE
 status: Some supported features are not enabled on the pool.
\tThe pool can still be used.
 action: The pool can be imported using its name or numeric identifier.
 config:

\tbackup      ONLINE
\t  mirror-0  ONLINE
\t    sdx     ONLINE
\t    sdy     ONLINE

   pool: old
     id: 42
  state: DEGRADED
 action: The pool can be imported despite missing devices.
 config:

\told         DEGRADED
\t  sdz       UNAVAIL
"""


@pytest.fixture
def calls(monkeypatch):
    seen = []

    def fake_run(argv, stdin=None):
        seen.append((argv, stdin))
        if argv[:2] == ["zpool", "list"]:
            return "zroot\t4431\nssd-pool\t4705\n"
        if argv[1] == "list":
            return ("tank/secret\ton\t/mnt/s\tno\ttank/secret\n"
                    "tank/secret/sub\ton\t/mnt/s/sub\tno\ttank/secret\n"
                    "tank/secret/off\tnoauto\t/mnt/x\tno\ttank/secret\n"
                    "tank/other\ton\t/mnt/o\tno\ttank/other\n")
        return ""

    monkeypatch.setattr(helper, "run", fake_run)
    monkeypatch.setattr(helper, "_bin", lambda p: p.rsplit("/", 1)[-1])
    return seen


def test_parse_import_listing():
    pools = helper.parse_import_listing(IMPORT_TEXT)
    assert [p["name"] for p in pools] == ["backup", "old"]
    assert pools[0]["id"] == "1234567890" and pools[1]["state"] == "DEGRADED"
    assert "pool can still be used" in pools[0]["status"]
    assert "mirror-0" in pools[0]["config"] and "sdz" in pools[1]["config"]


def test_import_options(calls):
    helper.op_import(["1234567890", "--altroot", "/mnt/backup", "--no-mount", "--readonly"])
    assert calls[-1][0] == ["zpool", "import", "-R", "/mnt/backup", "-N",
                           "-o", "readonly=on", "1234567890"]


@pytest.mark.parametrize("args", [["-f"], ["tank", "--altroot", "rel/path"],
                                  ["tank", "--force"], ["../x"], ["tank@snap"]])
def test_import_rejects_bad_args(calls, args):
    with pytest.raises(helper.HelperError):
        helper.op_import(args)
    assert calls == []


def test_load_key_mounts_only_its_datasets(calls):
    res = helper.op_load_key(["tank/secret"], "geheim\n")
    assert calls[0] == (["zfs", "load-key", "tank/secret"], "geheim\n")
    mounted = [c[0][2] for c in calls if c[0][1] == "mount"]
    assert mounted == ["tank/secret", "tank/secret/sub"]
    assert res["mounted"] == mounted


def test_set_and_inherit(calls):
    helper.op_set_dataset(["tank/data", "compression", "zstd"])
    helper.op_inherit_dataset(["tank/data", "compression"])
    helper.op_set_dataset(["tank/data", "org.zfsbootmenu:commandline", "quiet splash"])
    assert [c[0] for c in calls] == [
        ["zfs", "set", "compression=zstd", "tank/data"],
        ["zfs", "inherit", "compression", "tank/data"],
        ["zfs", "set", "org.zfsbootmenu:commandline=quiet splash", "tank/data"]]


def test_pool_props_whitelist(calls):
    helper.op_set_pool(["tank", "autotrim", "on"])
    assert calls[0][0] == ["zpool", "set", "autotrim=on", "tank"]
    with pytest.raises(helper.HelperError):
        helper.op_set_pool(["tank", "readonly", "on"])
    with pytest.raises(helper.HelperError):
        helper.op_set_dataset(["tank/data", "bad=prop", "x"])


def test_main_reports_errors_as_json(capsys):
    assert helper.main(["destroy", "tank"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and "Unbekannte Operation" in out["error"]
    assert helper.main(["set-pool", "tank"]) == 1


@pytest.mark.parametrize("pool", ["ssd-pool", "zroot", "4705"])
def test_import_refuses_imported_pool(calls, pool):
    with pytest.raises(helper.HelperError, match="bereits importiert"):
        helper.op_import([pool, "--altroot", "/mnt/x"])
    assert all(c[0][1] != "import" for c in calls)


def test_scan_skips_imported(calls, monkeypatch):
    class P:
        stdout = IMPORT_TEXT.replace("id: 42", "id: 4705")
    monkeypatch.setattr(helper.subprocess, "run", lambda *a, **k: P)
    pools = helper.op_scan([])["pools"]
    assert [p["name"] for p in pools] == ["backup"]
