#!/bin/bash
# Run once, after the first start from internal storage (USB stick removed).
set -e
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
ROOT=$(findmnt -no SOURCE / | sed 's/\[.*//')
case $ROOT in /dev/mmcblk0p*) ;; *) echo "not running from internal storage ($ROOT): nothing done"; exit 1;; esac
if [ ! -f /swap/file.0 ]; then
  mkdir -p /swap; btrfs filesystem mkswapfile --size 2g /swap/file.0; swapon /swap/file.0
fi
swapon --show
# the copy comes from the stick, where sleep is disabled
systemctl unmask sleep.target suspend.target
echo "next: sudo ./camera-boot.sh arm, then restart with Ctrl+D"
