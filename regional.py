"""Country-specific readers. Positions follow the physical left-to-right order."""
import hashlib
import sys
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from regional_data import FA,EG

DIGESTS={'eg': 'b062891f619f4fff1c8a49c70c3fc21886b9d801adbb4b4bd732d74a0fa5bbd1', 'ir-difficult': 'd6b8a89f2a0c75ac7a123b00a60154f3bba56361dfe750b8e77062df41df08c6', 'ir': '005e322ec58ab70eb348263b2c7e04eee54f1c8bac9d4794c2f912956ab1cd01', 'eg-difficult': '53023260290199dae0d5aab32d68bdf1492baa1fc716da24478059bcae2f512d'}

DIGESTS.update({'eg-optics': '04769c8847d6e827185d32dae236983bc91eedf71151d6b510e1dc33c89edf96', 'ir-optics': '747a1082f5c178be07cfc667d378d07a0bf3dec2d7e319331a108ee6c3cbba59', 'eg-layout': '7fe2be6941d7658d2c8023cffd94c1868cfcb8aff9b67dfc62a3a7b5bd99782d'})

DIGESTS.update({'ir-pair': '91b2848b3ca8605e2a0ca0ae3e286b48ca49282624bcb001cc39a8ce363a8001', 'ir-review': '3ce761396ce078e48165d137b87b15bdcfd3b8689934addbdd3a0ec5deece662'})

DIGESTS.update({'ir-ink': '827bbef2da37de5ca857c20e97ea4019cf0ace552a9a777166472ae95308af36', 'ir-crown': '1dcb7ea41d4830ee8426adf640d63f63db6aa726f0bc5736c2717ac5ad8da4e3'})

@lru_cache(maxsize=11)
def session(region):
    import onnxruntime as ort
    model=(Path(sys.prefix)/'plate-models'/(region+'.onnx')).read_bytes()
    if hashlib.sha256(model).hexdigest()!=DIGESTS[region]:
        raise ValueError('Invalid regional model checksum')
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=1
    return ort.InferenceSession(model,opt,providers=['CPUExecutionProvider'])

def quality_flags(gray):
    small=cv2.resize(gray,(160,48),interpolation=cv2.INTER_AREA)
    lo,hi=np.percentile(small,[3,97])
    flags=[]
    if gray.shape[0]<24 or gray.shape[1]<90:flags.append('Small crop')
    if hi-lo<75:flags.append('Low contrast')
    if np.median(small)<70:flags.append('Low light')
    if (small>=250).mean()>.09:flags.append('Clipped highlights')
    if (small<=5).mean()>.18:flags.append('Clipped shadows')
    noise=np.median(cv2.absdiff(small,cv2.medianBlur(small,3)))
    if noise>5:flags.append('Noise or fine detail')
    if cv2.Laplacian(small,cv2.CV_32F).std()<max(7,small.std()*.35):flags.append('Soft edges')
    return flags

