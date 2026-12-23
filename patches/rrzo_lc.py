#!/usr/bin/env python3
# libcamera: use the MT8183 hardware downscaler ("packed out", RRZO) for large
# sensor modes when every output is small enough. usage: rrzo_lc.py <libcamera src>
import os, sys

path = os.path.join(sys.argv[1], 'src/libcamera/pipeline/simple/simple.cpp')
text = open(path).read()


def sub(old, new, count=1):
    global text
    assert text.count(old) == count, (old, text.count(old))
    text = text.replace(old, new)


sub('#include <libcamera/base/log.h>\n', '''#include <libcamera/base/log.h>
#ifdef __ARM_NEON
#include <arm_neon.h>
#endif
''')
sub('#include <libcamera/control_ids.h>\n', '#include <libcamera/control_ids.h>\n#include <libcamera/formats.h>\n')
sub('#include "libcamera/internal/delayed_controls.h"\n', '''#include "libcamera/internal/delayed_controls.h"
#include "libcamera/internal/dma_buf_allocator.h"
#include "libcamera/internal/framebuffer.h"
#include "libcamera/internal/mapped_framebuffer.h"
''')

# ---------------------------------------------------------------- state
sub('class SimpleCameraData : public Camera::Private\n{\n', '''/*
 * The downscaler hands out "Full-G" frames: for every two pixels, even lines
 * hold B G G and odd lines G R G. Keeping two of the three bytes gives a normal
 * BGGR frame that the software ISP already understands. The raw full size
 * stream has to run alongside, its buffers are captured and thrown away.
 */
struct Rrzo {
	static constexpr unsigned int kWidth = 1924;
	static constexpr unsigned int kHeight = 1444;
	static constexpr unsigned int kStride = 1984;
	static constexpr unsigned int kBuffers = 8;

	std::unique_ptr<V4L2VideoDevice> video;
	unsigned int packedStride = 0;

	std::vector<std::unique_ptr<FrameBuffer>> packed;
	std::vector<std::unique_ptr<FrameBuffer>> bayer;
	std::vector<std::unique_ptr<MappedFrameBuffer>> packedMaps;
	std::vector<std::unique_ptr<MappedFrameBuffer>> bayerMaps;

	/* Full size buffers waiting to be queued again, and how many are due. */
	std::queue<FrameBuffer *> idleMain;
	unsigned int owed = 0;

	static int index(const std::vector<std::unique_ptr<FrameBuffer>> &list,
			 const FrameBuffer *buffer)
	{
		for (unsigned int i = 0; i < list.size(); i++)
			if (list[i].get() == buffer)
				return i;
		return -1;
	}

	void unpack(unsigned int i, std::vector<uint8_t> &line) const
	{
		const uint8_t *in = packedMaps[i]->planes()[0].data();
		uint8_t *out = bayerMaps[i]->planes()[0].data();

		line.resize(packedStride);
		for (unsigned int y = 0; y < kHeight; y++) {
			/* The capture buffer is uncached: copy each line once. */
			memcpy(line.data(), in + y * packedStride, packedStride);

			const uint8_t *src = line.data();
			uint8_t *dst = out + y * kStride;
			const unsigned int second = (y & 1) ? 1 : 2;
			unsigned int x = 0;
#ifdef __ARM_NEON
			for (; x + 32 <= kWidth; x += 32, src += 48, dst += 32) {
				const uint8x16x3_t v = vld3q_u8(src);
				const uint8x16x2_t o = { { v.val[0], v.val[second] } };
				vst2q_u8(dst, o);
			}
#endif
			for (; x < kWidth; x += 2, src += 3, dst += 2) {
				dst[0] = src[0];
				dst[1] = src[second];
			}
		}
	}
};

class SimpleCameraData : public Camera::Private
{
''')
sub('\tvoid imageBufferReady(FrameBuffer *buffer);\n', '''	void imageBufferReady(FrameBuffer *buffer);
	void rrzoBufferReady(FrameBuffer *buffer);
	void requeueCapture(FrameBuffer *buffer);
	int rrzoLink(bool enable);
	int rrzoStart();
	void rrzoStop();
''')
sub('\tstd::queue<RequestOutputs> conversionQueue_;\n\tbool useConversion_;\n', '''	std::queue<RequestOutputs> conversionQueue_;
	bool useConversion_;

	std::unique_ptr<Rrzo> rrzo_;
	bool useRrzo_ = false;
	std::unique_ptr<DmaBufAllocator> rrzoAllocator_;
	std::vector<uint8_t> rrzoLine_;
''')

