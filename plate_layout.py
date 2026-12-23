"""Geometric layout, visible jurisdiction markers and independent mosaic cells."""
import re
import unicodedata
import cv2
import numpy as np

SEPARATORS=' .·•‧∙⋅․。．٫٬-‐–—\t\r\n'
def compact(text):
    return ''.join(c for c in unicodedata.normalize('NFC',text) if c not in SEPARATORS)


def grid_size(value):
    if not value:return None
    if not re.fullmatch(r'[1-9][0-9]?x[1-9][0-9]?',value):
        raise ValueError('Specify rows × columns for the plate grid.')
    r,c=map(int,value.split('x'))
    if r*c>144:raise ValueError('Use at most 144 grid cells per image.')
    return r,c


def gutters(image):
    # Require multiple regularly spaced, nearly blank gutters. Do not split on a single road marking.
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    def spans(g):
        flat=((g>236).mean(1)>.985)|((g<20).mean(1)>.985)
        edges=np.flatnonzero(np.diff(np.r_[0,~flat,0]))
        runs=[(int(l),int(r)) for l,r in edges.reshape(-1,2) if r-l>=12]
        widths=[r-l for l,r in runs]
        if len(runs)<2 or min(widths)<.75*max(widths) or sum(widths)<.6*len(g):return []
        if any(c-b<2 for (_,b),(c,_) in zip(runs,runs[1:])):return []
        return runs
    ys,xs=spans(gray),spans(gray.T)
    if not ys or not xs or len(xs)*len(ys)>144:return []
    return [(x,y,r,b) for y,b in ys for x,r in xs]


