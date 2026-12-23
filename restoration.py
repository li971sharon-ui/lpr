"""Evidence selection for difficult crops. Synthetic views never count as extra frames."""
from collections import defaultdict
import cv2
import numpy as np


def motion_kernel(gray):
    """Estimate dominant linear smear from displaced, opposite edge responses."""
    h,w=gray.shape
    if h<12 or w<48:
        return None
    work=gray.astype(np.float32)
    best=None
    for axis,length in [(1,w),(0,h)]:
        edge=np.diff(work,axis=axis)
        energy=np.mean(edge**2)
        if energy<4:
            continue
        for k in range(3,min(31,int(w*.10),length//3)+1):
            a,b=(edge[:,:-k],edge[:,k:]) if axis else (edge[:-k],edge[k:])
            anticorr=-float(np.mean(a*b)/energy)
            if anticorr>.13 and (best is None or anticorr>best[0]):
                best=(anticorr,axis,k)
    return best


def wiener(image,axis,k):
    # Regularized inverse with reflected boundaries to avoid wrapping the plate edges.
    x=np.moveaxis(image.astype(np.float32),axis,0)
    x=np.pad(x,((k,k),(0,0),(0,0)),mode='reflect')
    kernel=np.zeros(len(x),np.float32)
    kernel[:k]=1/k
    spectrum=np.fft.rfft(np.roll(kernel,-(k//2)))
    filt=1.025*np.conj(spectrum)/(abs(spectrum)**2+.025)
    result=np.fft.irfft(np.fft.rfft(x,axis=0)*filt[:,None,None],n=len(x),axis=0)
    return np.clip(np.moveaxis(result[k:-k],0,axis),0,255).astype(np.uint8)


def variants(raw,corrected):
    if corrected is not None and not np.array_equal(raw,corrected):
        yield 'Processed',corrected
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    if np.percentile(gray,90)<120:
        lut=np.round(255*np.sqrt(np.arange(256)/255)).astype('uint8')
        yield 'Exposure',cv2.LUT(raw,lut)
    if raw.shape[0]<32:
        yield 'Bicubic',cv2.resize(raw,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
    if raw.shape[1]<=1200:
        kernel=motion_kernel(gray)
        if kernel:
            _,axis,k=kernel
            yield 'Motion correction',wiener(raw,axis,k)


def read_crop(raw,corrected,reader,preview=None,inspect=None):
    """Keep alternative interpretations. Require agreement before promoting a retry."""
    if getattr(reader,'region',None) in ('ir','eg'):
        from intensive import enhanced_read
        return enhanced_read(raw,corrected,reader.region,preview,inspect)
    primary,slots=reader(raw)
    for a in primary:
        a['view']='Original'
    if primary and '?' not in primary[0]['text'] and primary[0]['score']>=.80:
        return primary,slots
    attempts=[slots]
    alternatives=list(primary)
    for name,variant in variants(raw,corrected):
        guesses,symbols=reader(variant)
        attempts.append(symbols)
        for a in guesses:
            if not any(old['text']==a['text'] for old in alternatives):
                alternatives.append(dict(a,view=name))
    # For weak reads only, test a small range of plausible horizontal motion lengths.
    # Retain candidates recurring at neighboring settings. Never count them as source frames.
    if 70<=raw.shape[1]<=1000 and raw.shape[0]>=15:
        gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
        dx,dy=(np.mean(np.abs(np.diff(gray.astype(float),axis=ax))) for ax in (1,0))
        if dx<dy*.95:
            runs=defaultdict(list)
            for k in sorted(set(round(raw.shape[1]*frac) for frac in (.03,.04,.05,.06,.07))):
                guesses,letters=reader(wiener(raw,1,max(k,3)))
                if guesses and '?' not in guesses[0]['text'] and guesses[0]['score']>=.6:
                    runs[guesses[0]['text']].append((guesses[0]['score'],letters))
            stable=[(len(v),sum(p for p,_ in v)/len(v),text,v) for text,v in runs.items() if len(v)>=2]
            if stable:
                _,confidence,reading,run=max(stable)
                candidate=dict(text=reading,score=confidence,view='Motion correction')
                if not any(a['text']==reading for a in alternatives):
                    alternatives.append(candidate)
                if len(slots)==len(reading) and confidence>=.9 and all(c==token or p<.85 for (c,p),token in zip(slots,reading)):
                    return [candidate]+[a for a in alternatives if a['text']!=reading],max(run)[1]
    if len(attempts)<2 or len(slots)<2:
        return alternatives,slots
    valid=[s for s in attempts if len(s)==len(slots)]
    if len(valid)<2:
        return alternatives,slots
    output=[]
    for group in zip(*valid):
        c,p=group[0]
        votes={}
        for token,score in group:
            if score>=.60:
                votes.setdefault(token,[]).append(score)
        if p>=.94:
            output.append((c,p))
        elif votes:
            lead=max(votes,key=lambda x:sum(votes[x]))
            scores=votes[lead]
            if len(scores)>=2 and len(scores)>len(group)/2 and (lead==c or p<.55):
                output.append((lead,float(np.mean(scores))))
            elif p>=.8 and len(votes)==1:
                output.append((c,p))
            else:
                output.append(('?',0.))
        else:
            output.append(('?',0.))
    text=''.join(c if p>=.80 else '?' for c,p in output)
    shown=[p for c,p in output if p>=.80]
    if len(shown)>=2 and (not primary or primary[0]['score']<.65 or '?' in primary[0]['text']):
        # Joint score over retained positions, not an extra probability for repeated filters.
        ranked=dict(text=text,score=float(np.prod(shown)),view='Cross-view reading')
        alternatives=[ranked]+[a for a in alternatives if a['text']!=text]
    return alternatives,output


def pixel_support(stack,median,n):
    """Check that two source images actually contain the strokes in each local region."""
    gray=cv2.cvtColor(median,cv2.COLOR_BGR2GRAY).astype(np.float32)
    h,w=gray.shape
    result=[[] for _ in range(n)]
    for frame,img in stack:
        original=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
        for i in range(n):
            region=np.s_[h//6:h-h//6,int((i+.10)*w/n):int((i+.90)*w/n)]
            a,b=gray[region],original[region]
            if a.size<10 or min(a.std(),b.std())<10:
                continue
            corr=np.mean((a-a.mean())*(b-b.mean()))/(a.std()*b.std())
            if corr>=.78 and np.mean(abs(a-b))<28:
                result[i].append(frame)
    return result


def line_restore(gray, length, angle, regularization=.015):
    """Regularized motion inverse with an antialiased, centered line spread."""
    pad=length+2
    src=cv2.copyMakeBorder(gray,pad,pad,pad,pad,cv2.BORDER_REFLECT_101).astype(np.float32)
    kernel=np.zeros_like(src)
    dist=np.linspace(-(length-1)/2,(length-1)/2,4*length)
    x=dist*np.cos(angle)
    y=dist*np.sin(angle)
    ix,iy=np.floor(x).astype(int),np.floor(y).astype(int)
    for dx in (0,1):
        for dy in (0,1):
            np.add.at(kernel,(iy+dy,ix+dx),(1-abs(x-ix-dx))*(1-abs(y-iy-dy)))
    spec=np.fft.rfft2(kernel/kernel.sum())
    inv=spec.conj()*(1+regularization)/(abs(spec)**2+regularization)
    out=np.fft.irfft2(np.fft.rfft2(src)*inv,s=src.shape)[pad:-pad,pad:-pad]
    return np.clip(out,0,255).astype(np.uint8)


def phone_views(raw):
    """Estimate blur direction from the weaker eigenvector of the text structure tensor."""
    h,w=raw.shape[:2]
    if not (68<=w<=920 and 18<=h<=360):
        return
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    roi=gray[h//5:4*h//5,w//8:7*w//8]
    deriv=np.stack([cv2.Sobel(roi,cv2.CV_32F,*axis).ravel() for axis in ((1,0),(0,1))])
    values,basis=np.linalg.eigh(deriv@deriv.T)
    if values[1]<1 or roi.std()<6:
        return
    from intensive import sharpen
    yield 'Stroke sharpening',sharpen(gray)
    if values[0]>.78*values[1]:
        return
    angle=float(np.arctan2(basis[1,0],basis[0,0]))
    for length in sorted({min(35,max(3,round(w*p))) for p in (.025,.04,.055,.075,.095)}):
        yield 'Directional deblur '+str(length)+' px',line_restore(gray,length,angle)
