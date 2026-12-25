# gst-plugins-good v4l2: keep each plane at the start of its own memory block (MediaTek NM12)
p = 'sys/v4l2/gstv4l2object.c'; t = open(p).read()
old = '''      GST_WARNING_OBJECT (v4l2object->dbg_obj, "Failed to align video info");
    }
  }
'''
new = old + '''
  /* CZ1: align_full() above places the planes as if they shared one memory.
   * With one memory per plane they start at the sum of the driver's sizes. */
  if (V4L2_TYPE_IS_MULTIPLANAR (v4l2object->type)
      && !GST_VIDEO_FORMAT_INFO_IS_TILED (finfo)
      && v4l2object->n_v4l2_planes > 1
      && v4l2object->n_v4l2_planes == finfo->n_planes
      && align->padding_top == 0 && align->padding_left == 0) {
    gsize off = 0;

    for (i = 0; i < v4l2object->n_v4l2_planes; i++) {
      info->vinfo.offset[i] = off;
      v4l2object->plane_size[i] = format->fmt.pix_mp.plane_fmt[i].sizeimage;
      off += format->fmt.pix_mp.plane_fmt[i].sizeimage;
    }
    info->vinfo.size = off;
  }
'''
assert t.count(old) == 1
# encoder input: the driver pads and crops by itself, so do not restrict heights to 16
old2 = "    step_h = MAX (size.stepwise.step_height, 1);\n"
assert t.count(old2) == 1
t = t.replace(old2, old2 + "    if (V4L2_TYPE_IS_OUTPUT (v4l2object->type))\n      step_h = MIN (step_h, 2);\n")
open(p, 'w').write(t.replace(old, new)); print('patched')

# the MediaTek encoder emits one P slice before the first IDR; drop it
p = 'sys/v4l2/gstv4l2videoenc.c'; t = open(p).read()
old = "    frame->output_buffer = buffer;\n    buffer = NULL;\n    ret = gst_video_encoder_finish_frame (encoder, frame);\n"
assert t.count(old) == 1
new = """    /* CZ1: H.264 only. Before the first IDR the encoder sends SPS/PPS alone
     * and one stray slice. Written out, the SPS/PPS become a sample without a
     * picture, which Chromium refuses: keep them and put them on the IDR. */
    if (!g_object_get_data (G_OBJECT (encoder), "cz1-idr")) {
      guint8 h[5] = { 0, };
      gsize n = gst_buffer_extract (buffer, 0, h, sizeof (h));
      if (n == 5 && h[0] == 0 && h[1] == 0 && h[2] == 0 && h[3] == 1) {
        if ((h[4] & 0x1f) == 7 && gst_buffer_get_size (buffer) < 128) {
          gpointer d; gsize len;
          gst_buffer_extract_dup (buffer, 0, gst_buffer_get_size (buffer), &d, &len);
          g_object_set_data_full (G_OBJECT (encoder), "cz1-sps",
              g_bytes_new_take (d, len), (GDestroyNotify) g_bytes_unref);
          gst_clear_buffer (&buffer);
        } else if ((h[4] & 0x1f) == 5) {
          GBytes *sps = g_object_get_data (G_OBJECT (encoder), "cz1-sps");
          if (sps) {
            gsize len, size = gst_buffer_get_size (buffer);
            gconstpointer d = g_bytes_get_data (sps, &len);
            GstBuffer *out = gst_buffer_new_allocate (NULL, len + size, NULL);
            GstMapInfo map;
            gst_buffer_copy_into (out, buffer,
                GST_BUFFER_COPY_FLAGS | GST_BUFFER_COPY_TIMESTAMPS, 0, -1);
            gst_buffer_map (out, &map, GST_MAP_WRITE);
            memcpy (map.data, d, len);
            gst_buffer_extract (buffer, 0, map.data + len, size);
            gst_buffer_unmap (out, &map);
            gst_buffer_unref (buffer);
            buffer = out;
          }
          g_object_set_data (G_OBJECT (encoder), "cz1-idr", GINT_TO_POINTER (1));
        } else if ((h[4] & 0x1f) == 1) {
          gst_clear_buffer (&buffer);
        }
      }
    }
""" + old
open(p, 'w').write(t.replace(old, new)); print('patched-idr')

# bigger bitstream buffers for the encoder (1 MB default at 1080p)
p = 'sys/v4l2/gstv4l2object.c'; t = open(p).read()
old = "  sizeimage = max_width * max_height * pixel_bitdepth / 8 / 2;\n"
assert t.count(old) == 1
open(p, 'w').write(t.replace(old, "  sizeimage = max_width * max_height * pixel_bitdepth / 8 * 3 / 2; /* CZ1 */\n")); print('patched-buf')

# a restarted encoder starts over
t = open(p).read() if p.endswith('videoenc.c') else open('sys/v4l2/gstv4l2videoenc.c').read()
p = 'sys/v4l2/gstv4l2videoenc.c'
i = t.index('\ngst_v4l2_video_enc_start ('); j = t.index('{\n', i) + 2
t = t[:j] + '  g_object_set_data (G_OBJECT (encoder), "cz1-idr", NULL);\n  g_object_set_data (G_OBJECT (encoder), "cz1-sps", NULL);\n' + t[j:]
open(p, 'w').write(t); print('patched-restart')