# ---------------------------------------------------------------- buffer flow
sub('''void SimpleCameraData::imageBufferReady(FrameBuffer *buffer)
{
	SimplePipelineHandler *pipe = SimpleCameraData::pipe();
''', '''int SimpleCameraData::rrzoLink(bool enable)
{
	MediaEntity *entity = entities_.back().entity;
	if (entity->name() != "mtk-cam-p1 main stream")
		return -ENODEV;

	MediaLink *link = entity->device()->link("mtk-cam-p1", 2,
						  "mtk-cam-p1 packed out", 0);
	if (!link)
		return -ENODEV;

	return link->setEnabled(enable);
}

int SimpleCameraData::rrzoStart()
{
	auto rrzo = std::make_unique<Rrzo>();
	int ret = rrzoLink(true);
	if (ret < 0)
		return ret;

	MediaEntity *entity =
		entities_.back().entity->device()->getEntityByName("mtk-cam-p1 packed out");
	rrzo->video = std::make_unique<V4L2VideoDevice>(entity);
	ret = rrzo->video->open();
	if (ret < 0)
		return ret;

	V4L2DeviceFormat format;
	format.fourcc = V4L2PixelFormat(v4l2_fourcc('M', 'F', 'B', '8'));
	format.size = Size(Rrzo::kWidth, Rrzo::kHeight);
	format.planesCount = 1;
	ret = rrzo->video->setFormat(&format);
	if (ret < 0)
		return ret;
	if (format.size != Size(Rrzo::kWidth, Rrzo::kHeight) ||
	    format.planes[0].bpl < Rrzo::kWidth * 3 / 2) {
		LOG(SimplePipeline, Error) << "Downscaler refused the format";
		return -EINVAL;
	}
	rrzo->packedStride = format.planes[0].bpl;

	ret = rrzo->video->allocateBuffers(Rrzo::kBuffers, &rrzo->packed);
	if (ret < 0)
		return ret;

	if (!rrzoAllocator_)
		rrzoAllocator_ = std::make_unique<DmaBufAllocator>(
			DmaBufAllocator::DmaBufAllocatorFlag::CmaHeap |
			DmaBufAllocator::DmaBufAllocatorFlag::SystemHeap |
			DmaBufAllocator::DmaBufAllocatorFlag::UDmaBuf);
	/* Whole pages, as udmabuf requires. */
	const unsigned int size = (Rrzo::kStride * Rrzo::kHeight + 4095) & ~4095U;
	if (rrzoAllocator_->exportBuffers(Rrzo::kBuffers, { size }, &rrzo->bayer) < 0)
		return -ENOMEM;

	for (unsigned int i = 0; i < Rrzo::kBuffers; i++) {
		rrzo->packedMaps.push_back(std::make_unique<MappedFrameBuffer>(
			rrzo->packed[i].get(), MappedFrameBuffer::MapFlag::Read));
		rrzo->bayerMaps.push_back(std::make_unique<MappedFrameBuffer>(
			rrzo->bayer[i].get(), MappedFrameBuffer::MapFlag::ReadWrite));
		if (!rrzo->packedMaps[i]->isValid() || !rrzo->bayerMaps[i]->isValid())
			return -ENOMEM;
	}

	rrzo->video->bufferReady.connect(this, &SimpleCameraData::rrzoBufferReady);
	rrzo_ = std::move(rrzo);

	ret = rrzo_->video->streamOn();
	if (ret < 0)
		return ret;

	/* The driver pairs each full size buffer with a waiting small one. */
	for (std::unique_ptr<FrameBuffer> &buffer : rrzo_->packed)
		rrzo_->video->queueBuffer(buffer.get());

	LOG(SimplePipeline, Info) << "Using the hardware downscaler";
	return 0;
}

void SimpleCameraData::rrzoStop()
{
	if (rrzo_) {
		rrzo_->video->streamOff();
		rrzo_->video->bufferReady.disconnect(this, &SimpleCameraData::rrzoBufferReady);
		rrzo_->packedMaps.clear();
		rrzo_->video->releaseBuffers();
		rrzo_.reset();
	}

	if (useRrzo_)
		rrzoLink(false);
}

void SimpleCameraData::requeueCapture(FrameBuffer *buffer)
{
	if (!rrzo_) {
		video_->queueBuffer(buffer);
		return;
	}

	int i = Rrzo::index(rrzo_->bayer, buffer);
	if (i < 0)
		return;

	/* Small buffer first, so that the driver has one to pair with. */
	rrzo_->video->queueBuffer(rrzo_->packed[i].get());
	if (rrzo_->idleMain.empty()) {
		rrzo_->owed++;
	} else {
		video_->queueBuffer(rrzo_->idleMain.front());
		rrzo_->idleMain.pop();
	}
}

void SimpleCameraData::rrzoBufferReady(FrameBuffer *buffer)
{
	if (!rrzo_ || buffer->metadata().status == FrameMetadata::FrameCancelled)
		return;

	int i = Rrzo::index(rrzo_->packed, buffer);
	if (i < 0)
		return;

	FrameBuffer *bayer = rrzo_->bayer[i].get();
	FrameMetadata &metadata = bayer->_d()->metadata();
	metadata.status = buffer->metadata().status;
	metadata.sequence = buffer->metadata().sequence;
	metadata.timestamp = buffer->metadata().timestamp;
	metadata.planes()[0].bytesused = Rrzo::kStride * Rrzo::kHeight;

	if (metadata.status == FrameMetadata::FrameSuccess &&
	    !conversionQueue_.empty())
		rrzo_->unpack(i, rrzoLine_);

	imageBufferReady(bayer);
}

void SimpleCameraData::imageBufferReady(FrameBuffer *buffer)
{
	SimplePipelineHandler *pipe = SimpleCameraData::pipe();

	/* Full size frames only keep the downscaler running. */
	if (rrzo_ && Rrzo::index(rrzo_->bayer, buffer) < 0) {
		if (buffer->metadata().status == FrameMetadata::FrameCancelled)
			return;
		if (rrzo_->owed) {
			rrzo_->owed--;
			video_->queueBuffer(buffer);
		} else {
			rrzo_->idleMain.push(buffer);
		}
		return;
	}
''')
sub('''		if (buffer->metadata().status != FrameMetadata::FrameCancelled)
			video_->queueBuffer(buffer);
''', '''		if (buffer->metadata().status != FrameMetadata::FrameCancelled)
			requeueCapture(buffer);
''')
sub('''			if (!rawStream_)
				video_->queueBuffer(buffer);
''', '''			if (!rawStream_)
				requeueCapture(buffer);
''')
sub('''		/* Queue the input buffer back for capture. */
		video_->queueBuffer(buffer);
''', '''		/* Queue the input buffer back for capture. */
		requeueCapture(buffer);
''')

