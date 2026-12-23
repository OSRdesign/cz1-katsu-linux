#!/bin/bash
# ASUS CZ1 (katsu): cameras, hardware video recording and playback settings.
# Run as root, after setup.sh, from the folder that holds bundle/bundle.tar.gz.
# Installs prebuilt pieces; they fit ONLY the kernel and packages named below.
# It does not touch the boot partitions: run camera-boot.sh afterwards.
set -e
cd "$(dirname "$0")"
export DEBIAN_FRONTEND=noninteractive
USER_NAME=${USER_NAME:-linux}
USER_HOME=$(getent passwd "$USER_NAME" | cut -d: -f6)
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
[ -n "$USER_HOME" ] || { echo "no user $USER_NAME"; exit 1; }

B=/opt/cz1-camera
rm -rf "$B"; mkdir -p "$B"
tar -xzf bundle/bundle.tar.gz -C "$B"
( cd "$B" && sha256sum --quiet -c SHA256 )
. "$B/versions"
[ "$(uname -r)" = "$KERNEL" ] || { echo "kernel is $(uname -r), bundle is for $KERNEL: rebuild from $B/src"; exit 1; }

echo "== packages"
grep -rqs trixie-backports /etc/apt/sources.list /etc/apt/sources.list.d/ ||
  echo 'deb http://deb.debian.org/debian/ trixie-backports main' > /etc/apt/sources.list.d/cz1-backports.list
apt-get update -qq
apt-get install -y -qq v4l-utils cgpt vboot-kernel-utils u-boot-tools mpv

echo "== patched camera library and app, with the sound server they were tested with (held against updates)"
apt-get install -y -qq --reinstall --allow-downgrades --allow-change-held-packages "$B"/debs/*.deb
apt-mark hold libcamera0.7 libcamera-ipa libcamera-tools libcamera-v4l2 gstreamer1.0-libcamera gnome-snapshot >/dev/null

echo "== patched video plugin (hardware H.264)"
P=/usr/lib/aarch64-linux-gnu/gstreamer-1.0/libgstvideo4linux2.so
dpkg-divert --local --rename --divert /usr/lib/aarch64-linux-gnu/libgstvideo4linux2.so.debian --add "$P" >/dev/null
install -m644 "$B/libgstvideo4linux2.so" "$P"

echo "== camera drivers"
M=/lib/modules/$KERNEL/updates/cz1-camera
mkdir -p "$M"; install -m644 "$B"/modules/*.ko "$M/"; depmod "$KERNEL"

echo "== settings"
(cd "$B/etc" && find . -type f -exec install -D -m644 {} /etc/{} \;)
install -D -m644 "$B/ov8856.yaml" /usr/share/libcamera/ipa/simple/ov8856.yaml
udevadm control --reload

echo "== video player: mpv, processor decoding (chip decoding shows green on screen)"
install -d -o "$USER_NAME" -g "$USER_NAME" "$USER_HOME/.config" "$USER_HOME/.config/mpv"
install -m644 -o "$USER_NAME" -g "$USER_NAME" "$B/mpv.conf" "$USER_HOME/.config/mpv/mpv.conf"
runuser -u "$USER_NAME" -- env HOME="$USER_HOME" xdg-mime default mpv.desktop video/mp4 video/webm
rm -rf "$USER_HOME/.cache/gstreamer-1.0"

sync
echo "== done. Now: sudo ./camera-boot.sh arm, restart, press Ctrl+U"
