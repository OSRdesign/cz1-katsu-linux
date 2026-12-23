# gather everything needed to rebuild the camera and video setup into ~/cam/bundle.tar.gz
set -e
B=~/cam/bundle; rm -rf $B; mkdir -p $B/modules $B/debs $B/boot $B/etc $B/src
K=$(uname -r)
cp /lib/modules/$K/updates/cz1-camera/*.ko $B/modules/
cp ~/cam/kp/katsu-cam.dtb $B/boot/
for p in libcamera0.7 libcamera-ipa libcamera-tools libcamera-v4l2 gstreamer1.0-libcamera; do cp ~/cam/libcamera/${p}_0.7.1-1~bpo13+1_arm64.deb $B/debs/; done
cp ~/cam/snap/gnome-snapshot_48.0.1-1_arm64.deb $B/debs/
cp /usr/lib/aarch64-linux-gnu/gstreamer-1.0/libgstvideo4linux2.so $B/
# the exact sound/camera server packages in use, so a later backports change cannot break a restore
( cd $B/debs && apt-get download $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}=${Version}\n' '*pipewire*' 'libspa-0.2*' '*wireplumber*' | awk '$1=="ii" && $2 !~ /-dev=|-doc=|-dbgsym=/ {print $2}') >/dev/null )
for f in udev/rules.d/70-cz1-udmabuf.rules udev/rules.d/71-cz1-focus.rules modules-load.d/cz1-camera.conf modprobe.d/cz1-no-hwjpeg.conf systemd/system.conf.d/cz1-watchdog.conf; do mkdir -p $B/etc/$(dirname $f); cp /etc/$f $B/etc/$f; done
cp /usr/share/libcamera/ipa/simple/ov8856.yaml ~/.config/mpv/mpv.conf $B/
printf 'KERNEL=%s\nDTB_SHA=%s\n' $K $(sha256sum /boot/dtb-$K/mt8183-kukui-katsu-sku32.dtb | cut -d' ' -f1) > $B/versions
# libcamera changes against the pristine Debian source
rm -rf /tmp/pristine; dpkg-source -q -x ~/cam/libcamera/libcamera_0.7.1-1~bpo13+1.dsc /tmp/pristine >/dev/null 2>&1
( mkdir -p /tmp/d && cd /tmp/d && rm -f a b && ln -s /tmp/pristine a && ln -s $HOME/cam/libcamera/src b && diff -ruN -x debian -x .pc -x 'obj-*' -x '__pycache__' -x '*.orig' -x '*.pyc' -x '*.rej' a/ b/ > $B/src/libcamera-cz1.diff || true )
rm -rf /tmp/pristine /tmp/d
G=$(ls -d ~/cam/gst/gst-plugins-good1.0-*/); for f in gstv4l2object.c gstv4l2videoenc.c; do diff -u $G/sys/v4l2/$f.orig $G/sys/v4l2/$f >> $B/src/gst-v4l2-cz1.diff || true; done
S=~/cam/snap/gnome-snapshot-48.0.1; rm -rf /tmp/sp; dpkg-source -q -x ~/cam/snap/gnome-snapshot_48.0.1-1.dsc /tmp/sp >/dev/null 2>&1
for f in aperture/src/viewfinder.rs src/enums.rs; do diff -u --label a/$f --label b/$f /tmp/sp/$f $S/$f >> $B/src/snapshot-cz1.diff || true; done; rm -rf /tmp/sp
cp ~/cam/snap_patch.py ~/cam/gst_nm12.py ~/cam/rrzo_patch.py ~/cam/rrzo_lc.py ~/cam/orient.py $B/src/
tar -C ~/cam/build --exclude='*.o' --exclude='*.ko' --exclude='*.mod*' --exclude='.*.cmd' --exclude='.tmp*' --exclude='*.cmd' --exclude='cam.before-rrzo' --exclude='*.log' --exclude='Module.symvers' --exclude='modules.order' -czf $B/src/module-sources.tar.gz .
(cd $B && find . -type f ! -name SHA256 -exec sha256sum {} + > SHA256)
tar -C $B -czf ~/cam/bundle.tar.gz .
grep -c '^diff\|^+++' $B/src/libcamera-cz1.diff; grep '^+++' $B/src/libcamera-cz1.diff | cut -f1 | sed 's|+++ b/||' | tr '\n' ' '; echo; wc -l $B/src/*.diff | head -4; ls -lh ~/cam/bundle.tar.gz | awk '{print $5}'; tar -tzf $B/src/module-sources.tar.gz | grep -c '\.[ch]$'
grep -c "^+" $B/src/snapshot-cz1.diff; tar -tzf $B/src/module-sources.tar.gz | grep -E "\.[ch]$" | tr "\n" " "; echo
