"""Content-based still and video decoding. Only pass the uploaded descriptor to FFmpeg."""
import sys
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()
PIXELS = 36_000_000
Image.MAX_IMAGE_PIXELS = PIXELS
RAW = set('dng nef nrw crw cr2 cr3 raf arw sr2 srf orf rw2 pef iiq 3fr erf raw kdc mrw dcr mef mos rwl x3f fff jxl'.split())
FORMATS = 'JPEG PNG WEBP TIFF BMP GIF AVIF HEIF JPEG2000 PPM PCX TGA ICO DDS SGI PSD QOI MPO DIB XBM XPM ICNS SUN MSP'.split()
def check_size(w,h):
    if min(w,h)<1 or w*h>PIXELS:
        raise ValueError('Unsupported dimensions. Use at most 36 megapixels per frame.')


def still(path,i):
    # A camera RAW can contain a small TIFF thumbnail. Prefer the native RAW converter.
    if path.suffix[1:] in RAW and shutil.which('sips'):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/'photo.png'
            subprocess.run(['sips','-s','format','png',str(path),'--out',str(dest)],
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=45)
            if dest.exists():
                img,_,_,_ = still(dest,0)
                return img,0,1,'Camera image · macOS conversion'
    with Image.open(path,formats=FORMATS) as im:
        check_size(*im.size)
        name = im.format
        n = getattr(im,'n_frames',1)
        animated = name in ('GIF','PNG','WEBP','AVIF') and n>1
        if animated:
            raise AnimatedImage
        oriented = ImageOps.exif_transpose(im)
        policy = f'{name} still' + (' · first image only' if n>1 else '')
        return cv2.cvtColor(np.asarray(oriented.convert('RGB')),cv2.COLOR_RGB2BGR),0,1,policy


class AnimatedImage(Exception):
    pass


def stream(path, info):
    """Decode in presentation order. No seeking, frame thinning or assumed FPS."""
    if info.get('animation'):
        with Image.open(path,formats=FORMATS) as im:
            info.update(estimate=im.n_frames,codec=im.format)
            time = 0.
            for i in range(im.n_frames):
                im.seek(i)
                img = ImageOps.exif_transpose(im).convert('RGB')
                yield cv2.cvtColor(np.asarray(img),cv2.COLOR_RGB2BGR), time
                delay = im.info.get('duration')
                time = time + delay/1000 if delay and time is not None else None
        return
    child = Path(__file__).with_name('decode_video.py')
    with subprocess.Popen([sys.executable, str(child), str(path)],stdout=subprocess.PIPE) as decoder:
        try:
            while True:
                header = decoder.stdout.readline()
                if not header:
                    raise ValueError('Video decoder exited unexpectedly.')
                record = json.loads(header)
                if 'error' in record:
                    raise ValueError(record['error'])
                info.update(record['meta'])
                if 'shape' not in record:
                    break
                h,w,c = record['shape']
                check_size(w,h)
                data=decoder.stdout.read(h*w*c)
                if len(data)!=h*w*c:
                    raise ValueError('Truncated video frame.')
                yield np.frombuffer(data,np.uint8).reshape(h,w,c),record['time']
        finally:
            if decoder.poll() is None:
                decoder.terminate()


def source(path,i,job):
    try:
        return still(path,i)
    except Image.DecompressionBombError:
        raise ValueError('Image exceeds the 36 megapixel limit.') from None
    except (OSError,KeyError,SyntaxError,AnimatedImage) as exc:
        info = job['video'] = dict(animation=isinstance(exc,AnimatedImage))
        frames = stream(path,info)
        try:
            img,t = next(frames)
        except StopIteration:
            raise ValueError('No decodable video frames.') from None
        finally:
            frames.close()
        return img,t,1,f"{info['codec']} · enhancement preview · every frame will be scanned"
