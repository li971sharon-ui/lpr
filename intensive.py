"""Additional evidence from strongly regularized lighting correction and sharper inverse filtering."""
import cv2
import numpy as np
from optics import deblur

def flatten_lighting(raw):
    # Morphological closing estimates the light envelope above dark lettering.
    gray=raw.min(axis=2)
    radius=max(2,min(35,round(gray.shape[1]*.034)))
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*radius+1,2*radius+1))
    bg=cv2.morphologyEx(gray,cv2.MORPH_CLOSE,kernel)
    diff=cv2.subtract(bg,gray).astype(np.float32)
    scale=cv2.dilate(diff,kernel)
    scale=cv2.GaussianBlur(scale,(0,0),max(1,radius*.55))
    # Limit the local gain so that fully clipped or flat pixels remain flat.
    return np.clip(224-199*diff/np.maximum(36,scale),0,255).astype(np.uint8)

def candidates(raw,glare):
    if glare is None:
        sharp=deblur(raw,True)
        if sharp is not None:
            yield 'Strong motion inverse',sharp
            yield 'Denoised motion inverse',cv2.bilateralFilter(sharp,5,35,2)
    flat=flatten_lighting(raw)
    yield 'Local illumination removal',flat
    yield 'Local contrast boost',cv2.createCLAHE(3.5,(5,3)).apply(flat)

