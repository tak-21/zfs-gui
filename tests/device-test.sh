#!/bin/bash
# Tests the root helper on a real machine with throw-away pools made of files.
# Only pools named zfsgui-test-* are created, changed and destroyed.
# Run as root (e.g. pkexec bash tests/device-test.sh LOGFILE).
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
LOG="${1:-/tmp/zfsgui-device-test.log}"
WORK=/dev/shm/zfsgui-test
ALT=/mnt/zfsgui-test
TMPROOT=/mnt/zfsgui-tmp
H=(/usr/bin/python3 -I "$HERE/zfsgui/helper.py")
PASS=0; FAIL=0
LOOPS=()

exec > >(tee "$LOG") 2>&1
[ "$(id -u)" = 0 ] || { echo "Muss als root laufen"; exit 1; }

cleanup() {
  echo "== Aufräumen"
  for p in zfsgui-test-a zfsgui-test-enc; do
    zpool list "$p" >/dev/null 2>&1 && zpool destroy -f "$p" && echo "zerstört: $p"
  done
  for l in "${LOOPS[@]}"; do losetup -d "$l" 2>/dev/null && echo "losetup -d $l"; done
  rm -rf "$WORK"
  for d in "$ALT" "$TMPROOT"; do  # only empty directories left behind by the test
    [ -d "$d" ] && find "$d" -depth -type d -empty -delete
  done
  echo "== Ergebnis: $PASS ok, $FAIL Fehler"
  [ -n "${SUDO_USER:-${PKEXEC_UID:-}}" ] && chown "${PKEXEC_UID:-$SUDO_USER}" "$LOG" 2>/dev/null
}
trap cleanup EXIT

check() {  # check "Beschreibung" Bedingung...
  local desc="$1"; shift
  if "$@"; then echo "OK   $desc"; PASS=$((PASS+1)); else echo "FEHLER $desc"; FAIL=$((FAIL+1)); fi
}
json_ok() { grep -q '"ok": true' <<<"$1"; }
json_err() { grep -q '"ok": false' <<<"$1"; }

echo "== Vorbereitung $(date)"
for p in zfsgui-test-a zfsgui-test-enc; do
  zpool list "$p" >/dev/null 2>&1 && { echo "$p existiert bereits, Abbruch"; exit 1; }
done
mkdir -p "$WORK"
for f in a1 a2 e1; do truncate -s 256M "$WORK/$f.img"; LOOPS+=("$(losetup -f --show "$WORK/$f.img")"); done
echo "Loop-Geräte: ${LOOPS[*]}"
zpool create -R "$TMPROOT" -o ashift=12 -O mountpoint=/testdata zfsgui-test-a mirror "${LOOPS[0]}" "${LOOPS[1]}"
zfs create zfsgui-test-a/sub
printf 'zfsgui-test\n' | zpool create -R "$TMPROOT" -O encryption=on -O keyformat=passphrase \
  -O keylocation=prompt -O mountpoint=/enc zfsgui-test-enc "${LOOPS[2]}"
zfs create zfsgui-test-enc/child
zpool export zfsgui-test-a
zpool export zfsgui-test-enc
echo

echo "== a) scan"
out=$("${H[@]}" scan); echo "$out"
check "scan findet zfsgui-test-a" grep -q '"name": "zfsgui-test-a"' <<<"$out"
check "scan findet zfsgui-test-enc" grep -q '"name": "zfsgui-test-enc"' <<<"$out"

echo "== b) import mit altroot"
out=$("${H[@]}" import zfsgui-test-a --altroot "$ALT"); echo "$out"
check "import ok" json_ok "$out"
zfs list -r -o name,mountpoint,mounted zfsgui-test-a
check "altroot gesetzt" [ "$(zpool get -H -o value altroot zfsgui-test-a)" = "$ALT" ]
check "eingehängt unter $ALT/testdata" mountpoint -q "$ALT/testdata"

echo "== c) import verschlüsselt"
out=$("${H[@]}" import zfsgui-test-enc --altroot "$ALT"); echo "$out"
check "import ok" json_ok "$out"
check "Schlüssel nicht geladen" [ "$(zfs get -H -o value keystatus zfsgui-test-enc)" = unavailable ]

echo "== d) load-key"
out=$(printf 'falsch\n' | "${H[@]}" load-key zfsgui-test-enc); echo "$out"
check "falsche Passphrase abgelehnt" json_err "$out"
out=$(printf 'zfsgui-test\n' | "${H[@]}" load-key zfsgui-test-enc); echo "$out"
check "richtige Passphrase ok" json_ok "$out"
check "child eingehängt" [ "$(zfs get -H -o value mounted zfsgui-test-enc/child)" = yes ]

echo "== e) set/inherit"
out=$("${H[@]}" set-dataset zfsgui-test-a/sub compression zstd); echo "$out"
check "compression=zstd lokal" [ "$(zfs get -H -o value,source compression zfsgui-test-a/sub)" = "$(printf 'zstd\tlocal')" ]
out=$("${H[@]}" inherit-dataset zfsgui-test-a/sub compression); echo "$out"
check "compression nicht mehr lokal" [ "$(zfs get -H -o source compression zfsgui-test-a/sub)" != local ]

echo "== f) Pool-Eigenschaften und Sperren"
out=$("${H[@]}" set-pool zfsgui-test-a autotrim on); echo "$out"
check "autotrim=on" [ "$(zpool get -H -o value autotrim zfsgui-test-a)" = on ]
out=$("${H[@]}" set-pool zfsgui-test-a readonly on); echo "$out"
check "readonly abgelehnt" json_err "$out"
out=$("${H[@]}" destroy zfsgui-test-a); echo "$out"
check "destroy abgelehnt" json_err "$out"
check "Pool noch da" zpool list zfsgui-test-a
