# Debian on the ASUS Chromebook Detachable CZ1 (google-katsu), cameras included

The CZ1 stopped getting ChromeOS updates. This is what it took to run Debian 13 on one and get
its hardware working, so that other owners can keep theirs out of the bin.

**Read this first**

- Developed and tested on **one device** (`katsu`, sku32), first from a USB stick, now
  from its internal storage.
- Written **with an AI assistant** (Claude), tested by me. Treat it as
  a hobby project, not reviewed upstream code. Some projects refuse AI-assisted contributions:
  do not submit these patches to postmarketOS/Nura or libcamera.
- It modifies kernel boot partitions on the disk it runs from. The optional internal install
  **erases ChromeOS** and everything on the internal storage. Have a ChromeOS recovery stick
  before you start. No warranty.

## Base system

[velvet-os](https://github.com/velvet-os/imagebuilder) `chromebook_kukui` Debian trixie image
(260610), kernel `6.18.34-stb-cbm+`. Developer mode. At the firmware warning screen: Ctrl+U boots USB, Ctrl+D the internal storage.

## What works

| Part | State |
|---|---|
| Screen, touch, rotation, detachable keyboard | works (`touch-setup.sh`) |
| ChromeOS top-row keys | works (`keyboard-setup.sh`) |
| Suspend (internal storage) | works: deep sleep, roughly 1% battery per hour in a short test |
| Wi-Fi, Bluetooth | works |
| Speakers, headphones, microphone | works (`fix_audio.py`) |
| Rear camera (OV8856, 8 MP) | photos and 1080p video at 30 fps, autofocus |
| Front camera (OV02A10) | works |
| Video recording | MP4 H.264 (chip encoder) + AAC, from GNOME Snapshot |
| Video playback | mpv, decoded by the processor; Video Player with the chip, after the step below |

## Known problems

- **Chip video decoding shows green or broken pictures** in GTK/GStreamer players with a fresh
  install. See "Chip video decoding" below. Browsers, mpv and VLC still decode on the processor.
- **Touchscreen** sometimes fails to start. `touch-setup.sh` adds a service that probes it
  again; it delays startup by about 13 seconds.
- **YouTube** videos in the browser sometimes stop within the first minute. Cause not found.
- **Suspend from a USB stick:** light and deep sleep resumed with the charger feeding the USB
  hub. Unplugging the charger froze the system, so sleep stays disabled on a stick. Retested after the
  internal storage install: sleep works there.
- The chip's image converter (MDP3) returns blank pictures with linux-firmware's SCP firmware.
- Not tested: a restore on a freshly flashed stick, other CZ1 variants, external screen, stylus.

## Chip video decoding (optional)

The MT8183 decoder writes tiled frames that the converter (MDP3) turns into ordinary ones. With
linux-firmware's `mediatek/mt8183/scp.img` (v2.0.13324) every converter job fails with
`VPU MDP failure:-22` and the output is blank. With the firmware ChromeOS ships (v2.0.2798) the same
kernel driver works. You need your own ChromeOS recovery stick or unpacked recovery image for this
tablet; the file is not part of this repository.

```
sudo ./video-decode-setup.sh            # recovery stick plugged in (or give the .bin image)
sudo ./video-decode-setup.sh undo       # back to the original
```

It puts the firmware in `/lib/firmware/updates/` (the original stays), and patches GNOME's Video
Player (Showtime) to send frames through the converter. Restart afterwards.

On one tablet, H.264 decoded and converted this way was identical to processor decoding, and
suspend, recording and both cameras still worked. In Video Player the processor load is about the
same as before (36% against 39% of one core at 1080p): what you gain is a clean picture. The same
processor runs video encoding and decoding, so use `undo` if something misbehaves. A Showtime
package update removes the patch: run the script again. Run from a plugged-in stick; reading an image file is untested.

## Recordings made with release v0.1

Videos recorded with the v0.1 bundle play in mpv and VLC but not in Chromium: the file starts with
a sample that holds no picture. Release v0.2 fixes new recordings. An old one can be repaired
without re-encoding (keep the original until you have played the new file):

```
ffmpeg -i old.mp4 -c copy fixed.mp4
```

## Install

On a freshly flashed velvet-os stick, with Wi-Fi connected, one command does the whole setup:

```
curl -fsSLO https://raw.githubusercontent.com/OSRdesign/cz1-katsu-linux/main/install.sh
sudo bash install.sh check   # looks only, changes nothing
sudo bash install.sh
```

It checks the model and kernel, downloads the camera bundle and verifies its checksum, asks for
your keyboard layout, then runs the scripts below. The full run has **not yet been tested on a
fresh image**.

### Step by step

The scripts install prebuilt pieces from `bundle/bundle.tar.gz`. Download `bundle.tar.gz` from
the [latest release](https://github.com/OSRdesign/cz1-katsu-linux/releases/latest) into a `bundle/`
folder next to the scripts, or build it yourself: see [docs/BUILD.md](docs/BUILD.md). The binaries
fit only the kernel named above and have been tested on one device.

```
sudo ./setup.sh             # base fixes; runs camera-setup.sh if the bundle is there
sudo ./camera-boot.sh arm   # try the camera boot once; restart, press Ctrl+U (stick) or Ctrl+D
sudo ./camera-boot.sh keep  # make it the default (gives up automatic fallback)
sudo ./camera-boot.sh undo  # back to the normal boot
```

`setup.sh` switches the desktop to GNOME, and disables sleep when run from a USB stick. Read it
before running.

### Keyboard (optional)

```
sudo ./keyboard-setup.sh
```

Gives the top row its ChromeOS functions (Search + top row for F1-F10). It also sets **French
AZERTY** with US QWERTY as second layout (Search+Space switches); for others, run for example
`sudo LAYOUTS=de,us ./keyboard-setup.sh`.

### Internal storage (optional, erases ChromeOS)

Set up and check everything on the stick first, cameras included (the installer expects them).
With the charger connected:

```
sudo ./internal/internal-install.sh                  # checks only, changes nothing
sudo ./internal/internal-install.sh I-ACCEPT-ERASE   # ERASES the internal storage and copies the system
```

Shut down, remove the stick, start with Ctrl+D, then run `sudo ./internal/post-install.sh`
(swap file, sleep on) and arm the camera boot again.

## Contents

| Path | What |
|---|---|
| `kernel/drivers/` | camera drivers (sensor interface, ISP pass 1, sensors, focus), udmabuf |
| `dts/` | camera device-tree additions for katsu |
| `patches/` | libcamera (ISP support, autofocus, 1080p hardware downscale, orientation), GStreamer V4L2 (hardware H.264), Snapshot (MP4) |
| `settings/` | udev, module, watchdog, focus tuning and mpv files |
| `touch-setup.sh`, `cz1-touch-fix*` | touchscreen startup fix |
| `keyboard-setup.sh`, `keyboard/` | layouts and top-row keys |
| `internal/` | install to internal storage |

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