# ---------------------------------------------------------------- configure
sub('''	StreamConfiguration inputCfg;
	inputCfg.pixelFormat = videoFormat.toPixelFormat();
	inputCfg.size = pipeConfig->captureSize;
	inputCfg.stride = captureFormat.planes[0].bpl;
	inputCfg.bufferCount = kNumInternalBuffers;
''', '''	StreamConfiguration inputCfg;
	inputCfg.pixelFormat = videoFormat.toPixelFormat();
	inputCfg.size = pipeConfig->captureSize;
	inputCfg.stride = captureFormat.planes[0].bpl;
	inputCfg.bufferCount = kNumInternalBuffers;

	bool small = true;
	for (const StreamConfiguration &cfg : outputCfgs)
		small = small && cfg.size.width <= Rrzo::kWidth - 4 &&
			cfg.size.height <= Rrzo::kHeight;

	if (data->swIsp_ && !data->rawStream_ && small &&
	    !utils::secure_getenv("LIBCAMERA_SIMPLE_NO_RRZO") &&
	    pipeConfig->captureSize.width > Rrzo::kWidth &&
	    inputCfg.pixelFormat == formats::SBGGR8 &&
	    data->rrzoLink(false) == 0) {
		data->useRrzo_ = true;
		inputCfg.size = Size(Rrzo::kWidth, Rrzo::kHeight);
		inputCfg.stride = Rrzo::kStride;
		inputCfg.bufferCount = Rrzo::kBuffers;
	}
''')
# an enabled downscaler link stalls plain captures, so always reset it first
sub('''	ret = data->setupLinks();
	if (ret < 0)
		return ret;

	const SimpleCameraData::Configuration *pipeConfig''', '''	ret = data->setupLinks();
	if (ret < 0)
		return ret;

	data->useRrzo_ = false;
	data->rrzoLink(false);

	const SimpleCameraData::Configuration *pipeConfig''')

# ---------------------------------------------------------------- start / stop
sub('''	ret = video->streamOn();
	if (ret < 0) {
		stop(camera);
		return ret;
	}
''', '''	if (data->useRrzo_) {
		ret = data->rrzoStart();
		if (ret < 0) {
			stop(camera);
			return ret;
		}
	}

	ret = video->streamOn();
	if (ret < 0) {
		stop(camera);
		return ret;
	}
''')
sub('''	video->streamOff();
	video->releaseBuffers();
''', '''	video->streamOff();
	data->rrzoStop();
	video->releaseBuffers();
''')

open(path, 'w').write(text)
print('patched', path)