def straighten(raw):
    """Fit top and bottom edges independently to correct trapezoidal distortion."""
    h,w=raw.shape[:2]
    if h<18 or w<60:return None
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    edges=cv2.Canny(cv2.createCLAHE(2,(5,3)).apply(gray),40,125)
    segments=cv2.HoughLinesP(edges,1,np.pi/360,threshold=max(14,w//7),
                             minLineLength=w*.34,maxLineGap=max(3,w*.06))
    if segments is None:return None
    groups=[[],[]]
    for x,y,u,v in segments.reshape(-1,4).astype(float):
        if abs(u-x)<w*.34:continue
        m=(v-y)/(u-x)
        left=y-m*x
        right=left+m*(w-1)
        if abs(right-left)>.42*h:continue
        if max(left,right)<.35*h and min(left,right)>-.08*h:side=0
        elif min(left,right)>.65*h and max(left,right)<1.08*h:side=1
        else:continue
        groups[side].append((abs(u-x),left,right))
    if not all(groups):return None
    _,a,b=max(groups[0]);_,c,d=max(groups[1])
    if min(c-a,d-b)<.52*h or max(abs(a-b),abs(c-d))<max(2,h*.055):return None
    quad=np.float32([[0,a],[w-1,b],[w-1,d],[0,c]])
    dst=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
    return cv2.warpPerspective(raw,cv2.getPerspectiveTransform(quad,dst),(w,h),borderMode=cv2.BORDER_REPLICATE)

def sharpen(gray):
    # Limit edge overshoot to local luminance extrema.
    blur=cv2.GaussianBlur(gray,(0,0),1.15)
    high=cv2.addWeighted(gray,2.65,blur,-1.65,0)
    k=np.ones((3,3),np.uint8)
    return np.clip(high,cv2.erode(gray,k),cv2.dilate(gray,k))

def reconstruct(images):
    """2x inverse reconstruction from native samples. Reject duplicate subpixel phases."""
    if len(images)<3:return None
    ref=images[0]
    h,w=ref.shape[:2]
    if h<12 or w<36 or w>850 or h>480:return None
    gray=cv2.cvtColor(ref,cv2.COLOR_BGR2GRAY)
    obs=[]
    phases=[]
    for i,img in enumerate(images):
        ih,iw=img.shape[:2]
        if abs(iw/ih*h/w-1)>.14 or max(iw,ih)>1500:continue
        m=np.eye(2,3,dtype=np.float32)
        if i:
            try:
                g=cv2.cvtColor(cv2.resize(img,(w,h)),cv2.COLOR_BGR2GRAY)
                cc,m=cv2.findTransformECC(gray,g,m,cv2.MOTION_AFFINE,
                   (cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,45,.0001))
            except cv2.error:continue
            if (not np.isfinite(cc) or cc<.82 or np.max(abs(m[:,:2]-np.eye(2)))>.095
                    or abs(m[0,2])>.1*w or abs(m[1,2])>.15*h):continue
        # Convert the reference-to-observation mapping to original pixel centers.
        scale=np.float32([iw/w,ih/h])
        m=m*scale[:,None]
        m[:,2]+=(scale-1)/2
        center=np.float32([(w-1)/2,(h-1)/2])
        phase=(m[:,:2]@center+m[:,2]-center)%1
        if all(np.linalg.norm((phase-p+.5)%1-.5)>.15 for p in phases):phases.append(phase)
        inv=cv2.invertAffineTransform(m)
        inv[:,:]*=2
        inv[:,2]+=.5
        quality=np.where(img.max(2)>=250,.07,1.).astype(np.float32)
        obs.append((img.astype(np.float32),inv,quality,i))
    if len(phases)<3:return None
    size=(w*2,h*2)
    base=cv2.resize(ref,size,interpolation=cv2.INTER_CUBIC).astype(np.float32)
    estimate=base.copy()
    # Robust iterative back-projection. Each residual lives on its own camera grid.
    for step in range(8):
        grad=np.zeros_like(base)
        weight=np.zeros(base.shape[:2],np.float32)
        simulated=cv2.GaussianBlur(estimate,(3,3),.72)
        for image,inv,q,_ in obs:
            original_size=(image.shape[1],image.shape[0])
            pred=cv2.warpAffine(simulated,inv,original_size,flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
            delta=image-pred
            confidence=q/(1+(np.mean(np.abs(delta),axis=2)/32)**2)
            grad+=cv2.warpAffine(delta*confidence[:,:,None],inv,size)
            weight+=cv2.warpAffine(confidence,inv,size)
        estimate=np.clip(estimate+.85*grad/np.maximum(.55,weight)[:,:,None],0,255)
    return estimate.astype(np.uint8),[i for *_,i in obs]

from concurrent.futures import ThreadPoolExecutor
_pool=ThreadPoolExecutor(max_workers=3,thread_name_prefix='plate-retry')

def confident(readings):
    return bool(readings and '?' not in readings[0]['text'] and readings[0]['score']>=.90)


def first_read(raw,region):
    """Decode the original crop once. Saturation makes the implied length unreliable."""
    from regional import logits,decode
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    prob=logits(gray,region)
    readings,slots=decode(prob,region)
    if not confident(readings):return prob,None
    h,w=gray.shape
    band=gray[int(h*(.4 if region=='eg' else .15)):int(h*.9)]
    clip=cv2.resize((band>=249).astype(np.float32),(48,1),interpolation=cv2.INTER_AREA).ravel()
    if max(np.convolve(clip,np.ones(4)/4,'valid'))>.62:return prob,None
    if region=='eg' and len(slots)<5:return prob,None
    readings[0]['view']='Original · high confidence'
    return prob,(readings,slots)


def enhanced_read(raw,corrected,region,preview=None,inspect=None):
    readings,slots=_regional_pass(raw,corrected,region,preview,inspect)
    if region=='ir':
        return check_persian(raw,readings,slots)
    return readings,slots


def _regional_pass(raw,corrected,region,preview=None,inspect=None):
    prior,slots=_initial_read(raw,corrected,region,preview,inspect)
    if confident(prior) or raw.size==0 or (prior and len(slots)!=len(prior[0]['text'])):return prior,slots
    if region=='eg' and (not prior or '?' in prior[0]['text']) and raw.shape[0]<=600 and raw.shape[1]<=1500:
        plane=header_plane(raw)
        if plane is not None:
            trial,_slots=regional_rescue(plane,region,prior,slots,None)
            if trial and trial is not prior:
                trial[0]['view']='Blue header rectification'
                if preview:preview(trial[0]['view'],plane)
                return trial,_slots
    if region=='ir' and (not prior or '?' in prior[0]['text']):
        prior,slots=oblique_read(raw,prior,slots,preview)
    return regional_rescue(raw,region,prior,slots,preview)


def _initial_read(raw,corrected,region,preview=None,inspect=None):
    """Multiple recovery paths, but a single observation per source frame."""
    from regional import regional_read,optical_repair,logits,decode
    from optics import layout_read
    h,w=raw.shape[:2]
    if h<6 or w<16 or raw.std()<2:return [],[]
    initial,early=first_read(raw,region)
    if early is not None:return early
    ranked,slots=regional_read(raw,corrected,region,preview,initial)
    if confident(ranked) or h<12 or w<36 or w>1800 or h>700 or raw.std()<3:return ranked,slots
    first=ranked[0]['text'] if ranked else ''
    if first and '?' not in first and inspect is None:return ranked,slots
    src,_,mask=optical_repair(raw,region)
    gray=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY)
    def evaluate(item):
        name,view=item
        p=logits(view,region)
        if mask is not None and region=='eg':
            guesses,letters=layout_read(src,p,mask)
        else:
            if mask is not None:
                for i,x in enumerate([.14,.245,.36,.48,.58,.69,.82,.92]):
                    if np.any(abs((np.flatnonzero(mask)+2)/48-x)<.085):p[i]=1/p.shape[1]
            guesses,letters=decode(p,region)
        return name,view,guesses[0]['text'] if guesses else '',letters
    # Iran's fixed slots require corroboration from independently transformed views.
    # Egyptian text uses layout-checked deblurring or border geometry.
    attempts=list(candidates(src,mask))
    if region=='eg' and mask is None:
        attempts=[v for v in attempts if 'motion' in v[0]]
    attempts.append(('Edge-limited sharpening',sharpen(gray)))
    rectified=straighten(raw) if mask is None else None
    if rectified is not None:
        plane=cv2.cvtColor(rectified,cv2.COLOR_BGR2GRAY)
        attempts.extend([('Border perspective',plane),('Perspective and sharpening',sharpen(plane))])
    variants=list(_pool.map(evaluate,attempts))
    if inspect:
        for name,view,text,_ in variants:
            if name not in ('Denoised motion inverse','Local contrast boost','Perspective and sharpening'):
                inspect(name,view,text)
    if not first or '?' not in first:return ranked,slots
    # All known positions must agree. A filtered view may only fill a gap.
    if region=='eg':
        from optics import layout_probabilities
        layout=layout_probabilities(src)
        digits,letters=layout.argmax(1)
        if digits+letters!=len(first) or min(layout.max(1))<.75:return ranked,slots
    revised=list(slots)
    methods=[]
    for index,(name,view,text,letters) in enumerate(variants):
        if name not in ('Strong motion inverse','Local illumination removal','Border perspective'):continue
        if name=='Local illumination removal' and mask is None:continue
        other=variants[index+1]
        if len(text)!=len(first) or len(other[2])!=len(first):continue
        if any(c!='?' and (a not in ('?',c) or b not in ('?',c)) for c,a,b in zip(first,text,other[2])):continue
        for j,c in enumerate(first):
            if c!='?' or text[j]=='?' or text[j]!=other[2][j]:continue
            if any(len(v[2])==len(first) and v[2][j] not in ('?',text[j]) for v in variants):continue
            confidence=min(letters[j][1],other[3][j][1])
            if confidence<(.90 if region=='eg' else .98):continue
            if region=='eg' and text[j].isdigit()!=(j<digits):continue
            if region=='ir' and mask is None and not any(
                len(v[2])==len(first) and v[2][j]==text[j] for k,v in enumerate(variants)
                if k not in (index,index+1)):continue
            revised[j]=(text[j],confidence)
            methods.append(name)
    if not methods:return ranked,slots
    value=''.join(c if c!='?' else revised[j][0] if revised[j]!=slots[j] else '?' for j,c in enumerate(first))
    score=float(np.prod([p for c,(_,p) in zip(value,revised) if c!='?']))
    choice=dict(text=value,score=score,view=' + '.join(dict.fromkeys(methods)))
    return [choice]+[v for v in ranked if v['text']!=value],revised

def review_union(result,extra):
    """Complementary positions for inspection. Never used to update watchlist results."""
    if not result or not extra:return None
    a,b=result['text'],extra[0]['text']
    if len(a)!=len(b) or any(c!=d and '?' not in (c,d) for c,d in zip(a,b)):return None
    text=''.join(d if c=='?' else c for c,d in zip(a,b))
    if text==a or text==b:return None
    return text


def fuse_track(track,images,folder,reader):
    """Keep SR hypotheses outside automated matches. Record exactly which frames agree."""
    result=track.get('result')
    if result and '?' not in result['text'] and result['score']>=.90:return
    sr=reconstruct(images)
    if sr is None:return
    image,indices=sr
    name=f"{track['number']}-sr.png"
    if not cv2.imwrite(str(folder/name),image):raise OSError('Cannot save reconstructed plate')
    frames=[track['views'][k]['frame'] for k in indices]
    guesses,_=reader(image)
    data=track['superres']=dict(crop=f'/media/{folder.name}/{name}',frames=frames,readings=guesses)
    original=track.get('result')
    if not guesses or not original:return
    base=original['text']
    extra=guesses[0]['text']
    if len(base)!=len(extra):
        data['warning']='Different reading lengths'
        return
    details=[]
    for j,(a,b) in enumerate(zip(base,extra)):
        if b=='?' or a==b:continue
        agreeing=[];dissent=[]
        for v in track['views']:
            if not v['readings']:continue
            value=v['readings'][0]['text']
            if len(value)!=len(base) or value[j]=='?':continue
            (agreeing if value[j]==b else dissent).append(v['frame'])
        details.append(dict(position=j+1,char=b,agree=agreeing,disagree=dissent))
    data['evidence']=details
    candidate=review_union(original,guesses)
    if candidate and all(len(e['agree'])>=2 and len(e['agree'])>len(e['disagree']) for e in details):
        data['candidate']=candidate
    if any(e['disagree'] for e in details):
        data['warning']='Conflicting source frames'


def regional_rescue(raw,region,prior,slots,preview=None):
    """Require stable glyphs across color, geometry and sharpening changes."""
    from regional import logits,positions,FA,EG
    from optics import layout_probabilities
    from collections import Counter
    h,w=raw.shape[:2]
    if h<13 or w<40 or h>600 or w>1500 or not 1.4<=w/h<=6:return prior,slots
    first=prior[0]['text'] if prior else ''
    if first and '?' not in first:return prior,slots
    if region=='eg':
        layout=layout_probabilities(raw)
        digits,letters=map(int,layout.argmax(1))
        if not (1<=digits<=4 and 1<=letters<=3 and min(layout.max(1))>=.8):return prior,slots
        n=digits+letters
    else:n=8
    if first and len(first)!=n:return prior,slots
    g=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    def candidates():
        yield 'Original',g
        for i in range(3):yield 'Color channel',raw[:,:,i]
        for top,bottom in [(0,.92),(.08,1),(.05,.94)]:
            yield 'Border adjustment',g[round(h*top):round(h*bottom)]
        for slope in (-.2,-.1,.1,.2):
            mat=np.float32([[1,0,0],[slope*h/w,1,-slope*h/2]])
            yield 'Tilt correction',cv2.warpAffine(g,mat,(w,h),borderMode=cv2.BORDER_REPLICATE)
        blur=cv2.GaussianBlur(g,(0,0),max(1,w*.012))
        for amount in (1.,2.):yield 'Edge sharpening',cv2.addWeighted(g,1+amount,blur,-amount,0)
    def evaluate(pair):
        name,view=pair
        rows=positions(logits(view,region),region)
        if len(rows)!=n:return None
        alphabet=EG if region=='eg' else FA
        chars=[]
        for i,row in enumerate(rows):
            c=alphabet[int(row.argmax())]
            is_digit=i<digits if region=='eg' else i!=2
            chars.append((c,float(row.max())) if is_digit==c.isdigit() else ('?',0.))
        return name,view,chars
    variants=[v for v in _pool.map(evaluate,candidates()) if v]
    if len(variants)<6:return prior,slots
    revised=[]
    for i in range(n):
        if first and first[i]!='?':
            revised.append((first[i],slots[i][1]))
            continue
        votes=[(name,q,p) for name,_,chars in variants for q,p in [chars[i]] if p>=(.80 if region=="ir" else .85)]
        if not votes:
            revised.append(('?',0.));continue
        c,count=Counter(q for _,q,_ in votes).most_common(1)[0]
        support=[(name,p) for name,q,p in votes if q==c]
        if (count>=6 and count>=.6*len(variants) and len(set(name for name,_ in support))>=3
                and not any(q!=c and p>.93 for _,q,p in votes)):
            revised.append((c,float(np.median([p for _,p in support]))))
        else:revised.append(('?',0.))
    # The Egyptian alphabet model lacks ظ. A newly inferred ط cannot resolve the dot.
    if region=='eg':
        revised=[('?',0.) if c=='ط' and (not first or first[i]=='?') else (c,p)
                 for i,(c,p) in enumerate(revised)]
    text=''.join(c for c,_ in revised)
    # A missing letter field stays masked. Do not infer letters from a location or a number.
    digits_only=region=='eg' and not first and digits==4 and text[:4].isdigit() and text[4:]=='?'*letters
    if not digits_only and (text==first or len(text.replace('?',''))<max(2,n-2) or not any(c.isalpha() for c in text) or not any(c.isdigit() for c in text)):
        return prior,slots
    if not any(all(c=='?' or (q==c and p>=.75) for (q,p),c in zip(chars,text)) for _,_,chars in variants):
        return prior,slots
    def support(v):
        return sum(p for (q,p),c in zip(v[2],text) if c==q)
    method,image,_=max(variants,key=support)
    if preview:preview('Regional agreement · '+method,image)
    score=float(np.prod([p for c,p in revised if c!='?']))
    return [dict(text=text,score=score,view='Regional agreement · '+method,needsReview=True)]+prior,revised


def oblique_plate(raw):
    """Estimate a dominant slant from parallel long edges, without fabricating corners."""
    h,w=raw.shape[:2]
    if w<70 or h<34 or w/h>2.65:return None
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    lines=cv2.HoughLinesP(cv2.Canny(gray,40,115),1,np.pi/360,max(10,w//5),minLineLength=.46*w,maxLineGap=.10*w)
    if lines is None:return None
    slopes=[(v-y)/(u-x) for x,y,u,v in lines.reshape(-1,4).astype(float) if abs(u-x)>.43*w and .24*h<abs((v-y)*w/(u-x))<.84*h]
    if len(slopes)<3:return None
    family=max(([q for q in slopes if abs(q-m)<.085] for m in slopes),key=len)
    if len(family)<3 or len(family)<.4*len(slopes):return None
    m=float(np.median(family))
    height=round(h-abs(m)*w)
    if height<15 or not 1.65<w/height<5.8:return None
    offset=(h-height-m*w)*.5
    return cv2.warpAffine(raw,np.float32([[1,0,0],[m,1,offset]]),(w,height),
                          flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)


def oblique_read(raw,prior,slots,preview):
    """A slanted Iranian plate has eight known slots and one letter at index 2."""
    from regional import logits,decode
    from collections import defaultdict
    if raw.shape[1]>1500 or raw.shape[0]>800:return prior,slots
    if prior and prior[0]['text'].count('?')>3:return prior,slots
    plane=oblique_plate(raw)
    if plane is None:return prior,slots
    h,w=plane.shape[:2]
    x=np.linspace(0,1,w)
    y=np.tile(np.arange(h,dtype='f')[:,None],(1,w))
    votes=defaultdict(list)
    for factor in (.7,.8,.9,1.,1.1,1.2,1.3):
        xp=(x*factor/(1+(factor-1)*x)*(w-1)).astype(np.float32)
        view=cv2.remap(plane,np.tile(xp,(h,1)),y,cv2.INTER_LINEAR)
        for margin in (0,.1,.2):
            pad=round(h*margin)
            image=cv2.copyMakeBorder(view,pad,pad,0,0,cv2.BORDER_REPLICATE)
            guesses,chars=decode(logits(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY),'ir'),'ir',.82)
            if guesses and '?' not in guesses[0]['text']:
                votes[guesses[0]['text']].append((factor,guesses[0]['score'],chars,image))
    if len(votes)!=1:return prior,slots
    text,group=next(iter(votes.items()))
    if len(group)<4 or len(set(v[0] for v in group))<2:return prior,slots
    if prior and any(c not in ('?',d) for c,d in zip(prior[0]['text'],text)):return prior,slots
    _,_,letters,best=max(group,key=lambda v:v[1])
    if preview:preview('Oblique plate correction',best)
    return [dict(text=text,score=float(np.median([v[1] for v in group])),view='Oblique plate correction',needsReview=True)]+prior,letters


def header_plane(raw):
    h,w=raw.shape[:2]
    if h<25 or w<55:return None
    hsv=cv2.cvtColor(raw,cv2.COLOR_BGR2HSV)
    blue=cv2.inRange(hsv,(84,50,38),(133,255,255))
    yy,xx=np.nonzero(blue[:int(h*.55)])
    if len(xx)<.05*w*h:return None
    xs=np.arange(w)
    depth=(np.where(blue[:int(h*.6)]>0,np.arange(int(h*.6))[:,None],0)).max(0)
    ok=depth>.08*h
    for _ in range(3):
        if ok.sum()<.5*w:return None
        slope,b=np.polyfit(xs[ok],depth[ok],1)
        top=xs*slope+b
        ok=(depth>.08*h)&(np.abs(depth-top)<.04*h)
    if abs(slope*w)>.42*h or min(top)<.035*h or max(top)>.56*h:return None
    height=min(h-top.max(),h*.72)
    if height<.4*h:return None
    y=top[None,:]+(np.arange(h)[:,None]/h-.31)*height/.69
    return cv2.remap(raw,np.tile(xs.astype('f'),(h,1)),y.astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)


def check_persian(raw,readings,slots):
    """Corroborate uncertain Persian symbols with a second spatial reader and a local ۲/۳ check."""
    from regional import session
    h,w=raw.shape[:2]
    if h<14 or w<48 or not 2.35<=w/h<=5.7 or h>550 or w>1600:return readings,slots
    text=readings[0]['text'] if readings else '?'*8
    if len(text)!=8 or (readings and len(slots)!=8):return readings,slots
    if '?' not in text and all(p>=.985 or c not in '۲۳' for c,p in slots):return readings,slots
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    if gray.std()<8:return readings,slots
    # Reject runs of saturated columns. Any glare masks found upstream stay intact.
    strip=gray[round(.18*h):round(.87*h)]
    frac=cv2.resize((strip>=249).astype('f'),(48,1),interpolation=cv2.INTER_AREA).ravel()
    if np.median(frac)<.42 and np.convolve(frac,np.ones(4)/4,'valid').max()>.72:
        return readings,slots
    def soft(x):
        e=np.exp(x-x.max(1,keepdims=True))
        return e/e.sum(1,keepdims=True)
    x=cv2.resize(gray,(128,32),interpolation=cv2.INTER_AREA).astype('f')
    x=(x-x.mean())/max(x.std(),12.)
    model=session('ir-review')
    logits=np.stack([model.run(None,{'image':np.roll(x,(dy,dx),(0,1))[None,None]})[0][0].T
                     for dx,dy in ((0,0),(1,0),(-1,0),(0,1),(0,-1))])
    mean=soft(logits.mean(0))
    agreement=np.mean([soft(a) for a in logits],0)
    pair={}
    if any(c in '۲۳' for c in text) or any(i in (2,3) for i in mean.argmax(1)):
        g=cv2.resize(gray,(160,40),interpolation=cv2.INTER_AREA).astype('f')
        patches=np.stack([g[:,i-15:i+15] for i in (23,40,77,94,111,132,145)])
        patches=(patches-patches.mean((1,2),keepdims=True))/np.maximum(10,patches.std((1,2),keepdims=True))
        local=session('ir-pair')
        scores=np.mean([soft(local.run(None,{'image':np.roll(patches,shift,2)[:,None]})[0])
                        for shift in (0,-1,1)],0)
        pair=dict(zip((0,1,3,4,5,6,7),scores))
    update=resolve_farsi(text,slots,mean,agreement,pair)
    current=update if update is not None else [(c,prob if c!='?' else 0.) for c,(_,prob) in zip(text,slots)]
    if pair and len(current)==8:
        revised=refine_digits(current,agreement,pair,persian_detail(gray,soft))
        if revised!=current:update=revised
    margin=check_margin(raw,text)
    if margin is not None:update=margin
    if update is None or ''.join(c for c,_ in update)==text:return readings,slots
    value=''.join(c for c,_ in update)
    score=float(np.prod([v for c,v in update if c!='?']))
    result=dict(text=value,score=score,view='Persian character verification',needsReview=True)
    return [result]+[r for r in readings if r['text']!=value],update


def resolve_farsi(text,slots,mean,agreement,pair):
    from regional import FA
    output=[]
    for i,c in enumerate(text):
        prob=slots[i][1] if c!='?' else 0.
        k=int(mean[i].argmax())
        alt=FA[k]
        sure=float(mean[i,k])
        stable=float(agreement[i,k])
        patch=pair.get(i)
        if alt.isdigit()!=(i!=2):
            output.append((c,prob))
            continue
        if c=='?' and sure>=.82 and stable>=.75:
            if alt in '۱۷' and stable<.95:
                output.append((c,prob))
                continue
            if alt not in '۲۳' or (patch is not None and ((patch[k-2]>=.95 and sure>=.90) or (patch[k-2]>=.65 and sure>=.96))):
                c,prob=alt,stable
        elif c in '۲۳' and alt in '۲۳' and alt!=c and patch is not None:
            if patch[k-2]>=.65 and sure>=.55 and stable>.53 and prob<.96:
                c,prob=alt,min(stable,float(patch[k-2]))
            elif sure>.65 and patch[k-2]>.45:
                c,prob='?',0.
        elif c in '۲۳' and c==alt and patch is not None and patch[3-k]>.75 and stable<.85:
            c,prob='?',0.
        output.append((c,prob))
    value=''.join(c for c,_ in output)
    if value==text or value.count('?')>2 or (not slots and '?' in value):return None
    return output


def glyphs(gray):
    # Segment ink at the glyph level. Reject joined letters and border fragments.
    g=cv2.resize(gray,(320,80),interpolation=cv2.INTER_CUBIC)
    blur=cv2.GaussianBlur(g,(3,3),0)
    bw=cv2.adaptiveThreshold(blur,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,41,max(2.,.12*g.std()))
    _,labels,stats,_=cv2.connectedComponentsWithStats(bw)
    slots=(46,80,154,188,222,264,292)
    out={}
    for idx,(x,y,w,h,area) in enumerate(stats[1:],1):
        if not (10<=w<=36 and 22<=h<=61 and .29<=w/h<=.98 and 20<=y+h/2<=62 and area>=.19*w*h):continue
        i=min(range(7),key=lambda j:abs(slots[j]-x-w/2))
        if abs(slots[i]-x-w/2)>13 or (i in out and out[i][0]>=area):continue
        mask=(labels[y:y+h,x:x+w]==idx).astype('f')
        out[i]=(area,cv2.resize(mask,(20,28),interpolation=cv2.INTER_AREA))
    return {i:v for i,(_,v) in out.items()}


def persian_detail(gray, soft):
    """Compare higher-resolution windows with separately segmented ink."""
    from regional import session
    g=cv2.resize(gray,(240,56),interpolation=cv2.INTER_AREA).astype('f')
    x=np.stack([g[:,i-20:i+20] for i in (36,60,115,142,168,198,218)])
    x=(x-x.mean((1,2),keepdims=True))/np.maximum(10,x.std((1,2),keepdims=True))
    model=session('ir-crown')
    local=np.mean([soft(model.run(None,{'image':np.roll(x,shift,2)[:,None]})[0])
                   for shift in (0,-2,2)],0)
    masks=glyphs(gray)
    ink=np.zeros((7,1,28,20),'f')
    for i,v in masks.items():ink[i,0]=v
    shapes=soft(session('ir-ink').run(None,{'image':ink})[0])
    return {j:(local[i],shapes[i] if i in masks else None)
            for i,j in enumerate((0,1,3,4,5,6,7))}


def refine_digits(slots,agreement,pair,detail):
    output=list(slots)
    for i,(wide,ink) in detail.items():
        c,p=slots[i]
        if c not in '۲۳?' or i not in pair:continue
        j=int(wide[:2].argmax()) if c=='?' else 3-int(c)
        small=float(pair[i][j])
        large=float(wide[j])
        shape=float(ink[j]) if ink is not None else 0.
        seq=float(agreement[i,j+2])
        if c=='?':
            allow=seq>=.60 and min(small,large)>=.65 and max(small,large)>=.75
        else:
            allow=(min(small,large)>=.8 and shape>=.8 or
                   p<.96 and shape>=.87 and seq>=.32 and small>=.35 and large>=.32 or
                   p<.96 and seq>=.56 and min(small,large)>=.65)
        if allow:
            output[i]=('۲۳'[j],min(.89,(small+large+max(shape,seq))/3))
    return output


def check_margin(raw,text):
    """Require matching complete reads at two trims before moving a slot boundary."""
    from regional import logits,decode
    if text.count('?')<2 or text.count('?')>4:return None
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    for side in (0,1):
        candidates=[]
        for frac in (.09,.15):
            n=round(gray.shape[1]*frac)
            part=gray[:,:-n] if side else gray[:,n:]
            guesses,slots=decode(logits(part,'ir'),'ir')
            if not guesses or '?' in guesses[0]['text'] or guesses[0]['score']<.8:break
            candidates.append((guesses[0]['text'],slots))
        if len(candidates)==2 and candidates[0][0]==candidates[1][0]:
            value=candidates[0][0]
            aligned=sum(a==b for a,b in zip(text,value))
            if aligned>=3 or any(text[i:i+3] in value for i in range(6)):
                return candidates[0][1]
    return None
