# lets the hardware-shrunk "packed out" node work without media requests
import sys, os
d = sys.argv[1]
def sub(f, old, new):
    p = os.path.join(d, f); t = open(p, newline='').read()
    assert t.count(old) == 1, (f, old, t.count(old))
    open(p, 'w', newline='').write(t.replace(old, new))
sub('mtk_cam.h', '\tstruct mtk_cam_dev_buffer *internal_buf;\n',
    '\tstruct mtk_cam_dev_buffer *internal_buf;\n\tstruct mtk_cam_dev_buffer *internal_resize_buf;\n')
sub('mtk_cam.h', '\tstruct list_head list;\n\t/* Intenal part */\n',
    '\tstruct list_head list;\n\tbool claimed;\n\t/* Intenal part */\n')
# complete the shrunk buffer together with the full one
sub('mtk_cam.c', '\t\tvb2_buffer_done(vb, state);\n\t\treturn;\n\t}\n',
    '''		vb2_buffer_done(vb, state);

		buf = req->internal_resize_buf;
		if (buf) {
			node = &cam->vdev_nodes[buf->node_id];
			spin_lock_irqsave(&node->buf_list_lock, flags);
			list_del(&buf->list);
			spin_unlock_irqrestore(&node->buf_list_lock, flags);
			buf->vbb.sequence = req->frame_params.frame_seq_no;
			buf->vbb.vb2_buf.timestamp = req->timestamp;
			vb2_buffer_done(&buf->vbb.vb2_buf, state);
		}
		return;
	}
''')
sub('mtk_cam.c', '\tspin_lock_irqsave(&node->buf_list_lock, flags);\n\tlist_add_tail(&buf->list, &node->buf_list);\n',
    '\tspin_lock_irqsave(&node->buf_list_lock, flags);\n\tbuf->claimed = false;\n\tlist_add_tail(&buf->list, &node->buf_list);\n')
# hand one waiting shrunk buffer to each internal frame request
sub('mtk_cam.c', '''			spin_lock_irqsave(&cam->pending_job_lock, flags);
			list_add_tail(&req->list, &cam->pending_job_list);
''', '''			mtk_cam_claim_resize_buf(cam, req);

			spin_lock_irqsave(&cam->pending_job_lock, flags);
			list_add_tail(&req->list, &cam->pending_job_list);
''')
sub('mtk_cam.c', 'static void mtk_cam_vb2_buf_queue(struct vb2_buffer *vb)\n', '''static void mtk_cam_claim_resize_buf(struct mtk_cam_dev *cam,
				     struct mtk_cam_dev_request *req)
{
	struct mtk_cam_video_device *node =
		&cam->vdev_nodes[MTK_CAM_P1_PACKED_BIN_OUT];
	struct mtk_cam_dev_buffer *buf;
	unsigned long flags;

	if (!node->enabled)
		return;

	spin_lock_irqsave(&node->buf_list_lock, flags);
	list_for_each_entry(buf, &node->buf_list, list) {
		if (buf->claimed)
			continue;
		buf->claimed = true;
		req->internal_resize_buf = buf;
		req->frame_params.dma_bufs[buf->node_id].iova = buf->daddr;
		req->frame_params.dma_bufs[buf->node_id].scp_addr =
			buf->scp_addr;
		break;
	}
	spin_unlock_irqrestore(&node->buf_list_lock, flags);
}

static void mtk_cam_vb2_buf_queue(struct vb2_buffer *vb)
''')
# the shrunk node is an image, never send it down the statistics path
sub('mtk_cam.c', 'if (vb->vb2_queue->streaming)\n', 'if (vb->vb2_queue->streaming &&\n\t\t    node->id != MTK_CAM_P1_PACKED_BIN_OUT)\n')
sub('mtk_cam.c', 'if (!vq->uses_requests && node->id != MTK_CAM_P1_MAIN_STREAM_OUT)\n',
    'if (!vq->uses_requests && node->id != MTK_CAM_P1_MAIN_STREAM_OUT &&\n\t    node->id != MTK_CAM_P1_PACKED_BIN_OUT)\n')
print('patched')
