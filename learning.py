"""Local, explicitly curated one-glyph examples. No network or automatic labels."""
import io
import uuid
import zipfile
import unicodedata
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
register_heif_opener()

ROOT=Path(__file__).resolve().parent/'.alphabet'


def label(value):
    value=unicodedata.normalize('NFC',value.strip())
    if len(value)!=1 or not value.isalnum():
        raise ValueError('Enter one letter or digit, including any dots in its image.')
    return value


def feature(data):
    with Image.open(io.BytesIO(data),formats=['JPEG','PNG','BMP','TIFF','WEBP','HEIF','AVIF']) as src:
        if src.width*src.height>16000000:
            raise ValueError('Use a smaller character image.')
        gray=np.asarray(ImageOps.exif_transpose(src).convert('L'))
    _,ink=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    if np.mean(ink) > 128:
        ink=255-ink
    x,y,w,h=cv2.boundingRect(ink)
    if min(w,h)<2:
        raise ValueError('No clear glyph. Include a little background.')
    size=36/max(w,h)
    tile=cv2.resize(ink[y:y+h,x:x+w],(max(1,round(w*size)),max(1,round(h*size))))
    canvas=np.zeros((40,40),np.uint8)
    h,w=tile.shape
    canvas[(40-h)//2:(40-h)//2+h,(40-w)//2:(40-w)//2+w]=tile
    return cv2.GaussianBlur(canvas,(5,5),1.2)


def inventory():
    ROOT.mkdir(mode=0o700,exist_ok=True)
    return sorted(ROOT.glob('*/*.png'))


def stats():
    counts={}
    for path in inventory():
        c=chr(int(path.parent.name))
        counts[c]=counts.get(c,0)+1
    return counts


def teach(data,letter):
    items=[]
    if letter:
        items.append((label(letter),feature(data)))
    else:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members=[f for f in archive.infolist() if not f.is_dir() and '__MACOSX' not in f.filename and Path(f.filename).suffix.lower() in ('.jpg','.jpeg','.png','.bmp','.webp','.tif','.tiff','.avif','.heic')]
            if not members or len(members)>3000 or sum(f.file_size for f in members)>100*1024**2:
                raise ValueError('Choose a ZIP of 1–3000 labeled images, up to 100 MB expanded.')
            for f in members:
                c=label(Path(f.filename).parent.name)
                items.append((c,feature(archive.read(f))))
    for c,img in items:
        folder=ROOT/str(ord(c))
        folder.mkdir(parents=True,exist_ok=True)
        if not cv2.imwrite(str(folder/(uuid.uuid4().hex+'.png')),img):
            raise OSError('Cannot save character')
    return stats()


def predict(data):
    query=feature(data).flatten().astype(float)
    query/=max(1,np.linalg.norm(query))
    best={}
    for path in inventory():
        glyph=cv2.imread(str(path),0).flatten().astype(float)
        score=float(query@glyph/max(1,np.linalg.norm(glyph)))
        c=chr(int(path.parent.name))
        best[c]=max(score,best.get(c,0))
    return sorted(best.items(),key=lambda a:-a[1])[:3]


def forget(c):
    folder=ROOT/str(ord(label(c)))
    for p in folder.glob('*.png'):
        p.unlink()
    return stats()
