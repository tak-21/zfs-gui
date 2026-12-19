"""Which properties are shown by default, with German labels.

Everything not listed here is still shown when the user switches on
"Alle Eigenschaften anzeigen".
"""

COMMON_POOL_PROPS = {
    "health": "Zustand",
    "size": "Größe",
    "allocated": "Belegt",
    "free": "Frei",
    "capacity": "Füllstand",
    "fragmentation": "Fragmentierung",
    "dedupratio": "Deduplizierungsfaktor",
    "altroot": "Alternativer Einhängepunkt (altroot)",
    "bootfs": "Boot-Dataset",
    "ashift": "Sektorgröße (ashift)",
    "autotrim": "Automatisches TRIM",
    "autoexpand": "Automatisch vergrößern",
    "readonly": "Nur lesen",
    "comment": "Kommentar",
}

COMMON_DATASET_PROPS = {
    "type": "Typ",
    "used": "Belegt",
    "available": "Verfügbar",
    "referenced": "Referenziert",
    "mountpoint": "Einhängepunkt",
    "mounted": "Eingehängt",
    "canmount": "Einhängbar",
    "compression": "Kompression",
    "compressratio": "Kompressionsfaktor",
    "recordsize": "Blockgröße (recordsize)",
    "volsize": "Volume-Größe",
    "quota": "Quota",
    "reservation": "Reservierung",
    "atime": "Zugriffszeiten (atime)",
    "relatime": "relatime",
    "readonly": "Nur lesen",
    "encryption": "Verschlüsselung",
    "encryptionroot": "Verschlüsselungs-Wurzel",
    "keystatus": "Schlüssel-Status",
    "keyformat": "Schlüsselformat",
    "snapdir": "Snapshot-Verzeichnis (.zfs)",
    "dedup": "Deduplizierung",
    "creation": "Erstellt",
}

# Properties holding byte counts (formatted as KiB/MiB/... in the GUI)
BYTE_PROPS = {
    "size", "allocated", "free", "used", "available", "referenced", "quota",
    "reservation", "refquota", "refreservation", "volsize", "recordsize",
    "volblocksize", "usedbysnapshots", "usedbydataset", "usedbychildren",
    "usedbyrefreservation", "logicalused", "logicalreferenced", "written",
    "expandsize", "checkpoint", "freeing", "leaked", "bcloneused", "bclonesaved",
    "dedup_table_size", "special_small_blocks",
}

TIMESTAMP_PROPS = {"creation", "snapshots_changed"}

PERCENT_PROPS = {"capacity", "fragmentation"}

# Common raw values shown in German
VALUE_LABELS = {
    "on": "an", "off": "aus", "yes": "ja", "no": "nein",
    "filesystem": "Dateisystem", "volume": "Volume", "snapshot": "Snapshot",
    "available": "entsperrt", "unavailable": "gesperrt",
    "none": "keine", "-": "–", "": "–",
}

# ---------- editing ----------

# Dataset properties that are statistics or fixed at creation time
DATASET_READONLY = {
    "type", "creation", "used", "available", "referenced", "compressratio", "mounted",
    "createtxg", "guid", "usedbysnapshots", "usedbydataset", "usedbychildren",
    "usedbyrefreservation", "objsetid", "refcompressratio", "written", "logicalused",
    "logicalreferenced", "filesystem_count", "snapshot_count", "encryption", "keyformat",
    "pbkdf2iters", "encryptionroot", "keystatus", "snapshots_changed", "utf8only",
    "normalization", "casesensitivity", "volblocksize", "version", "origin", "clones",
    "defer_destroy", "userrefs", "receive_resume_token", "inconsistent", "longname",
}

# Must stay in sync with SETTABLE_POOL_PROPS in helper.py
POOL_EDITABLE = {
    "autotrim", "autoexpand", "autoreplace", "comment", "failmode", "listsnapshots",
    "delegation", "multihost", "compatibility", "bootfs", "cachefile",
}

ON_OFF = ["on", "off"]
VALUE_CHOICES = {
    "compression": ["on", "off", "lz4", "zstd", "zstd-fast", "gzip", "zle", "lzjb"],
    "atime": ON_OFF, "relatime": ON_OFF, "readonly": ON_OFF, "exec": ON_OFF,
    "setuid": ON_OFF, "devices": ON_OFF, "overlay": ON_OFF, "zoned": ON_OFF,
    "vscan": ON_OFF, "nbmand": ON_OFF, "utf8only": ON_OFF, "volthreading": ON_OFF,
    "canmount": ["on", "off", "noauto"],
    "snapdir": ["hidden", "visible"],
    "dedup": ["off", "on", "verify", "sha256", "sha512", "skein", "edonr", "blake3"],
    "checksum": ["on", "off", "fletcher4", "sha256", "sha512", "skein", "edonr", "blake3"],
    "sync": ["standard", "always", "disabled"],
    "xattr": ["on", "off", "sa", "dir"],
    "acltype": ["off", "posix", "nfsv4"],
    "aclinherit": ["discard", "noallow", "restricted", "passthrough", "passthrough-x"],
    "aclmode": ["discard", "groupmask", "passthrough", "restricted"],
    "primarycache": ["all", "none", "metadata"],
    "secondarycache": ["all", "none", "metadata"],
    "logbias": ["latency", "throughput"],
    "copies": ["1", "2", "3"],
    "dnodesize": ["legacy", "auto", "1k", "2k", "4k", "8k", "16k"],
    "redundant_metadata": ["all", "most", "some", "none"],
    "volmode": ["default", "full", "geom", "dev", "none"],
    "snapdev": ["hidden", "visible"],
    "recordsize": ["4K", "8K", "16K", "32K", "64K", "128K", "256K", "512K", "1M"],
    "prefetch": ["all", "none", "metadata"],
    "direct": ["standard", "always", "disabled"],
    # pool
    "autotrim": ON_OFF, "autoexpand": ON_OFF, "autoreplace": ON_OFF,
    "listsnapshots": ON_OFF, "delegation": ON_OFF, "multihost": ON_OFF,
    "failmode": ["wait", "continue", "panic"],
}

# Changing these on the pool that holds the running system can make it unbootable
ROOT_POOL_DANGEROUS = {
    "mountpoint", "canmount", "readonly", "keylocation", "bootfs", "overlay", "exec",
    "setuid", "devices", "acltype", "xattr", "mlslabel", "zoned", "cachefile",
    "org.zfsbootmenu:commandline",
}
