#!/bin/bash
# ASUS CZ1 (katsu): the camera-enabled boot, in kernel slot 2 of the system disk.
# Slot 1 (the normal boot, no cameras) is never written.
#   build  make the image from slot 1's kernel + the camera device tree (writes nothing to the disk)
#   arm    build, write slot 2, try it ONCE at the next start (falls back to slot 1 by itself)
#   keep   run while booted with cameras: make slot 2 permanent (gives up the automatic fallback)
#   undo   go back to booting slot 1
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
ACTION=${1:-}
case $ACTION in build|arm|keep|undo) ;; *) echo "usage: $0 build|arm|keep|undo"; exit 1;; esac

ROOT=$(findmnt -no SOURCE / | sed 's/\[.*//')
DISK=/dev/$(lsblk -no PKNAME "$ROOT" | head -1)
case $DISK in *[0-9]) SEP=p;; *) SEP=;; esac
SLOT1=$DISK${SEP}1; SLOT2=$DISK${SEP}2
for i in 1 2; do
  [ "$(cgpt show -i $i -t "$DISK" | tr a-f A-F)" = FE3A2A5D-4F32-41A7-B725-ACCC3285A309 ] ||
    { echo "$DISK partition $i is not a ChromeOS kernel partition"; exit 1; }
done

if [ "$ACTION" = undo ]; then
  cgpt add -i 2 -P 0 -T 0 -S 0 "$DISK"; echo "next start uses the normal boot"; exit 0
fi
if [ "$ACTION" = keep ]; then
  [ -e /proc/device-tree/soc/i2c@11009000/sensor-main@10 ] || { echo "not booted with cameras: nothing changed"; exit 1; }
  cgpt add -i 2 -P 12 -S 1 -T 0 "$DISK"; echo "camera boot is now the default"; exit 0
fi

B=/opt/cz1-camera
. "$B/versions"
ORIG=/boot/dtb-$KERNEL/mt8183-kukui-katsu-sku32.dtb
[ "$(sha256sum "$ORIG" | cut -d' ' -f1)" = "$DTB_SHA" ] ||
  { echo "the image's device tree differs from the one the camera tree was made from: rebuild it"; exit 1; }

W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd "$W"
dd if="$SLOT1" of=slot1.bin bs=1M status=none
futility vbutil_kernel --get-vmlinuz slot1.bin --vmlinuz-out kernel.itb >/dev/null
futility vbutil_kernel --verify slot1.bin --verbose | sed -n '/^Config:/{n;p}' > cmdline
[ -s cmdline ] || { echo "could not read the kernel command line"; exit 1; }
dd if=/dev/zero of=bootloader.bin bs=512 count=1 status=none
python3 "$HERE/swap_dtb.py" kernel.itb "$ORIG" "$B/boot/katsu-cam.dtb" kernel-cam.itb
K=/usr/share/vboot/devkeys
futility vbutil_kernel --pack kernel-cam.kpart --keyblock $K/kernel.keyblock --signprivate $K/kernel_data_key.vbprivk \
  --version 1 --config cmdline --bootloader bootloader.bin --vmlinuz kernel-cam.itb --arch arm
futility vbutil_kernel --verify kernel-cam.kpart >/dev/null
install -m644 kernel-cam.kpart "$B/kernel-cam.kpart"
sha256sum "$B/kernel-cam.kpart"

if [ "$ACTION" = arm ]; then
  [ "$(stat -c%s kernel-cam.kpart)" -le "$(blockdev --getsize64 "$SLOT2")" ] || { echo "image too big for slot 2"; exit 1; }
  cgpt add -i 2 -P 0 -T 0 -S 0 "$DISK"
  dd if=kernel-cam.kpart of="$SLOT2" bs=1M conv=fsync status=none
  cgpt add -i 2 -P 12 -T 1 -S 0 "$DISK"
  case $DISK in *mmcblk*) KEY=Ctrl+D;; *) KEY=Ctrl+U;; esac
  echo "armed for one try: restart and press $KEY"
fi
