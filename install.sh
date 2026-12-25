#!/bin/bash
# One-command setup for the ASUS Chromebook Detachable CZ1 (google-katsu) running the
# velvet-os kukui trixie image. Downloads what it needs, checks the machine, then runs setup.
#   sudo bash install.sh check     look only: checks and downloads, changes nothing
#   sudo bash install.sh           install (asks before changing anything)
# Options (environment): LAYOUTS=de,us  keyboard layouts ("" = leave as they are)
#                        USER_NAME=linux  the desktop user
#                        YES=1  do not ask
set -e
REPO=https://github.com/OSRdesign/cz1-katsu-linux
BUNDLE_URL=$REPO/releases/download/v0.2/bundle.tar.gz
BUNDLE_SHA=34932fabfb45ed9e8bfda92dbd7b82f867d2a9913b3f86793a053f0946406801
CAM_KERNEL=6.18.34-stb-cbm+
MODE=${1:-install}
export USER_NAME=${USER_NAME:-linux}

die() { echo "STOP: $*"; exit 1; }
case $MODE in check|install) ;; *) die "usage: sudo bash install.sh [check]";; esac
[ "$(id -u)" = 0 ] || die "run with sudo"

echo "== checking the tablet"
COMPAT=$(tr '\0' ' ' < /proc/device-tree/compatible 2>/dev/null) || COMPAT=
case " $COMPAT" in *" google,katsu"*) ;; *) die "this is not an ASUS CZ1 (google-katsu): $COMPAT";; esac
[ -x /scripts/extend-rootfs.sh ] || die "this does not look like a velvet-os image (see $REPO)"
getent passwd "$USER_NAME" >/dev/null || die "no user '$USER_NAME' (set USER_NAME=...)"
[ "$USER_NAME" = linux ] || echo "note: the GNOME session default is only set for the image's 'linux' user"
curl -fsI https://github.com >/dev/null || die "no network: connect Wi-Fi first"
CAMERAS=yes
case " $COMPAT" in *" google,katsu-sku32 "*) ;; *) CAMERAS="no (only tested on sku32)";; esac
[ "$(uname -r)" = "$CAM_KERNEL" ] || CAMERAS="no (kernel is $(uname -r), the drivers need $CAM_KERNEL)"
echo "   model: $COMPAT"
echo "   cameras and video recording: $CAMERAS"

HERE=$(cd "$(dirname "$0")" && pwd)
if [ ! -f "$HERE/setup.sh" ]; then
  HERE=/opt/cz1-katsu-linux
  [ "$MODE" = check ] && { HERE=$(mktemp -d); trap 'rm -rf "$HERE"' EXIT; }
  echo "== downloading the scripts"
  mkdir -p "$HERE"
  curl -fL --progress-bar "$REPO/archive/refs/heads/main.tar.gz" | tar -xz --strip-components=1 -C "$HERE"
fi
cd "$HERE"

if [ "$CAMERAS" = yes ]; then
  if ! echo "$BUNDLE_SHA  bundle/bundle.tar.gz" | sha256sum --quiet -c - >/dev/null 2>&1; then
    echo "== downloading the camera bundle"
    W=$(mktemp -d)
    curl -fL --progress-bar -o "$W/bundle.tar.gz" "$BUNDLE_URL"
    echo "$BUNDLE_SHA  $W/bundle.tar.gz" | sha256sum --quiet -c - || die "the download does not match the expected checksum"
    mkdir -p bundle; mv "$W/bundle.tar.gz" bundle/; rmdir "$W"
  fi
else
  rm -f bundle/bundle.tar.gz
fi

if [ "$MODE" = check ]; then echo "== check passed. Nothing was changed."; exit 0; fi

if [ -z "${LAYOUTS+x}" ] && [ -z "$YES" ]; then
  echo "Keyboard layouts, e.g. us  or  fr,us  or  de,us (Enter = leave as they are):"
  read -r LAYOUTS </dev/tty
fi
export LAYOUTS=${LAYOUTS-}
echo "This installs GNOME and the CZ1 fixes, and changes system settings. It takes a while."
echo "Keep the charger connected."
if [ -z "$YES" ]; then
  read -r -p "Type yes to continue: " A </dev/tty
  [ "$A" = yes ] || die "nothing changed"
fi

bash ./setup.sh
bash ./keyboard-setup.sh

echo
echo "== installed. Change the default password now:  passwd"
echo "Then restart the tablet (USB: Ctrl+U at the warning screen)."
if [ "$CAMERAS" = yes ]; then
  echo "Cameras need one more step, which writes a boot partition:"
  echo "   cd $HERE && sudo ./camera-boot.sh arm    then restart; it tries once and falls back by itself"
  echo "   cd $HERE && sudo ./camera-boot.sh keep   once the cameras work"
fi
echo "Installing to internal storage (erases ChromeOS): see $REPO"
