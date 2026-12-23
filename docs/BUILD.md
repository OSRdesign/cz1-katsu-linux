# Building the bundle

These are the steps used on the tablet itself. They have **not** been replayed from scratch as
one sequence, so expect to adjust them. `tools/make-bundle.sh` then collects the results; it
expects the folder layout below under `~/cam`.

Needed: a few GB free, and 4 GB of temporary swap (on btrfs:
`btrfs filesystem mkswapfile --size 4g /var/cz1-swap; swapon /var/cz1-swap`).

## 1. Kernel modules (`~/cam/build`)

Kernel source matching the running kernel (6.18.34, with the image's config). Copy
`kernel/drivers/*` to `~/cam/build/` and build each folder out of tree:

```
make -C <kernel-source> M=$PWD LOCALVERSION=+ KBUILD_MODPOST_WARN=1 modules
```

The ISP module also needs `CONFIG_VIDEO_MEDIATEK_ISP_PASS1=m`; without it make builds nothing
and says nothing. Install the `.ko` files in `/lib/modules/$(uname -r)/updates/cz1-camera/`.

## 2. Device tree (`~/cam/kp/katsu-cam.dtb`)

`dts/make_dtsi.py` turns Tinnci's krane camera patch into `cz1-camera.dtsi` (the result is
included). Decompile the image's `mt8183-kukui-katsu-sku32.dtb`, append the `.dtsi`,
preprocess and recompile with `dtc`. The camisp node's `iommus` must list both the IMGO and
RRZO ports, or the tablet freezes when the downscaler starts.

## 3. libcamera (`~/cam/libcamera`)

Debian source `0.7.1-1~bpo13+1` from trixie-backports:

```
apt-get source libcamera=0.7.1-1~bpo13+1        # then rename the folder to src
cd src && patch -p1 < .../patches/libcamera-cz1.diff
DEB_BUILD_OPTIONS="nocheck nodoc parallel=2" DEB_BUILD_PROFILES="nocheck nodoc" dpkg-buildpackage -b -uc -us
```

(`rrzo_lc.py` and `orient.py` are already part of the diff; they are kept as readable history.)
Do not build with `parallel=6`: it locked up the tablet.

## 4. GStreamer V4L2 plugin (`~/cam/gst`)

`apt-get source gst-plugins-good1.0`, apply `patches/gst-v4l2-cz1.diff` in `sys/v4l2`
(or run `gst_nm12.py` from the source root), then:

```
meson setup bcz1 -Dauto_features=disabled -Dv4l2=enabled -Dv4l2-gudev=enabled --buildtype=release
ninja -C bcz1
```

Without this patch `v4l2h264enc` crashes on the first frame.

## 5. GNOME Snapshot (`~/cam/snap`)

`apt-get source gnome-snapshot`, run `patches/snap_patch.py` in the source folder (or apply
`snapshot-cz1.diff`), then build with `CARGO_PROFILE_RELEASE_DEBUG=0` and the temporary swap,
or the compiler runs out of memory. Install needs `--allow-downgrades`.
