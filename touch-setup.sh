#!/bin/sh
# install the touchscreen startup fix (run as root)
set -e
cd "$(dirname "$0")"
install -m755 cz1-touch-fix /usr/local/sbin/cz1-touch-fix
install -m644 cz1-touch-fix.service /etc/systemd/system/cz1-touch-fix.service
systemctl daemon-reload
systemctl enable cz1-touch-fix.service
