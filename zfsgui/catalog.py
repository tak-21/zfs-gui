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