def views(raw,corrected):
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    flags=quality_flags(gray)
    yield gray
    if corrected is not None and not np.array_equal(raw,corrected):
        yield cv2.cvtColor(corrected,cv2.COLOR_BGR2GRAY)
    if 'Noise or fine detail' in flags:
        yield cv2.bilateralFilter(gray,5,24,3)
    if 'Low contrast' in flags or 'Low light' in flags:
        lo,hi=np.percentile(gray,[2,98])
        yield np.clip((gray.astype(np.float32)-lo)*235/max(hi-lo,8)+10,0,255).astype(np.uint8)
    if 'Clipped highlights' in flags or 'Clipped shadows' in flags:
        bg=cv2.GaussianBlur(gray,(0,0),max(2,min(30,len(gray)/4)))
        yield cv2.divide(gray,np.maximum(12,bg),scale=155)
    if 'Small crop' in flags:
        yield cv2.resize(gray,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
    if 'Soft edges' in flags:
        yield cv2.addWeighted(gray,1.85,cv2.GaussianBlur(gray,(0,0),1.3),-.85,0)
    if 60<=gray.shape[1]<=900 and len(gray)>=12:
        from restoration import motion_kernel,wiener
        k=motion_kernel(gray)
        if k:
            yield cv2.cvtColor(wiener(raw,k[1],k[2]),cv2.COLOR_BGR2GRAY)

def logits(gray,region):
    if region=='eg':gray=gray[int(len(gray)*.31):]
    x=cv2.resize(gray,(128,32),interpolation=cv2.INTER_AREA).astype(np.float32)
    x=(x-x.mean())/max(12.,float(x.std()))
    pred=np.mean([session(k).run(None,{'image':x[None,None]})[0][0].T for k in (region,region+'-difficult')],axis=0)
    e=np.exp(pred-pred.max(1,keepdims=True))
    return e/e.sum(1,keepdims=True)

def positions(probs,region):
    if region=='ir':return probs
    groups=[]
    last=-1
    for row in probs:
        c=int(row.argmax())
        if c!=len(EG):
            if last==c:
                if row[c]>groups[-1][c]:groups[-1]=row
            else:groups.append(row)
        last=c
    return groups

def decode(probs,region,cut=.80):
    alphabet=FA if region=='ir' else EG
    rows=positions(probs,region)
    if region=='eg' and not 3<=len(rows)<=7:return [],[]
    slots=[]
    for i,row in enumerate(rows):
        k=int(row.argmax())
        c=alphabet[k]
        p=float(row[k])
        if region=='ir' and c.isdigit()==(i==2):p=0.
        slots.append((c,p))
    if region=='eg':
        shape=''.join('D' if c.isdigit() else 'L' for c,p in slots)
        if 'LD' in shape or not 1<=shape.count('D')<=4 or not 1<=shape.count('L')<=3:return [],[]
    text=''.join(c if p>=cut else '?' for c,p in slots)
    visible=[p for c,p in slots if p>=cut]
    if len(visible)<max(2,len(slots)//2):return [],[]
    return [dict(text=text,score=float(np.prod(visible)),view='Regional OCR')],slots

def previous_read(raw,corrected,region):
    if raw.shape[0]<6 or raw.shape[1]<16 or raw.std()<2:return [],[]
    raw,notes,glare=optical_repair(raw,region)
    if glare is not None and region=='eg':
        return [],[]
    if notes:corrected=None
    outputs=[logits(g,region) for g in views(raw,corrected)]
    merged=outputs[0]*.55+np.mean(outputs,axis=0)*.45
    if glare is not None:
        for i,center in enumerate([.14,.245,.36,.48,.58,.69,.82,.92]):
            if any(abs((j+2)/48-center)<.085 for j in np.flatnonzero(glare)):
                merged[i]=1/merged.shape[1]
    ranked,slots=decode(merged,region)
    if ranked and notes:ranked[0]['view']+=' · '+', '.join(notes)
    if not ranked:return [],[]
    for prob in ([] if glare is not None else [outputs[0],merged]):
        alt,_=decode(prob,region,.5)
        if alt and alt[0]['text'] not in [r['text'] for r in ranked]:
            alt[0]['view']='Lower threshold · verify'
            ranked.extend(alt)
    return ranked,slots

def regional_read(raw,corrected,region,preview=None,initial=None):
    if raw.shape[0]<6 or raw.shape[1]<16 or raw.std()<2:return [],[]
    raw,notes,glare=optical_repair(raw,region)
    from optics import deblur,highlight_view,layout_read
    if notes:initial=None
    if notes:corrected=None
    outputs=[initial if i==0 and initial is not None else logits(g,region)
             for i,g in enumerate(views(raw,corrected))]
    merged=outputs[0]*.55+np.mean(outputs,axis=0)*.45
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    prior=merged.copy()
    if glare is None and region=='eg':
        # Very bright plates may clip across the whole background. Check for
        # a contiguous fully saturated stripe inside the text, away from margins.
        h=len(gray)
        strip=gray[int(.4*h):int(.9*h)]
        sat=cv2.resize((strip>=249).astype(np.float32),(48,1),interpolation=cv2.INTER_AREA).ravel()
        stripe=np.convolve(sat,np.ones(4)/4,'valid')>.985
        if stripe[4:-4].any() and np.median(sat)>=.6:
            glare=stripe
    def special(g):
        if region=='eg':g=g[int(len(g)*.31):]
        x=cv2.resize(g,(128,32),interpolation=cv2.INTER_AREA).astype(np.float32)
        x=(x-x.mean())/max(12.,float(x.std()))
        pred=session(region+'-optics').run(None,{'image':x[None,None]})[0][0].T
        e=np.exp(pred-pred.max(1,keepdims=True))
        return e/e.sum(1,keepdims=True)
    if glare is not None:
        highlights=highlight_view(raw)
        if preview:preview('Highlight contrast',highlights)
        merged=.25*merged+.55*special(gray)+.20*special(highlights)
        if region=='eg':return layout_read(raw,merged,glare)
    else:
        repaired=deblur(raw)
        if repaired is not None:
            merged=.25*merged+.30*special(gray)+.45*logits(repaired,region)
            if preview:preview('Directional deblurring',repaired)
            notes.append('Directional deblurring')
        else:
            merged=.62*merged+.38*special(gray)
    if glare is not None:
        for i,center in enumerate([.14,.245,.36,.48,.58,.69,.82,.92]):
            if any(abs((j+2)/48-center)<.085 for j in np.flatnonzero(glare)):
                merged[i]=1/merged.shape[1]
    if region=='ir':
        # Keep reliable original evidence lost under an estimated filter.
        if glare is None:
            reliable=(prior.max(1)>=.8)&(prior.argmax(1)==merged.argmax(1))&(merged.max(1)>.59)
            preserve=reliable & (prior.max(1)>merged.max(1))
            merged[preserve]=prior[preserve]
            if merged.max(1).min()<.8:
                # Horizontal registration jitter is correlated, not separate frame evidence.
                shift=max(1,round(gray.shape[1]*.016))
                pad=cv2.copyMakeBorder(gray,0,0,shift,shift,cv2.BORDER_REPLICATE)
                opinions=[logits(pad[:,off:off+gray.shape[1]],region) for off in (0,2*shift)]
                mean=(opinions[0]+opinions[1]+merged)/3
                stable=(mean.max(1)>=.81)&(merged.max(1)<.8)&(mean.argmax(1)==merged.argmax(1))
                merged[stable]=mean[stable]
                from optics import verify_positions
                verify_positions(gray,prior,merged)
        else:
            # Retain visible positions on either side of the saturated band.
            visible=(merged.max(1)>.68)&(merged.argmax(1)==prior.argmax(1))&(prior.max(1)>.85)
            merged[visible]=(prior[visible]+merged[visible])/2
    elif glare is None:
        old,_=decode(prior,region)
        current,_=decode(merged,region)
        if old and '?' not in old[0]['text'] and (not current or '?' in current[0]['text']) and (old[0]['score']>.86 or not current):
            merged=prior
    ranked,slots=decode(merged,region)
    if ranked and glare is None:
        original,_=decode(prior,region)
        if not original and '?' in ranked[0]['text']:
            # With no original sequence, require strong local scores before publishing a fragment.
            ranked,slots=decode(merged,region,.91)
        elif original and region=='ir' and '?' in ranked[0]['text']:
            # Do not displace an uncertain gap with a weak new symbol.
            for i,(a,b) in enumerate(zip(original[0]['text'],ranked[0]['text'])):
                if a=='?' and b!='?' and merged[i].max()<.9:
                    merged[i]=prior[i]
            ranked,slots=decode(merged,region)
    if ranked and notes:ranked[0]['view']+=' · '+', '.join(notes)
    if not ranked:return [],[]
    for prob in ([] if glare is not None else [outputs[0],merged]):
        alt,_=decode(prob,region,.5)
        if alt and alt[0]['text'] not in [r['text'] for r in ranked]:
            alt[0]['view']='Lower threshold · verify'
            ranked.extend(alt)
    return ranked,slots

def reader_for(region):
    if region not in ('ir','eg'):raise ValueError('Choose a supported plate layout')
    def reader(raw):
        from intensive import enhanced_read
        return enhanced_read(raw,None,region)
    reader.region=region
    return reader


def optical_repair(image,region):
    """Correct measurable lighting gradients and triangular border padding only."""
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    h,w=gray.shape
    notes=[]
    if h<8 or w<24:return image,notes,None
    quad=padded_edges(gray)
    if quad is not None:
        m=cv2.getPerspectiveTransform(quad,np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]))
        image=cv2.warpPerspective(image,m,(w,h),borderMode=cv2.BORDER_REPLICATE)
        gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
        notes.append('Padded border correction')
    # Find dark wedges outside an otherwise illuminated quadrilateral.
    if np.mean(gray[0]<5)>.25 and np.mean(gray[-1]<5)>.25:
        y,x=np.where(gray>8)
        if len(x)>w*h*.50:
            hull=cv2.convexHull(np.column_stack((x,y)).astype(np.int32))
            poly=cv2.approxPolyDP(hull,.015*cv2.arcLength(hull,True),True)
            if len(poly)==4:
                a,b,c,d=sorted(poly[:,0].tolist())
                tl,bl=sorted([a,b],key=lambda p:p[1])
                tr,br=sorted([c,d],key=lambda p:p[1])
                if min(tr[0]-tl[0],br[0]-bl[0])>.85*w and min(bl[1]-tl[1],br[1]-tr[1])>.46*h:
                    m=cv2.getPerspectiveTransform(np.float32([tl,tr,br,bl]),np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]))
                    image=cv2.warpPerspective(image,m,(w,h),borderMode=cv2.BORDER_REPLICATE)
                    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
                    notes.append('Border rectification')
    strip=gray[int(h*(.4 if region=='eg' else .15)):int(h*.9)]
    clip=cv2.resize((strip>=249).astype(np.float32),(48,1),interpolation=cv2.INTER_AREA).ravel()
    # Local saturation over a character can collapse variable-length Egyptian numbers.
    glare=(np.convolve(clip,np.ones(4)/4,'valid')>.72)
    if region=='eg' and np.median(clip)<.6:
        glare|=np.convolve(clip,np.ones(4)/4,'valid')>.62
    if glare.any() and np.median(clip)<(.6 if region=='eg' else .42):
        notes.append('Glare across text')
    else:glare=None
    envelope=np.array([np.percentile(a,87) for a in np.array_split(strip,12,axis=1)])
    centers=(np.arange(12)+.5)/12
    slope,base=np.polyfit(centers,envelope,1)
    if abs(slope)>70 and np.std(envelope-(slope*centers+base))<abs(slope)*.2:
        gain=185/np.clip(base+slope*np.linspace(0,1,w),25,255)
        image=np.clip(image*gain[None,:,None],0,255).astype(np.uint8)
        notes.append('Lighting gradient correction')
    return image,notes,glare


def padded_edges(gray):
    """Fit converging boundaries where a camera export extends the edge pixels."""
    h,w=gray.shape
    if h<18 or w<36:return None
    ends=[]
    for side in (gray,gray[::-1]):
        runs=(np.abs(side[:h//2].astype(np.int16)-side[0])<=1)
        depths=np.cumprod(runs,axis=0).sum(0)-1
        x=np.linspace(0,1,w)
        valid=depths<.4*h
        if valid.sum()<w*.75:return None
        for i in range(3):
            slope,base=np.polyfit(x[valid],depths[valid],1)
            valid=np.abs(depths-(slope*x+base))<max(1.7,h*.04)
            if valid.sum()<w*.68:return None
        if abs(slope)<.064*h or min(base,slope+base)<-2:return None
        ends.append(np.clip([base,slope+base],0,h*.35))
    top,bottom=ends
    if (top[0]-top[1])*(bottom[0]-bottom[1])<=0:return None
    return np.float32([[0,top[0]],[w-1,top[1]],[w-1,h-1-bottom[1]],[0,h-1-bottom[0]]])
