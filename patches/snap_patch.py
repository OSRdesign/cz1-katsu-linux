# GNOME Snapshot: record MP4 (H.264 by the MT8183 hardware encoder + AAC), like ChromeOS
def sub(path, old, new):
    t = open(path).read()
    assert t.count(old) == 1, (path, old)
    open(path, 'w').write(t.replace(old, new))

v = 'aperture/src/viewfinder.rs'
t = open(v).read()
a = t.index('        let caps = gst::Caps::builder("video/webm").build();')
b = t.index('        camerabin.set_property("video-profile", container_profile.build());')
new = '''        let caps = gst::Caps::builder("video/quicktime")
            .field("variant", "iso")
            .build();
        let mut container_profile = gst_pbutils::EncodingContainerProfile::builder(&caps)
            .name("MP4 audio/video")
            .description("MP4/H.264/AAC");

        let video_profile = gst_pbutils::EncodingVideoProfile::builder(
            &gst::Caps::builder("video/x-h264")
                .field("level", "4")
                .build(),
        )
        .restriction(&gst::Caps::builder("video/x-raw").field("format", "NV12").build())
        .variable_framerate(true)
        .build();
        container_profile = container_profile.add_profile(video_profile);

        if !self.disable_audio_recording() {
            let audio_profile = gst_pbutils::EncodingAudioProfile::builder(
                &gst::Caps::builder("audio/mpeg")
                    .field("mpegversion", 4i32)
                    .build(),
            )
            .build();
            container_profile = container_profile.add_profile(audio_profile);
        }

        let camerabin = self.imp().camerabin();
        if let Some(bin) = camerabin.dynamic_cast_ref::<gst::Bin>() {
            bin.connect_deep_element_added(|_, _, element| {
                if element.factory().is_some_and(|f| f.name() == "v4l2h264enc") {
                    let controls = gst::Structure::builder("controls")
                        .field("video_bitrate", 17_000_000i32)
                        .build();
                    element.set_property("extra-controls", controls);
                }
            });
        }
'''
open(v, 'w').write(t[:a] + new + t[b:])
sub('src/enums.rs', 'Self::Vp8Webm => "webm",', 'Self::Vp8Webm => "mp4",')
print('patched')
