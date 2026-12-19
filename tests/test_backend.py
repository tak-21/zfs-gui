"""Backend tests with synthetic JSON in the format of OpenZFS 2.4 (`-j -p`)."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from zfsgui.backend import Zfs, human_bytes  # noqa: E402


def P(value, typ="NONE", data="-"):
    return {"value": value, "source": {"type": typ, "data": data}}


HDR = {"output_version": {"vers_major": 0, "vers_minor": 1}}

ZPOOL_LIST = {**HDR, "pools": {"tank": {
    "name": "tank", "type": "POOL", "state": "ONLINE", "pool_guid": "1",
    "properties": {"size": P("1099511627776"), "capacity": P("30"),
                   "health": P("ONLINE"), "altroot": P("-", "DEFAULT")}}}}

DISK = {"name": "sda", "vdev_type": "disk", "path": "/dev/sda", "class": "normal",
        "state": "ONLINE", "read_errors": "0", "write_errors": "0", "checksum_errors": "2"}

ZPOOL_STATUS = {**HDR, "pools": {"tank": {
    "name": "tank", "state": "ONLINE", "status": "Some features are not enabled.\n\t",
    "action": "Enable all features using 'zpool upgrade'.\n", "error_count": "0",
    "scan_stats": {"function": "SCRUB", "state": "FINISHED", "start_time": "1000",
                   "end_time": "1600", "errors": "0", "examined": "5", "to_examine": "5"},
    "vdevs": {"tank": {"name": "tank", "vdev_type": "root", "state": "ONLINE",
                       "read_errors": "0", "write_errors": "0", "checksum_errors": "0",
                       "vdevs": {"raidz2-0": {"name": "raidz2-0", "vdev_type": "raidz",
                                              "state": "ONLINE", "read_errors": "0",
                                              "write_errors": "0", "checksum_errors": "0",
                                              "vdevs": {"sda": DISK}}}}}}}}

ZFS_LIST = {**HDR, "datasets": {
    "tank": {"name": "tank", "type": "FILESYSTEM", "pool": "tank",
             "properties": {"used": P("100"), "mountpoint": P("none", "LOCAL")}},
    "tank/vol": {"name": "tank/vol", "type": "VOLUME", "pool": "tank",
                 "properties": {"used": P("50"), "mountpoint": P("-")}}}}

ZFS_SNAPS = {**HDR, "datasets": {
    "tank/data@s1": {"name": "tank/data@s1", "type": "SNAPSHOT", "pool": "tank",
                     "dataset": "tank/data", "snapshot_name": "s1",
                     "properties": {"creation": P("1792827939"), "used": P("0")}}}}

ZFS_GET = {**HDR, "datasets": {"tank/data": {"name": "tank/data", "properties": {
    "compression": P("lz4", "INHERITED", "tank"), "quota": P("0", "DEFAULT"),
    "org.example:note": P("hi", "LOCAL")}}}}


def runner(argv):
    key = tuple(argv[:2])
    if key == ("zpool", "list"):
        return json.dumps(ZPOOL_LIST)
    if key == ("zpool", "status"):
        return json.dumps(ZPOOL_STATUS)
    if key == ("zfs", "list"):
        return json.dumps(ZFS_SNAPS if "snapshot" in argv else ZFS_LIST)
    if key == ("zfs", "get"):
        return json.dumps(ZFS_GET)
    raise AssertionError(argv)


def test_pools():
    (pool,) = Zfs(runner).pools()
    assert pool.name == "tank" and pool.num("size") == 1099511627776
    assert pool.props["altroot"].source_label == "Standard"


def test_status_tree_and_scan():
    st = Zfs(runner).pool_status("tank")
    assert st.root.vdev_type == "root"
    raidz = st.root.children[0]
    assert raidz.name == "raidz2-0"
    assert raidz.children[0].checksum_errors == 2
    assert st.scan.end_time - st.scan.start_time == 600
    assert st.error_count == 0


def test_datasets_and_snapshots():
    zfs = Zfs(runner)
    ds = {d.name: d for d in zfs.datasets("tank")}
    assert ds["tank/vol"].type == "VOLUME" and ds["tank/vol"].val("mountpoint") == "-"
    (snap,) = zfs.snapshots("tank")
    assert snap.parent_dataset == "tank/data" and snap.snapshot_name == "s1"
    assert snap.num("creation") == 1792827939


def test_dataset_properties_sources():
    props = Zfs(runner).dataset_properties("tank/data")
    assert props["compression"].source_label == "Geerbt von tank"
    assert props["org.example:note"].source_label == "Lokal gesetzt"


def test_human_bytes():
    assert human_bytes(1099511627776) == "1,0 TiB"
    assert human_bytes(512) == "512 B"
    assert human_bytes(None) == "–"


def test_display_name_modes(tmp_path):
    target = tmp_path / "nvme0n1p2"
    target.touch()
    link = tmp_path / "nvme-Force_MP510_X-part2"
    link.symlink_to(target)
    st = Zfs(runner).pool_status("tank")
    disk = st.root.children[0].children[0]
    disk.path, disk.name = str(link), "nvme-Force_MP510_X-part2"
    assert disk.display_name("by-id") == "nvme-Force_MP510_X-part2"
    assert disk.display_name("path") == str(link)
    # outside /dev the ZFS name is kept
    assert disk.display_name("dev") == "nvme-Force_MP510_X-part2"
    assert st.root.children[0].display_name("dev") == "raidz2-0"
