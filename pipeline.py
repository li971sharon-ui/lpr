"""One checkpoint per sampled frame per stage. All inference is local."""
from pathlib import Path
import os

os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", "36000000")
import cv2
import numpy as np
from recovery import search_views, rectify

from media import source


def enhance(frame):
    work = list(search_views(frame))[-1]
    methods = [] if work is frame else ['Gamma 0.75']
    ycc = cv2.cvtColor(work, cv2.COLOR_BGR2YCrCb)
    y = ycc[:, :, 0]
    sample = y[::4, ::4]
    noise = cv2.absdiff(y, cv2.medianBlur(y, 3))
    if np.median(noise[::4, ::4]) > 4:
        y = cv2.bilateralFilter(y, 5, 22, 3)
        methods.append('Bilateral denoising')
    if np.ptp(np.percentile(sample, [5, 95])) < 145 or methods:
        y = cv2.createCLAHE(2., (8, 8)).apply(y)
        methods.append('Local contrast')
    # Mild edge boost on softened frames only.
    if cv2.Laplacian(y, cv2.CV_32F).var() < 120:
        y = cv2.addWeighted(y, 1.35, cv2.GaussianBlur(y, (5,5), 1.1), -.35, 0)
        methods.append('Mild sharpening')
    if not methods:
        return frame, 'Original retained · no adjustment needed'
    ycc[:, :, 0] = y
    return cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR), ' · '.join(methods)


def prepare_crop(crop):
    """Rectify only a substantial, visibly skewed four-sided plate border."""
    h, w = crop.shape[:2]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    from regional import quality_flags
    conditions=quality_flags(gray)
    note=(' · Check '+', '.join(conditions)) if conditions else ''
    edges = cv2.Canny(gray, 45, 135)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours, key=cv2.contourArea, reverse=True):
        if cv2.contourArea(c) < .55*w*h:
            break
        poly = cv2.approxPolyDP(c, .025*cv2.arcLength(c, True), True)
        if len(poly)!=4 or not cv2.isContourConvex(poly):
            continue
        points = sorted(poly[:,0].tolist(), key=lambda p:p[0])
        tl,bl = sorted(points[:2],key=lambda p:p[1])
        tr,br = sorted(points[2:],key=lambda p:p[1])
        if min(tr[0]-tl[0],br[0]-bl[0]) < w*.6 or min(bl[1]-tl[1],br[1]-tr[1]) < h*.45:
            continue
        if max(abs(tl[1]-tr[1]),abs(bl[1]-br[1]),abs(tl[0]-bl[0]),abs(tr[0]-br[0])) < max(3,h*.08):
            continue
        corners = [tl,tr,br,bl]
        try:
            warped, _, _ = rectify(crop, corners, (w,h))
        except ValueError:
            continue
        adjusted, methods = enhance(warped)
        return adjusted, 'Perspective correction' + (' · '+methods if adjusted is not warped else '')+note, corners
    adjusted, methods = enhance(crop)
    return adjusted, methods+note, None


