#!/bin/sh
# CZ1 keyboard: the ChromeOS top row via keyd, and the keyboard layouts. Run as root.
# Needs network if keyd is missing.
# LAYOUTS: first one is the default. "fr,us" if unset; LAYOUTS="" leaves layouts as they are.
set -e
cd "$(dirname "$0")"
U=${USER_NAME:-linux}
command -v keyd.rvaiya >/dev/null || apt-get install -y keyd
install -D -m644 keyboard/cz1.conf /etc/keyd/cz1.conf
systemctl enable keyd
systemctl restart keyd
L=${LAYOUTS-fr,us}
[ -n "$L" ] || { echo "top row set; layouts unchanged"; exit 0; }
case $L in *[!a-z,]*) echo "layouts must be codes like us or fr,us"; exit 1;; esac
# login screen and console
V=$(printf %s "$L" | tr -cd ,)
sed -i "s/^XKBLAYOUT=.*/XKBLAYOUT=\"$L\"/; s/^XKBVARIANT=.*/XKBVARIANT=\"$V\"/" /etc/default/keyboard
# desktop: Search+Space switches
ID=$(id -u "$U")
SRC="[$(printf %s "$L" | sed "s/[a-z]\+/('xkb', '&')/g; s/,(/, (/g")]"
if [ -S /run/user/$ID/bus ]; then
  su "$U" -c "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$ID/bus gsettings set org.gnome.desktop.input-sources sources \"$SRC\""
else
  su "$U" -c "dbus-run-session gsettings set org.gnome.desktop.input-sources sources \"$SRC\""
fi
echo "keyboard set: $L"
