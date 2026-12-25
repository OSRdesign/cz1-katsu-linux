#!/bin/bash
# Copy the running USB system to the CZ1's internal storage with velvet-os vtinstall.
#   check            look only (default)
#   I-ACCEPT-ERASE   ERASE the internal storage (ChromeOS and everything on it) and install
set -e
MODE=${1:-check}
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
fail=0; ok() { echo "  ok    $*"; }; no() { echo "  FAIL  $*"; fail=1; }
ROOT=$(findmnt -no SOURCE / | sed 's/\[.*//'); SRC=$(lsblk -no PKNAME "$ROOT" | head -1)
case $SRC in sd*) ok "running from USB ($SRC)";; *) no "not running from the USB stick (root on $SRC)";; esac
[ -b /dev/mmcblk0 ] && ok "internal storage: $(( $(blockdev --getsize64 /dev/mmcblk0) / 1000000000 )) GB" || no "no /dev/mmcblk0"
[ -z "$(lsblk -nro MOUNTPOINTS /dev/mmcblk0 | tr -d '[:space:]')" ] && ok "internal storage not in use" || no "an internal partition is mounted"
USED=$(df --output=used -BG / | tail -1 | tr -dc 0-9); [ "$USED" -lt 30 ] && ok "system to copy: ${USED} GB" || no "system too big: ${USED} GB"
[ "$(cat /sys/class/power_supply/CROS_USBPD_CHARGER0/online)" = 1 ] && ok "charger connected" || no "connect the charger"
ok "battery $(cat /sys/class/power_supply/sbs-*/capacity)%"
command -v vtinstall >/dev/null && ok "vtinstall $(dpkg-query -W -f='${Version}' velvet-tools)" || no "vtinstall missing"
[ -f /opt/cz1-camera/versions ] && ok "camera files present (copied with the system)" || no "/opt/cz1-camera missing"
[ -e /etc/systemd/system/sleep.target ] && ok "sleep disabled (cannot interrupt the copy)" || no "sleep is enabled"
[ -b /dev/mmcblk0boot0 ] && ok "firmware lives elsewhere; boot areas are not touched"
if [ $fail = 1 ]; then echo "not ready"; exit 1; fi
if [ "$MODE" != I-ACCEPT-ERASE ]; then echo "ready. Nothing was changed."; exit 0; fi

sync
systemctl --user -M linux@ stop pipewire.socket pipewire wireplumber 2>/dev/null || true
yes | vtinstall mmcblk0 2>&1 | tee /var/log/cz1-internal-install.log | grep -E "^\[|rror|denied|No space" || true
sync

echo "[check] verifying the result"
mount -o ro /dev/mmcblk0p4 /mnt && mount -o ro /dev/mmcblk0p3 /mnt/boot
for f in /etc/fstab /opt/cz1-camera/versions /usr/bin/snapshot /lib/modules/$(uname -r)/updates/cz1-camera/mtk-cam-isp.ko; do
  [ -s "/mnt$f" ] && echo "  ok    $f" || echo "  FAIL  $f"; done
grep -q rootemmc /mnt/etc/fstab && echo "  ok    fstab points to internal storage" || echo "  FAIL  fstab"
K=$(ls /mnt/boot/vmlinux.kpart-initrd-$(uname -r)); echo "  boot image $(stat -c%s $K) bytes"
cmp -n "$(stat -c%s $K)" "$K" /dev/mmcblk0p1 && echo "  ok    kernel slot 1 written" || echo "  FAIL  kernel slot 1"
umount /mnt/boot /mnt
cgpt show -i 1 -P /dev/mmcblk0
