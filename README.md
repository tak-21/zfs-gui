# ZFS-Verwaltung (zfs-gui)

Native Desktop-App zum Verwalten von ZFS-Pools unter Linux Mint Cinnamon.
Geschrieben in Python mit GTK 3, wie die Systemwerkzeuge von Linux Mint, und
lauffähig unter X11 und Wayland.

## Stand

Version 0.1 zeigt nur an und verändert nichts:

- Pools mit Zustand, Größe und Füllstand
- Status: Geräte-Baum (vdevs) mit Fehlerzählern, letzter Scrub, Hinweise von `zpool status`
- Pool-Eigenschaften: die gängigsten sichtbar, alle per Häkchen einblendbar
- Datasets und Volumes als Baum, mit Verschlüsselungs- und Schlüsselstatus und Eigenschaften
- Snapshots

Geplant: Pools importieren (mit wählbarem Einhängeort), verschlüsselte Pools
entsperren, Eigenschaften ändern. Aktionen mit Root-Rechten laufen dann über
die normale Passwortabfrage des Systems (polkit).

## Voraussetzungen

- OpenZFS 2.3 oder neuer (für die JSON-Ausgabe `-j`)
- `python3-gi` und `gir1.2-gtk-3.0` (unter Linux Mint vorinstalliert)

## Starten

```sh
./bin/zfs-gui
```

## Tests

```sh
python3 -m pytest tests
```
