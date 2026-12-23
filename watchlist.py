"""A match is position agreement, never a claim of identity."""
from functools import lru_cache
import io
import csv
import unicodedata
import zipfile
from collections import defaultdict


def key(text):
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c
        for c in unicodedata.normalize('NFC',text).upper() if c.isalnum() or c in '?+')


def local_digits(text,script):
    if script in ('eg','arabic'):
        return text.translate(str.maketrans('0123456789','٠١٢٣٤٥٦٧٨٩'))
    if script in ('ir','persian'):
        return text.translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))
    if script=='latin':
        return ''.join(str(unicodedata.decimal(c)) if c in '٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹' else c for c in text)
    if script:
        raise ValueError('Choose a watchlist digit format.')
    return text


def parse(data,kind,script=None):
    if kind=='xlsx':
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(m.file_size for m in z.infolist())>32*1024*1024:
                raise ValueError('Workbook too large.')
        book=load_workbook(io.BytesIO(data),read_only=True,data_only=True)
        try:
            sheet=book.worksheets[0]
            if (sheet.max_row or 0)>10001:
                raise ValueError('Use up to 10,000 entries.')
            values=[row[0] for row in sheet.iter_rows(max_col=1,values_only=True)]
        finally:
            book.close()
    else:
        text=data.decode('utf-8-sig')
        values=[r[0] for r in csv.reader(io.StringIO(text)) if r] if kind=='csv' else text.splitlines()
    entries={}
    for n,value in enumerate(values):
        if value is None or not str(value).strip():
            continue
        raw=str(value).strip()
        norm=key(raw)
        if n==0 and kind in ('csv','xlsx') and norm in ('PLATE','LICENSEPLATE','LP','PLATENUMBER'):
            continue
        if '?' in norm or not 1<=len(norm)<=24 or len(raw)>48:
            raise ValueError(f'Check plate on row {n+1}. Enter complete identifiers.')
        entries[norm]=local_digits(raw,script)
    if len(entries)>10000:
        raise ValueError('Use up to 10,000 entries.')
    return list(entries.values())


def targets(job):
    if job.get('video'):
        return job.get('tracks',[])
    return [p for f in job['frames'] for p in f['plates']]


@lru_cache(maxsize=1)
def _index(entries):
    """Immutable snapshot keys invalidate the index on list edits, including digit changes."""
    by_length=defaultdict(dict)
    for raw in entries:
        norm=key(raw)
        by_length[len(norm)][norm]=raw
    slots=defaultdict(list)
    for length, bucket in by_length.items():
        for norm in bucket:
            for pos, char in enumerate(norm):
                slots[length,pos,char].append(norm)
    return dict(by_length),dict(slots)


def hold_reason(item,read,video):
    if (item.get('result') or {}).get('needsReview'):return 'Verify repeated plate reading'
    if any(v.get('needsReview') for row in [item,*item.get('views',[])] for v in row.get('readings',[])):return 'Verify restored reading'
    if item.get('layoutReview'):return 'Verify bilingual lines'
    if item.get('supplemental'):return 'Verify additional tile detection'
    if item.get('cell'):return 'Verify mosaic cell'
    if item.get('vehicle')==0:
        return 'No supporting vehicle detected'
    if not video:
        return ''
    if len(set(item.get('vehicleFrames',[])))<2:
        return 'Vehicle location needs a second frame'
    supported=[set() for _ in read]
    for v in item.get('views',[]):
        first=(v.get('readings') or [{}])[0]
        text=key(first.get('text',''))
        if len(text)!=len(read) or v.get('frame') is None:
            continue
        if any(a!=b and '?' not in (a,b) for a,b in zip(text,read)):
            if first.get('score',0)>=.8:
                return 'Conflicting source readings'
            continue
        for i,c in enumerate(read):
            if c!='?' and c==text[i]:
                supported[i].add(v['frame'])
    if any(c!='?' and len(supported[i])<2 for i,c in enumerate(read)):
        return 'Some characters lack two supporting frames'
    return ''