def touching_grid(image):
    """Look for periodic changes on both axes in contact sheets without margins."""
    h,w=image.shape[:2]
    if h<40 or w<100:return None
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    def count(g,minimum):
        n=len(g)
        diff=cv2.absdiff(g[1:],g[:-1]).mean(axis=1)
        floor=max(25.,float(np.median(diff))*2.4,float(np.percentile(diff,90))*1.45)
        for k in range(min(24,n//minimum),1,-1):
            cuts=[int(round(n*i/k))-1 for i in range(1,k)]
            peaks=[diff[max(0,c-1):c+2].max() for c in cuts]
            if min(peaks)<floor or min(peaks)<.32*diff.max():continue
            if k==2 and min(peaks)<.85*diff.max():continue
            if all(diff[c-1:c+2].max()>=.92*diff[c-minimum//3:c+minimum//3].max() for c in cuts):
                return k
        return None
    rows=count(gray,18)
    if not rows:return None
    cols=count(gray.T,36)
    if cols and rows*cols<=144 and 1.25<=w*rows/(h*cols)<=7:
        return rows,cols
    return None


def scene_plates(image,enhanced,grid=None):
    from vision import detect
    h,w=image.shape[:2]
    cells=gutters(image) if not grid else []
    if not cells and not grid:
        grid=touching_grid(image)
    if grid:
        rows,cols=grid
        if h//rows<12 or w//cols<24:raise ValueError('Grid cells are too small. Check the row and column counts.')
        cells=[(w*j//cols,h*i//rows,w*(j+1)//cols,h*(i+1)//rows) for i in range(rows) for j in range(cols)]
    if not cells:
        found=scan_scene(image,enhanced)
        if not grid and len(found)==1:
            pair=stacked_panels(image,found[0]['box'])
            if pair:return pair
        return found
    results=[]
    for cell,(x,y,r,b) in enumerate(cells,1):
        tile=image[y:b,x:r]
        if tile.std()<4:continue
        if grid or ((r-x)/(b-y)>=2.65 and len(cells)>=4):
            # Wide contact-sheet cells are handled as plate crops.
            results.append(dict(box=[x,y,r,b],score=None,cell=cell))
            continue
        local=detect(tile,enhanced[y:b,x:r])
        for d in local:
            l,t,right,bottom=d['box']
            results.append(dict(box=[x+l,y+t,x+right,y+bottom],score=d['score'],cell=cell))
    return results or ([] if grid else detect(image,enhanced))


def split_rows(image,force=False):
    h,w=image.shape[:2]
    if h<22 or w<28 or (not force and not .85<w/h<2.55):return None
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    edge=np.abs(cv2.Sobel(gray,cv2.CV_32F,1,0,ksize=3))
    signal=edge[:,w//12:w-w//12].mean(1)
    signal=np.convolve(signal,np.ones(max(1,h//40)),mode='same')
    mid=np.arange(int(.35*h),int(.65*h))
    cut=int(mid[np.argmin(signal[mid]+signal.max()*.12*np.abs(mid/h-.5))])
    if not force:
        peaks=[np.percentile(a,75) for a in [signal[h//9:cut],signal[cut:-h//9]]]
        if min(peaks)<10 or min(peaks)<.24*max(peaks) or signal[cut]>.48*min(peaks):return None
    return image[:cut],image[cut:]


def join_rows(top,bottom):
    # Equalize cap height without stretching one row horizontally relative to its height.
    height=min(128,max(len(top),len(bottom)))
    def fit(row):
        return cv2.resize(row,(max(1,min(1024,round(row.shape[1]*height/len(row)))),height),interpolation=cv2.INTER_CUBIC)
    return np.hstack((fit(top),fit(bottom)))


def bilingual(raw,forced=False):
    from vision import evidence as latin
    from scripts_ocr import evidence as arabic,marker_text
    from watchlist import key
    h,w=raw.shape[:2]
    if h<26 or w<44:return None
    # Try the intact lines and two common emblem positions. Require the digit fields to agree.
    candidates=[]
    for l,r,end in [(0.46,0.46,.85),(.46,.61,.99),(.50,.50,1.)]:
        m,n,k=int(w*l),int(w*r),int(w*end)
        top=raw[:h//2]
        bottom=raw[h//2:]
        b,sb=latin(np.hstack((bottom[:,:m],bottom[:,n:k])))
        if not b:continue
        number=re.fullmatch(r'([0-9]{1,5})([A-Z?]{2,4})',b[0]['text'])
        if not number:continue
        first,p=marker_text(top[:,:m])
        second,q=marker_text(top[:,n:k])
        first,second=compact(first),compact(second)
        if key(first)!=number[1] or not any('٠'<=c<='٩' or '۰'<=c<='۹' for c in first):
            continue
        if not forced and (p<.70 or b[0]['score']<.60):continue
        if len(second)!=len(number[2]) or not all('ء'<=c<='ۿ' and c.isalpha() for c in second) or q<.45:
            second='?'*len(number[2])
        entry=dict(b[0],otherScript=first+second,otherScore=min(p,q) if '?' not in second else p,
                   view='Bilingual lines · verify both scripts')
        # The Gulf four-block layout has three letter cells. Keep weak cells unresolved.
        if len(number[2])==3:candidates.append((entry,sb))
        if '?' not in second and b[0]['score']>.95 and len(number[2])==3:break
    if candidates:
        entry,sb=max(candidates,key=lambda pair:(pair[0]['score']>=.60,
                       len(pair[0]['text'].rstrip('?')), '?' not in pair[0]['otherScript'],pair[0]['score']))
        return [entry],sb
    if not forced:return None
    a,sa=arabic(raw[:h//2])
    b,sb=latin(raw[h//2:])
    if not a and not b:return [],[]
    entry=dict((b or a)[0],view='Bilingual lines · verify both scripts')
    if a and b:
        entry.update(otherScript=a[0]['text'],otherScore=a[0]['score'])
    return [entry],sb if b else sa


def read_plate(raw,corrected,reader,mode='auto',preview=None,inspect=None):
    from restoration import read_crop
    from watchlist import key
    if mode=='dubai':
        result=dubai_fields(raw)
        if result:return result
        from vision import evidence
        return read_crop(raw,corrected,evidence,preview,inspect)
    if mode=='parallel':
        return bilingual(raw,True) or ([],[])
    if mode=='auto' or mode=='single':
        full,slots=read_crop(raw,corrected,reader,preview,inspect)
        if full and '?' not in full[0]['text'] and full[0]['score']>=.8:
            return full,slots
        from vision import evidence
        if reader is evidence:
            full,slots=restoration_retry(raw,reader,full,slots,preview)
            if not full or not full[0].get('needsReview'):
                full,slots=restoration_retry(raw,reader,full,slots,preview,contrast=True)
        if mode=='single' or (full and full[0].get('needsReview')):
            return full,slots
    else:
        full,slots=[],[]
    rows=split_rows(raw,mode!='auto')
    if mode=='auto' and (rows is not None or raw.shape[1]/len(raw)>=2.55) and not getattr(reader,'region',None):
        # Skip extra passes on small distant crops.
        if len(raw)>=48:
            dual=bilingual(raw)
            if dual:return dual
    if rows is None:
        return full,slots
    joined=join_rows(*rows)
    if getattr(reader,'region',None)=='eg':
        # Egypt's reader discards a header band. Recreate just the margin for joined data.
        joined=cv2.copyMakeBorder(joined,round(len(joined)*.45),0,0,0,cv2.BORDER_REPLICATE)
    combined,chars=reader(joined)
    a,sa=reader(rows[0])
    b,sb=reader(rows[1])
    tokens=None
    if a and b:
        top,bottom=compact(a[0]['text']),compact(b[0]['text'])
        if top and bottom and len(top+bottom)<=15:
            tokens=top+bottom
    if combined and tokens and key(combined[0]['text'])==key(tokens):
        result=dict(combined[0],view='Two lines · agreement')
    elif tokens and (mode=='stacked' or min(a[0]['score'],b[0]['score'])>=.80):
        result=dict(text=tokens,score=min(a[0]['score'],b[0]['score']),view='Two lines · weaker row score')
        chars=sa+sb
    elif combined and (mode=='stacked' or combined[0]['score']>=.8):
        result=dict(combined[0],view='Two lines · joined crop')
    else:
        return full,slots
    if inspect:inspect('Two lines · top then bottom',joined,result['text'])
    if ''.join(c for c,_ in chars)!=result['text']:chars=[]
    if mode=='auto' and full and full[0]['score']>result['score'] and '?' not in full[0]['text']:
        return full+[result],slots
    return [result]+[v for v in full if key(v['text'])!=key(result['text'])],chars


PLACES={
    'EGYPT':'Egypt','مصر':'Egypt','IRAN':'Iran','ایران':'Iran','ايران':'Iran',
    'IRAQ':'Iraq','العراق':'Iraq','BAGHDAD':'Iraq · Baghdad','بغداد':'Iraq · Baghdad',
    'DUBAI':'UAE · Dubai','دبي':'UAE · Dubai','ABUDHABI':'UAE · Abu Dhabi','أبوظبي':'UAE · Abu Dhabi',
    'SHARJAH':'UAE · Sharjah','الشارقة':'UAE · Sharjah','UAE':'UAE','الإمارات':'UAE',
    'JORDAN':'Jordan','الأردن':'Jordan','KUWAIT':'Kuwait','الكويت':'Kuwait',
    'QATAR':'Qatar','قطر':'Qatar','KSA':'Saudi Arabia','السعودية':'Saudi Arabia',
    'BAHRAIN':'Bahrain','البحرين':'Bahrain','OMAN':'Oman',
    'LEBANON':'Lebanon','لبنان':'Lebanon','ISRAEL':'Israel','ישראל':'Israel',
    'TÜRKİYE':'Türkiye','TURKIYE':'Türkiye','PALESTINE':'Palestine','فلسطين':'Palestine'
}


def read_marker(image):
    from scripts_ocr import marker_text
    h,w=image.shape[:2]
    if h<32 or w<72:return None
    if 2.2<=w/h<=6.5:
        hsv=cv2.cvtColor(cv2.resize(image,(160,48)),cv2.COLOR_BGR2HSV)
        hue,sat,val=cv2.split(hsv)
        blue=(hue>90)&(hue<135)&(sat>75)&(val>60)
        yellow=(hue>=13)&(hue<=40)&(sat>85)&(val>70)
        if yellow[:,32:130].mean()>.27 and blue[:,:16].mean()>.22:
            for l,r,t,b in [(0,.115,.20,.64),(.012,.101,.26,.68),(0,.10,.20,.69)]:
                txt,p=marker_text(image[int(h*t):int(h*b),int(w*l):round(w*r)])
                if txt.upper()=='IL' and p>=.8:
                    return dict(name='Israel',score=p,source='Visible IL band')
    regions=[image[:round(h*.31)],image[round(h*.74):],image[:, :round(w*.24)],image[:,round(w*.76):]]
    found={}
    if w/h>2.7:
        for l,t,r,b in [(.19,.53,.43,.95),(.19,.45,.43,.94),(.19,.51,.43,.95),(.45,.50,.61,.76),(.87,.40,.98,.84)]:
            regions.append(image[int(h*t):int(h*b),int(w*l):int(w*r)])
    for band in regions:
        text,score=marker_text(band)
        token=compact(text).upper()
        place=PLACES.get(token) or PLACES.get(token[::-1])
        if place and score>=.88:
            found[place]=max(found.get(place,0),score)
    if len(found)==1:
        place,score=next(iter(found.items()))
        return dict(name=place,score=score,source='Visible text')
    return None


def dubai_fields(image):
    """Keep the series letter separate from the city logo. Try standard and compact layouts."""
    from scripts_ocr import marker_text
    from vision import evidence
    h,w=image.shape[:2]
    if h<26 or w<64:return None
    fields=[((0,0,.19,1),(.49,0,1,1),(.32,0,1,1)),
            ((.78,.03,.96,.34),(.07,.35,.94,1),(.07,.35,.94,1)),
            ((.08,.45,.22,.92),(.32,0,1,1),(.32,0,1,1))]
    for code_roi,digit_roi,check_roi in fields:
        def crop(box):
            l,t,r,b=box
            return image[int(t*h):int(b*h),int(l*w):int(r*w)]
        letter,lp=marker_text(crop(code_roi))
        if not re.fullmatch('[A-Z]',letter) or lp<.90:continue
        digits,dp=marker_text(crop(digit_roi))
        if not re.fullmatch('[0-9]{1,5}',digits) or dp<.78:continue
        checks,symbols=evidence(crop(check_roi))
        if not checks or checks[0]['text']!=digits:continue
        return [dict(text=letter+digits,score=min(lp,dp,checks[0]['score']),view='Dubai · code and digits')],[(letter,lp)]+symbols
    return None


def scan_scene(image,enhanced):
    """Add complete, non-overlapping detections missed by the full-view scale."""
    from vision import detect
    h,w=image.shape[:2]
    results=detect(image,enhanced)
    if max(h,w)<800 or min(h,w)<260 or not results:return results
    # Preserve a narrow border for OCR on tight, low-resolution detections.
    for d in results:
        x,y,r,b=d['box']
        if r-x<=160 and b-y<=48 and r-x>=2.55*(b-y):
            dx,dy=round((r-x)*.035),round((b-y)*.065)
            d['box']=[max(0,x-dx),max(0,y-dy),min(w,r+dx),min(h,b+dy)]
    # Keep full-scene detections intact. Discard truncated boxes at internal tile boundaries.
    width,height=min(w,round(w*.61)),min(h,round(h*.61))
    added=[]
    for x in (0,w-width):
        for y in (0,h-height):
            tile=image[y:y+height,x:x+width]
            for d in detect(tile,tile):
                l,t,r,b=d['box']
                if d['score']<.53 or (x and l<4) or (y and t<4) or (not x and r>width-4) or (not y and b>height-4):continue
                added.append(dict(box=[x+l,y+t,x+r,y+b],score=d['score']))
    def overlaps(a,b):
        l,t,r,d=a
        x,y,u,v=b
        area=max(0,min(r,u)-max(l,x))*max(0,min(d,v)-max(t,y))
        return area>.45*min((r-l)*(d-t),(u-x)*(v-y))
    if len(results)+len(added)>=2:
        added.extend(distant_candidates(image,results+added))
    for d in sorted(added,key=lambda d:-d['score']):
        if not any(overlaps(d['box'],existing['box']) for existing in results):
            results.append(dict(d,supplemental=True))
    return results


def stacked_panels(image,box):
    # Separate two framed plates only when both have independent closed contours.
    from vision import detect
    h,w=image.shape[:2]
    x,y,r,b=box
    if not (1.35<w/h<3.3 and r-x>.9*w and b-y>.86*h):return []
    edges=cv2.Canny(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY),60,150)
    contours=cv2.findContours(edges,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]
    spans=[cv2.boundingRect(c) for c in contours if cv2.contourArea(c)>.32*h*w]
    if not all(any(width>.88*w and .38*h<height<.55*h and abs(t+height/2-center*h)<.06*h
                   for _,t,width,height in spans) for center in (.25,.75)):return []
    pair=[]
    for i,(t,b) in enumerate(((0,h//2),(h//2,h))):
        tile=image[t:b]
        ds=detect(tile,tile)
        if len(ds)!=1 or ds[0]['score']<.75:return []
        l,u,r,d=ds[0]['box']
        if r-l<.85*w or d-u<.75*len(tile):return []
        pair.append(dict(box=[0,t,w,b],cell=i+1,score=ds[0]['score'],supplemental=True))
    return pair


def distant_candidates(image,existing):
    # Color is a proposal only. Require a local detector and geometry agreement.
    from vision import detect
    h,w=image.shape[:2]
    mask=cv2.inRange(cv2.cvtColor(image,cv2.COLOR_BGR2HSV),(11,75,90),(38,255,255))
    proposals=[]
    for c in cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
        x,y,a,b=cv2.boundingRect(c)
        if not (14<=a<=min(72,max(w,h)*.05) and 6<=b and 1.6<=a/b<=5):continue
        fill=cv2.contourArea(c)/(a*b)
        if fill<.52:continue
        cx,cy=x+a//2,y+b//2
        if any(l-a//2<=cx<=r+a//2 and t-b<=cy<=d+b for l,t,r,d in (p['box'] for p in existing)):continue
        proposals.append((fill,cx,cy,a,b))
    for _,cx,cy,a,b in sorted(proposals,reverse=True)[:5]:
        side=3*a
        x,y=max(0,cx-side),max(0,cy-side)
        tile=image[y:cy+side,x:cx+side]
        for d in detect(tile,tile):
            l,t,r,v=d['box']
            if (d["score"]>=.85 and .8*a<=r-l<=1.6*a and .7*b<=v-t<=1.9*b
                and abs(x+(l+r)/2-cx)<a*.22 and abs(y+(t+v)/2-cy)<b*.35):
                yield dict(box=[l+x,t+y,r+x,v+y],score=d['score'])


def restoration_retry(raw,reader,full,slots,preview,contrast=False):
    """Weak Latin reads only. Two restorations of one crop are not independent evidence."""
    from optics import deblur
    h,w=raw.shape[:2]
    if not (16<=h<=400 and 55<=w<=1000 and w/h>=2.4):return full,slots
    method='Directional deblur'
    if contrast:
        gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
        lo,hi=np.percentile(gray,[2,98])
        if not 22<=hi-lo<=130:return full,slots
        norm=np.clip((gray.astype(np.float32)-lo)*(255/(hi-lo)),0,255).astype(np.uint8)
        blur=cv2.GaussianBlur(norm,(0,0),min(6,w*.018))
        method='Contrast and sharpening'
    views=[]
    for strong in (False,True):
        amount=2.5 if strong else 1.25
        restored=cv2.addWeighted(norm,1+amount,blur,-amount,0) if contrast else deblur(raw,strong)
        if restored is None:return full,slots
        image=cv2.cvtColor(restored,cv2.COLOR_GRAY2BGR)
        guesses,chars=reader(image)
        if not guesses:return full,slots
        result=guesses[0]
        if '?' in result['text'] or len(result['text'])<5 or result['score']<.80:return full,slots
        views.append((result,chars,image))
    a,b=views
    if a[0]['text']!=b[0]['text']:return full,slots
    text=a[0]['text']
    if len(text)==len(slots) and any(p>.97 and c!=t for (c,p),t in zip(slots,text)):return full,slots
    if preview:preview(method,b[2])
    best=dict(text=text,score=min(a[0]['score'],b[0]['score']),view=method,needsReview=True)
    return [best]+[v for v in full if v['text']!=text],b[1]
