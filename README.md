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

Aktionen (ab 0.2):

- **Pool importieren…**: sucht nicht eingebundene Pools; Einhängeort (altroot)
  wählbar, Standard `/mnt/<pool>`; optional ohne Einhängen oder nur lesend
- **Entsperren…**: fragt die Passphrase für gesperrte verschlüsselte Datasets ab
  und hängt sie danach ein
- **Eigenschaften ändern**: Doppelklick oder „Ändern…“; jede Änderung zeigt vorher
  den genauen Befehl. Riskante Änderungen am Pool des laufenden Systems brauchen
  eine zusätzliche Bestätigung.

Aktionen mit Root-Rechten laufen über die normale Passwortabfrage des Systems
(polkit/pkexec) und einen kleinen Helfer (`zfsgui/helper.py`), der nur eine feste
Liste von Befehlen mit geprüften Argumenten ausführt. Exportieren, Löschen oder
Zerstören kann die App bewusst nicht.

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
