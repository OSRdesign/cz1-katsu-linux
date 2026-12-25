# CZ1: make GNOME's video player (Showtime) send frames through the chip's converter (MDP3).
# Needs ChromeOS's scp.img; without it the converter only returns blank pictures. Run as root.
# Undo: video-decode-setup.sh undo. A showtime package upgrade removes the patch: run it again.
import os, shutil
P = '/usr/lib/python3/dist-packages/showtime/play.py'
# our own patched copy is replaced from the saved original; a file from a package upgrade is kept
if 'CZ1' in open(P).read():
    shutil.copy(P + '.cz1-orig', P)
else:
    shutil.copy(P, P + '.cz1-orig')
t = open(P).read()
a = '    pipeline = play.get_pipeline()\n'
assert t.count(a) == 1 and 'CZ1' not in t
t = t.replace(a, a + '''
    # CZ1: chip-decoded frames are tiled; the MDP converter makes plain NV12 of them
    if Gst.ElementFactory.find("v4l2convert"):
        cz1_bin = Gst.parse_bin_from_description(
            "v4l2convert name=cz1conv capture-io-mode=dmabuf ! capsfilter "
            "caps=video/x-raw(memory:DMABuf),format=DMA_DRM,drm-format=NV12", True
        )
        cz1_conv = cz1_bin.get_by_name("cz1conv")

        def cz1_on_element(_pipeline: Any, _bin: Any, element: Gst.Element) -> None:
            factory = element.get_factory()
            klass = factory.get_metadata("klass") if factory else ""
            if "Decoder" in klass and "Video" in klass:
                # frames from the chip can be passed on without a copy, others cannot
                chip = factory.get_name().startswith("v4l2sl")
                Gst.util_set_object_arg(
                    cz1_conv, "output-io-mode", "dmabuf-import" if chip else "auto"
                )

        pipeline.connect("deep-element-added", cz1_on_element)
        pipeline.props.video_filter = cz1_bin
''')
open(P, 'w').write(t)
print('patched')
