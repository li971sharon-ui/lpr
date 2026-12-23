"""Isolate PyAV from the separate FFmpeg libraries bundled with OpenCV on macOS."""
import sys
import json
import av
from pathlib import Path
import numpy as np


def check_size(w,h):
    if min(w,h)<1 or w*h>36_000_000:
        raise ValueError('Unsupported dimensions. Use at most 36 megapixels per frame.')


def frames(path,info):
    try:
        with path.open('rb') as f, av.open(f,options={'protocol_whitelist':'none'}) as container:
            video = next((v for v in container.streams.video if not v.disposition & av.stream.Disposition.attached_pic),None)
            if video is None:
                raise ValueError('No video stream found.')
            check_size(video.codec_context.width, video.codec_context.height)
            info.update(estimate=video.frames,codec=video.codec_context.name)
            untimed = container.format.name in ('h264','hevc','m4v','mjpeg','mpegvideo','vvc','av1')
            base = None
            for packet in container.demux(video):
                try:
                    frames = packet.decode()
                except av.error.InvalidDataError:
                    info['damaged'] = info.get('damaged',0)+1
                    continue
                for frame in frames:
                    check_size(frame.width,frame.height)
                    t = None
                    if frame.pts is not None and not untimed:
                        if base is None:
                            base = frame.time
                        t = round(frame.time-base,6)
                    if frame.is_corrupt:
                        info['damaged'] = info.get('damaged',0)+1
                    img = frame.to_ndarray(format='bgr24')
                    if frame.rotation:
                        img = np.ascontiguousarray(np.rot90(img, round(frame.rotation/90)))
                    yield img,t
    except av.error.FFmpegError as exc:
        raise ValueError('Video decoding failed. Check the codec or export a playable copy.') from exc


def emit(header):
    sys.stdout.buffer.write(json.dumps(header).encode()+b'\n')


if __name__=='__main__':
    info={}
    try:
        for image,time in frames(Path(sys.argv[1]),info):
            emit(dict(meta=info,shape=image.shape,time=time))
            sys.stdout.buffer.write(np.ascontiguousarray(image).data)
        emit(dict(meta=info))
    except ValueError as exc:
        emit(dict(error=str(exc)))
