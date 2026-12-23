# Debian on the ASUS Chromebook Detachable CZ1 (google-katsu), cameras included

The CZ1 stopped getting ChromeOS updates. This is what it took to run Debian 13 on one and get
its hardware working, so that other owners can keep theirs out of the bin.

**Read this first**

- Developed and tested on **one device** (`katsu`, sku32), running from a USB stick.
- Written **with an AI assistant** (Claude), tested by me.. Treat it as
  a hobby project, not reviewed upstream code. Some projects refuse AI-assisted contributions:
  do not submit these patches to postmarketOS/Nura or libcamera.
- It modifies kernel boot partitions on the disk it runs from. It never writes the internal
  storage. Have a ChromeOS recovery stick before you start. No warranty.

## Base system

[velvet-os](https://github.com/velvet-os/imagebuilder) `chromebook_kukui` Debian trixie image
(260610), kernel `6.18.34-stb-cbm+`. Developer mode, boot from USB with Ctrl+U.

## What works

| Part | State |
|---|---|
| Screen, touch, rotation, detachable keyboard | works |
| Wi-Fi, Bluetooth | works |
| Speakers, headphones, microphone | works (`fix_audio.py`) |
| Rear camera (OV8856, 8 MP) | photos and 1080p video at 30 fps, autofocus |
| Front camera (OV02A10) | works |
| Video recording | MP4 H.264 (chip encoder) + AAC, from GNOME Snapshot |
| Video playback | mpv, decoded by the processor |

## Known problems

- **Chip video decoding shows green or broken pictures on screen** in GTK/GStreamer players.
  The kernel log shows `panfrost ... DATA_INVALID_FAULT`. Not solved; mpv is configured to avoid it.
- **Suspend from a USB stick:** light and deep sleep resumed with the charger feeding the USB
  hub. Unplugging the charger froze the system , so sleep stays disabled. I will retest after internal storage install.
- The chip's image converter (MDP3) failed every job in the camera boot.
- Not tested: internal-storage install, a restore on a freshly flashed stick, other CZ1 variants,
  external screen, stylus.

## Install

The scripts install prebuilt pieces from `bundle/bundle.tar.gz`. Download `bundle.tar.gz` from
the [latest release](https://github.com/OSRdesign/cz1-katsu-linux/releases/latest) into a `bundle/`
folder next to the scripts, or build it yourself: see [docs/BUILD.md](docs/BUILD.md). The binaries
fit only the kernel named above and have been tested on one device.

```
sudo ./setup.sh             # base fixes; runs camera-setup.sh if the bundle is there
sudo ./camera-boot.sh arm   # try the camera boot once; restart, press Ctrl+U
sudo ./camera-boot.sh keep  # make it the default (gives up automatic fallback)
sudo ./camera-boot.sh undo  # back to the normal boot
```

`setup.sh` switches the desktop to GNOME and disables sleep. Read it before running.

## Contents

| Path | What |
|---|---|
| `kernel/drivers/` | camera drivers (sensor interface, ISP pass 1, sensors, focus), udmabuf |
| `dts/` | camera device-tree additions for katsu |
| `patches/` | libcamera (ISP support, autofocus, 1080p hardware downscale, orientation), GStreamer V4L2 (hardware H.264), Snapshot (MP4) |
| `settings/` | udev, module, watchdog, focus tuning and mpv files |

## Credits

- [Tinnci/mt8183-isp50-port](https://github.com/Tinnci/mt8183-isp50-port): the MT8183 camera driver
  forward-port and device tree this is built on, derived from ChromeOS kernel drivers by MediaTek.
- [Jayden Milne's libcamera autofocus work](https://github.com/jaydens-tasty-slop/libcamera), and
  libcamera's software ISP (including code by Raspberry Pi Ltd).
- [velvet-os](https://github.com/velvet-os) by hexdump0815: the Debian images.

Related: for the Lenovo Duet (krane), [LiYulin-s/mt83isp](https://github.com/LiYulin-s/mt83isp) takes a
different approach using the ChromeOS image processing stack (not used or tested here).

## Licences

Each part keeps the licence of the project it modifies: kernel drivers and device tree GPL-2.0
(see `LICENSE` and file headers), libcamera patches LGPL-2.1-or-later (some files BSD-2-Clause),
GStreamer patch LGPL-2.1-or-later, Snapshot patch GPL-3.0-or-later. The other scripts are offered
under GPL-2.0.