def matches(job,entries):
    if job.get('groupingPending') or not entries or job.get('crop') or job['stage']!=3:
        return []
    by_length,slots=_index(tuple(entries))
    hits=[]
    for i,item in enumerate(targets(job)):
        if item.get('excluded') or item.get('belowMinimum') or item.get('duplicateOf') or (item.get('uncertain') and not item.get('correction')):
            continue
        video=bool(job.get('video'))
        location=('Track ' if video else 'Plate ')+str(i+1)
        if item.get('correction'):
            candidate={'text':item['correction'],'reviewer':True}
        elif video:
            candidate=item.get('result')
        else:
            candidate=next(iter(item.get('readings',[])),None)
        if not candidate:
            continue
        read=key(candidate['text'])
        known=len(read)-read.count('?')
        if not read or known*10<7*len(read):
            continue
        bucket=by_length.get(len(read),{})
        if '?' in read:
            # Every valid hit must belong to the smallest posting list. Keep input order.
            candidates=min((slots.get((len(read),j,c),()) for j,c in enumerate(read) if c!='?'),key=len)
        else:
            candidates=(read,) if read in bucket else ()
        start=len(hits)
        for norm in candidates:
            if all(a=='?' or a==b for a,b in zip(read,norm)):
                hits.append(dict(location=location,plate=bucket[norm],read=candidate['text'],
                    kind='Partial match' if '?' in read else 'Exact match',known=known,total=len(read),
                    reviewer=candidate.get('reviewer',False),score=candidate.get('score'),
                    crop=item['views'][item.get('preferred',0)]['crop'] if video else item['crop']))
        if len(hits)>start:
            reason=('Multiple watchlist entries fit' if len(hits)>start+1 else
                    '' if candidate.get('reviewer') else hold_reason(item,read,video))
            if reason:
                for hit in hits[start:]:
                    hit['holdReason']=reason
    return hits


def photo(data,kind,script):
    import cv2
    import numpy as np
    import subprocess
    from pathlib import Path
    from PIL import Image, ImageOps
    from pipeline import enhance
    from vision import detect, recognize
    if script not in ('latin','arabic','persian','eg','ir'):
        raise ValueError('Select the image language first.')
    with Image.open(io.BytesIO(data),formats=['PNG','JPEG','WEBP','HEIF','AVIF','TIFF','BMP','GIF']) as im:
        if im.width*im.height>36000000:
            raise ValueError('Image is too large.')
        image=cv2.cvtColor(np.asarray(ImageOps.exif_transpose(im).convert('RGB')),cv2.COLOR_RGB2BGR)
    if script!='latin':
        import scripts_ocr
        recognize=lambda crop:scripts_ocr.recognize(crop,script)
    if script in ('eg','ir'):
        if kind=='listimage':
            recognize=lambda crop:scripts_ocr.recognize(crop,'arabic' if script=='eg' else 'persian')
        else:
            from regional import reader_for
            recognize=lambda crop:reader_for(script)(crop)[0]
    if kind=='listimage':
        exe=Path(__file__).parent/'.venv/bin/plate-lines'
        if exe.exists():
            out=subprocess.run([str(exe),'latin' if script=='latin' else 'arabic'],
                input=cv2.imencode('.png',image)[1].tobytes(),capture_output=True,timeout=45)
            if out.returncode==0 and out.stdout.strip():
                return out.stdout.decode().splitlines()
        gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
        _,ink=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
        if ink.mean()>127:
            ink=255-ink
        rows=(ink>0).sum(axis=1)>max(1,image.shape[1]*.005)
        bands=cv2.morphologyEx(rows.astype('uint8')[:,None],cv2.MORPH_CLOSE,np.ones((5,1),np.uint8))
        edges=np.flatnonzero(np.diff(np.r_[0,bands.ravel(),0]))
        crops=[]
        for start,end in edges.reshape(-1,2):
            if end-start<6:
                continue
            x,_,w,_=cv2.boundingRect(ink[start:end])
            crops.append(image[max(start-4,0):end+4,max(x-5,0):x+w+5])
    else:
        from plate_layout import scene_plates
        boxes=[d['box'] for d in scene_plates(image,enhance(image)[0])]
        crops=[image[y:b,x:r] for x,y,r,b in boxes]
        if not crops and kind=='plateimage':
            crops=[image]
    lines=[]
    for crop in crops[:500]:
        if kind=='listimage':
            reads=recognize(crop)
        else:
            from vision import evidence
            from plate_layout import read_plate
            from pipeline import prepare_crop
            from regional import reader_for
            from scripts_ocr import evidence as arabic
            reader=reader_for(script) if script in ('eg','ir') else evidence if script=='latin' else arabic
            reads,_=read_plate(crop,prepare_crop(crop)[0],reader)
        if reads:
            lines.append(reads[0]['text'])
    if not lines:
        raise ValueError('No readable plates. Use a clearer image or paste the list.')
    return lines


def desktop(title,message):
    import subprocess
    # Fixed source, values passed only as argv. No shell or executable user content.
    script='on run argv\n display notification (item 2 of argv) with title (item 1 of argv)\nend run'
    try:
        subprocess.run(['/usr/bin/osascript','-e',script,title,message],capture_output=True,
                       check=True,timeout=5)
        return True
    except (OSError,subprocess.SubprocessError):
        return False
