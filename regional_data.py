"""Read real crops, retaining the visual left-to-right order used in the UI."""
from pathlib import Path
import zipfile
import numpy as np
import cv2

ROOT=Path('.bench/research')
EG='أبجدرسصط عفقلم نھو ى٠١٢٣٤٥٦٧٨٩'.replace(' ','')
FA='۰۱۲۳۴۵۶۷۸۹قدمصبو جسنهطیلتعازثپشگک'.replace(' ','')

def decode(data):
    return cv2.imdecode(np.frombuffer(data,np.uint8),1)

def samples(region,split):
    if region=='ir':
        import pyarrow.parquet as pq
        for row in pq.read_table(ROOT/(split+'.parquet')).to_pylist():
            yield decode(row['image_path']['bytes']),row['label'],[]
        return
    with zipfile.ZipFile(ROOT/'egypt.zip') as z:
        files={Path(f).stem:f for f in z.namelist() if 'Plates dataset/' in f and f.endswith('.png')}
        for f in sorted(z.namelist()):
            key=Path(f).stem
            if 'Characters Labeling/' not in f or key not in files:continue
            n=int(key.split('_')[0])
            if ('train' if n<=1500 else 'validation' if n<=1750 else 'test')!=split:continue
            boxes=sorted([(float(x),int(c)) for c,x,y,w,h in (s.split() for s in z.read(f).decode().splitlines() if s.strip())])
            if boxes:
                yield decode(z.read(files[key])),''.join(EG[c] for x,c in boxes),boxes
