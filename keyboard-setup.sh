#!/bin/sh
# CZ1 keyboard: French (AZERTY) with English (US QWERTY) as second layout,
# and the ChromeOS top row via keyd. Run as root. Needs network if keyd is missing.
set -e
cd "$(dirname "$0")"
U=${USER_NAME:-linux}
command -v keyd.rvaiya >/dev/null || apt-get install -y keyd
install -D -m644 keyboard/cz1.conf /etc/keyd/cz1.conf
systemctl enable keyd
systemctl restart keyd
# login screen and console
sed -i 's/^XKBLAYOUT=.*/XKBLAYOUT="fr,us"/; s/^XKBVARIANT=.*/XKBVARIANT=","/' /etc/default/keyboard
# desktop: French first; Search+Space switches
ID=$(id -u "$U")
SRC="[('xkb', 'fr'), ('xkb', 'us')]"
if [ -S /run/user/$ID/bus ]; then
  su "$U" -c "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$ID/bus gsettings set org.gnome.desktop.input-sources sources \"$SRC\""
else
  su "$U" -c "dbus-run-session gsettings set org.gnome.desktop.input-sources sources \"$SRC\""
fi
echo "keyboard set: fr, us"
