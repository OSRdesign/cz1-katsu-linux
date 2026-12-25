#!/bin/bash
# ASUS CZ1 (katsu): make the chip's image converter (MDP3) work, so Video Player can use the
# chip decoder. The converter returns blank pictures with linux-firmware's SCP firmware; the one
# ChromeOS ships works. This copies it from YOUR ChromeOS recovery stick or image. The file is
# Google's and MediaTek's: it is not part of this repository, do not redistribute it.
#   sudo ./video-decode-setup.sh                 find a plugged-in recovery stick
#   sudo ./video-decode-setup.sh FILE.bin        read an unpacked recovery image instead
#   sudo ./video-decode-setup.sh undo            back to the original firmware and player
# Restart afterwards.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
DEST=/lib/firmware/updates/mediatek/mt8183/scp.img
PLAY=/usr/lib/python3/dist-packages/showtime/play.py
TESTED=0b93ddb0b3ae4d295da53fceb5a7acee   # kukui_scp_v2.0.2798, ChromeOS 16868.39.0
die() { echo "STOP: $*"; exit 1; }
[ "$(id -u)" = 0 ] || die "run with sudo"
case " $(tr '\0' ' ' < /proc/device-tree/compatible)" in *" google,katsu"*) ;; *) die "not an ASUS CZ1 (google-katsu)";; esac

if [ "$1" = undo ]; then
  rm -f "$DEST"
  if [ -f "$PLAY.cz1-orig" ] && grep -q CZ1 "$PLAY"; then mv "$PLAY.cz1-orig" "$PLAY"; fi
  echo "undone: restart the tablet"; exit 0
fi

M=$(mktemp -d); LOOP=
cleanup() { mountpoint -q "$M" && umount "$M"; [ -z "$LOOP" ] || losetup -d "$LOOP"; rmdir "$M"; }
trap cleanup EXIT
if [ -n "$1" ]; then
  [ -f "$1" ] || die "no such file: $1"
  LOOP=$(losetup --find --show --read-only --partscan "$1"); sleep 1
  PARTS=$(lsblk -rno PATH,PARTLABEL "$LOOP" | awk '$2=="ROOT-A"{print $1}')
else
  PARTS=$(lsblk -rno PATH,PARTLABEL | awk '$2=="ROOT-A"{print $1}')
fi
[ -n "$PARTS" ] || die "no ChromeOS system found: plug in the recovery stick, or give the image file"

SRC=
for p in $PARTS; do
  mount -o ro,noload "$p" "$M" 2>/dev/null || continue
  if grep -q '^CHROMEOS_RELEASE_BOARD=kukui' "$M/etc/lsb-release" 2>/dev/null &&
     [ -f "$M/lib/firmware/mediatek/mt8183/scp.img" ]; then SRC=$p; break; fi
  umount "$M"
done
[ -n "$SRC" ] || die "no kukui ChromeOS with this firmware found (is it the CZ1's recovery image?)"

NEW=$M/lib/firmware/mediatek/mt8183/scp.img
echo "found: $(grep -a -m1 -o 'kukui_scp_v[0-9.]*-[0-9a-f]*' "$NEW") on $SRC"
[ "$(md5sum < "$NEW" | cut -d' ' -f1)" = "$TESTED" ] ||
  echo "note: not the version tested with this script; if video or sound misbehave, run: $0 undo"
install -D -m644 "$NEW" "$DEST"

apt-get install -y -qq --no-upgrade showtime gstreamer1.0-plugins-good gstreamer1.0-plugins-bad >/dev/null
python3 "$HERE/patches/showtime-mdp.py"
echo "done: restart the tablet, then open videos with Video Player"
