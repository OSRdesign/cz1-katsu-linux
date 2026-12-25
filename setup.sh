#!/bin/bash
# ASUS CZ1 (katsu): apply every fix to a fresh velvet-os kukui trixie image.
# Run as root from a folder holding the other files of this project.
set -e
cd "$(dirname "$0")"
export DEBIAN_FRONTEND=noninteractive

echo "== grow root filesystem (only if the disk has unused space)"
PART=$(findmnt -no SOURCE / | sed 's/\[.*//'); P=/sys/class/block/${PART#/dev/}
DISK=/sys/class/block/$(lsblk -no PKNAME "$PART" | head -1)
if [ $(( $(cat $DISK/size) - $(cat $P/start) - $(cat $P/size) )) -gt 2097152 ]; then /scripts/extend-rootfs.sh; sync; fi
echo "== packages"
apt-get update -qq
apt-get install -y -qq --no-install-recommends gnome-session gnome-shell gdm3 gnome-control-center \
  gnome-terminal nautilus gnome-settings-daemon iio-sensor-proxy chromium iw iputils-ping curl python3-websocket
apt-get clean

echo "== speakers";               python3 fix_audio.py
echo "== landscape for XFCE"
install -m644 60-touch-rotate-left.conf /etc/X11/xorg.conf.d/
cp /etc/X11/xorg.conf.d.samples/31-monitor-rotate-left.conf /etc/X11/xorg.conf.d/
rm -f /etc/X11/xorg.conf.d/31-monitor.conf
echo "== auto-rotate sensor"
install -D -m644 61-cz1-sensor.hwdb /etc/udev/hwdb.d/61-cz1-sensor.hwdb; systemd-hwdb update
echo "== Wi-Fi power saving off"
printf '[connection]\nwifi.powersave = 2\n' > /etc/NetworkManager/conf.d/zz-cz1-wifi-powersave.conf
echo "== graphics clock"
printf 'w /sys/class/devfreq/13040000.gpu/max_freq - - - - 800000000\nw /sys/class/devfreq/13040000.gpu/min_freq - - - - 300000000\n' > /etc/tmpfiles.d/cz1-gpu.conf
echo "== sleep: suspend on internal storage only, never hibernate"
systemctl mask hibernate.target hybrid-sleep.target
case "$(findmnt -no SOURCE /)" in
  /dev/mmcblk0*) systemctl unmask sleep.target suspend.target ;;
  *)             systemctl mask sleep.target suspend.target ;;
esac
echo "== GNOME login screen"
echo /usr/sbin/gdm3 > /etc/X11/default-display-manager
systemctl disable lightdm || true
ln -sf /usr/lib/systemd/system/gdm3.service /etc/systemd/system/display-manager.service
mkdir -p /var/lib/AccountsService/users
printf '[User]\nSession=gnome-wayland\n' > /var/lib/AccountsService/users/linux
sh ./touch-setup.sh
# keyboard layout and top row are a separate step: keyboard-setup.sh
sync
if [ -f bundle/bundle.tar.gz ]; then echo "== cameras and video"; ./camera-setup.sh; fi
echo "== done, restart the tablet"