def process(folder, job):
    i, stage = job['index'], job['stage']
    def save(key, img):
        name = f'{i}-{key}.png'
        if not cv2.imwrite(str(folder / name), img, [cv2.IMWRITE_PNG_COMPRESSION, 2]):
            raise OSError('Image write failed')
        return f"/media/{job['id']}/{name}"

    def read(url):
        return cv2.imread(str(folder / Path(url).name))

    if job.get('video') and stage>=2:
        return video_step(folder,job,save)
    if stage == 1:
        original, t, count, policy = source(folder / job['source'], i, job)
        corrected, methods = enhance(original)
        job.update(total=count, sampling=policy)
        url = save('original', original)
        job['frames'].append(dict(time=t, frame_index=0 if job.get("video") else None, original=url,
            enhanced=url if corrected is original else save('enhanced', corrected),
            methods=methods, annotated=None, plates=[]))
    elif stage == 2:
        from vision import detect
        frame = job['frames'][i]
        original = read(frame['original'])
        corrected = read(frame['enhanced'])
        marked = original.copy()
        h,w = original.shape[:2]
        from vision import vehicle_boxes,vehicle_support
        from plate_layout import scene_plates
        detections=scene_plates(original,corrected,job.get('grid'))
        vehicles=vehicle_boxes(original) if detections and not job.get('crop') else []
        for k,d in enumerate(detections):
            x,y,r,b = d['box']
            x,y,r,b = max(0,x),max(0,y),min(w,r),min(h,b)
            if r<=x or b<=y:
                continue
            cv2.rectangle(marked, (x,y),(r,b),(65,245,158),max(2,w//600))
            crop = original[y:b,x:r]
            mod, tools, corners = prepare_crop(crop)
            frame['plates'].append(dict(box=[x,y,r,b],vehicle=vehicle_support(d['box'],vehicles),score=d['score'],cell=d.get('cell'),supplemental=d.get('supplemental',False),
                crop=save(f'crop{k}',crop), corrected=save(f'clean{k}',mod),
                methods=tools,corners=corners,readings=[]))
        frame['annotated'] = save('marked', marked) if frame['plates'] else frame['original']
    else:
        for index,p in enumerate(job['frames'][i]['plates']):
            script=p.get('script',job['script'])
            if script=='skip':
                continue
            from vision import evidence as latin
            from scripts_ocr import evidence as arabic
            from restoration import read_crop
            from regional import reader_for
            reader=reader_for(script) if script in ('eg','ir') else latin if script=='latin' else arabic
            def preview(method,image):
                p.update(optical=save(f'optics{index}',image),optical_method=method)
            p['checks']=[]
            def inspect(method,image,text):
                url=save(f"extra{index}v{len(p['checks'])}",image)
                p['checks'].append(dict(crop=url,method=method,text=text))
            from plate_layout import read_plate,read_marker
            raw=read(p['crop'])
            results,_=read_plate(raw,read(p['corrected']),reader,job.get('layout','auto'),preview,inspect)
            if job.get('markers',True):
                p['place']=read_marker(raw)
                if (p['place'] or {}).get('name')=='UAE · Dubai' and job.get('layout','auto')=='auto' and (not results or results[0]['score']<.8):
                    from plate_layout import dubai_fields
                    extra=dubai_fields(raw)
                    if extra:results=extra[0]+[a for a in results if a['text']!=extra[0][0]['text']]
            if job.get('layout')=='dubai' and not p.get('place'):
                p['place']=dict(name='UAE · Dubai',source='Selected layout')
            if results and results[0].get('otherScript'):
                p['parallel']=results[0]['otherScript']
                p['parallelScore']=results[0]['otherScore']
            if job.get('layout')=='parallel' or p.get('parallel'):p['layoutReview']=True
            p['readings'] = results
    job['index'] += 1
    job['progress'] = round(100 * job['index']/job['total'])


# One sequential decoder for the single worker. Resume by decoding the prefix
# without rerunning detection if the worker has moved to another job.
_session = None


def close_stream(key):
    global _session
    if _session and _session[0]==key:
        _session[2].close()
        _session = None


class FrameDetector:
    """One decoder, one cached BGR frame. No similarity threshold or frame skipping."""
    def __init__(self):
        self.last = None
        self.boxes = None
        self.reused = 0

    def detect(self, image):
        from vision import detect
        if (self.last is not None and image.shape == self.last.shape
                and image.dtype == self.last.dtype and np.array_equal(image, self.last)):
            self.reused += 1
        else:
            # Bound whole-frame video preprocessing. Keep the decoder pixels
            # for evidence, OCR and verification at their original resolution.
            h,w=image.shape[:2]
            if max(h,w)>1920:
                factor=1280/max(h,w)
                preview=cv2.resize(image,(max(1,round(w*factor)),max(1,round(h*factor))),interpolation=cv2.INTER_LINEAR)
                self.boxes=detect(preview,enhance(preview)[0])
                scales=(w/preview.shape[1],h/preview.shape[0])*2
                for d in self.boxes:
                    d['box']=[round(n*s) for n,s in zip(d['box'],scales)]
            else:
                self.boxes = detect(image, enhance(image)[0])
            self.last = image.copy() if image.nbytes <= 16 * 1024**2 else None
        # ingest adds context to each detection. Never share mutable boxes across frames.
        return [dict(box=list(d['box']), score=d['score']) for d in self.boxes]


def video_step(folder,job,save):
    global _session
    from media import stream
    from tracks import ingest,read_track,group_sightings
    i,key=job['index'],job['id']
    info=job['video']
    tracks=job.setdefault('tracks',[])
    if job['stage']==3:
        if tracks:
            script=tracks[i].get('script',job['script'])
            if script!='skip':
                read_track(tracks[i],folder,script,job.get('layout','auto'),job.get('markers',True))
        if i+1>=len(tracks):
            group_sightings(job)
        job.update(index=i+1,total=max(1,len(tracks)),progress=round(100*(i+1)/max(1,len(tracks))))
        return
    if not _session or _session[:2]!=(key,i):
        if _session:
            close_stream(_session[0])
        meta=dict(animation=info['animation'])
        decoder=stream(folder/job['source'],meta)
        for _ in range(i):
            if next(decoder,None) is None:
                raise ValueError('The source ended before the last saved frame.')
        _session=(key,i,decoder,meta,FrameDetector())
    _,_,decoder,meta,detector=_session
    item=next(decoder,None)
    info.update(meta)
    if item is None:
        close_stream(key)
        if not i:
            raise ValueError('No decodable frames.')
        job['groupingPending']=not job['crop']
        for track in tracks:
            track['uncertain']=not bool(track.get('vehicle'))
        policy=f"{info['codec']} · {i} frames scanned · {len(tracks)} candidate tracks"
        if info.get('damaged') or info['estimate']>i:
            policy+=f" · Check coverage: {info.get('damaged',0)} decode warnings, {info['estimate'] or 'unknown'} declared frames"
        job.update(total=i,progress=100,sampling=policy,scanned=i)
        return
    image,t=item
    if not i:
        job['quarterTurns']=regional_rotation(image,job.get('script'))
    turns=job.get('quarterTurns',0)
    if turns:image=np.ascontiguousarray(np.rot90(image,turns))
    ingest(job,image,detector.detect(image),i,t,save,prepare_crop)
    _session=(key,i+1,decoder,meta,detector)
    estimate=info['estimate']
    job.update(index=i+1,scanned=i+1,total=max(i+2,estimate),
               progress=min(99,int(100*(i+1)/estimate)) if estimate else 0,
               sampling=f"{info['codec']} · {i+1} frames scanned · {len(tracks)} candidate tracks")


def evidence_paths(job):
    return {Path(url).name for t in job.get('tracks',[])
            for url in [t['overview']]+[v[k] for v in t['views'] for k in ('crop','corrected')]}


def regional_rotation(image,script):
    """Resolve sideways portrait clips only with a detected, readable regional plate."""
    if script not in ('ir','eg') or image.shape[0]<=image.shape[1]:return 0
    from vision import detect
    from regional import reader_for
    reader=reader_for(script)
    def supported(a):
        for d in detect(a,a)[:3]:
            x,y,r,b=d['box']
            if d['score']<.78 or r-x<80 or r-x<1.55*(b-y):continue
            reads,_=reader(a[y:b,x:r])
            if not reads:continue
            s=reads[0]['text'].replace('?','')
            if len(s)>=5 and reads[0]['score']>=.75 and any(c.isalpha() for c in s) and any(c.isdigit() for c in s):
                return True
        return False
    if supported(image):return 0
    votes=[turn for turn in (1,3) if supported(np.ascontiguousarray(np.rot90(image,turn)))]
    return votes[0] if len(votes)==1 else 0
