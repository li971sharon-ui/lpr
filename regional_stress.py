"""Real regional crops, plus separately reported controlled stress tests."""
import hashlib,json
from collections import Counter,defaultdict
import cv2,numpy as np
from regional import regional_read,quality_flags,logits,decode
from regional_data import samples,ROOT
from regional_benchmark import normalize,count
from pipeline import prepare_crop

def stresses(im):
    h,w=im.shape[:2]
    x=im.astype(np.float32)
    def clip(a):return np.clip(a,0,255).astype(np.uint8)
    yield 'low contrast',clip(x*.18+104)
    yield 'focus blur',cv2.GaussianBlur(im,(0,0),max(1.,w*.009))
    yield 'horizontal motion',cv2.blur(im,(max(3,round(w*.043)),1))
    k=max(3,round(w*.028))
    yield 'diagonal motion',cv2.filter2D(im,-1,np.eye(k,dtype=np.float32)/k)
    yield 'low light and noise',clip(x*.20+np.random.default_rng(123).normal(0,5,x.shape))
    yield 'shadow',clip(x*np.linspace(.1,1,w)[None,:,None])
    yield 'glare',clip(x+230*np.exp(-((np.arange(w)/w-.37)*9)**2)[None,:,None])
    yield 'compression',cv2.imdecode(cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,9])[1],1)
    yield 'tiny',cv2.resize(im,(max(16,round(w*12/h)),12),interpolation=cv2.INTER_AREA)
    m=cv2.getPerspectiveTransform(np.float32([[0,0],[w,0],[w,h],[0,h]]),np.float32([[0,.22*h],[w,0],[w,h],[0,.88*h]]))
    yield 'oblique',cv2.warpPerspective(im,m,(w,h),borderMode=cv2.BORDER_REPLICATE)

def measure(r):
    out=defaultdict(Counter)
    def digest(im):return hashlib.sha256(im.tobytes()).digest()
    old=json.loads((ROOT/f'{r}-old-test.json').read_text())
    known=set()
    labels=set()
    for split in ['train','validation']:
        for im,label,_ in samples(r,split):
            known.add(digest(im))
            labels.add(normalize(label))
    seen=set()
    for i,(im,label,_) in enumerate(samples(r,'test')):
        out['data']['original']+=1
        if digest(im) in known or digest(im) in seen or normalize(label) in labels:continue
        labels.add(normalize(label))
        assert old[i][0]==label
        count(out['baseline'],normalize(label),normalize(old[i][1]))
        seen.add(digest(im))
        out['data']['total']+=1
        def evaluate(img,key):
            result,_=regional_read(img,prepare_crop(img)[0],r)
            value=normalize(result[0]['text']) if result else ''
            count(out[key],normalize(label),value)
            return value
        value=evaluate(im,'native')
        for flag in quality_flags(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)):
            count(out['real '+flag],normalize(label),value)
        if (out['data']['total']-1)%(1 if r=='eg' else 5)==0:
            for label2,img in stresses(im):evaluate(img,'simulated '+label2)

    print(r,out['native'],out['data'],flush=True)
    return out

if __name__=='__main__':
    cv2.setNumThreads(1)
    for r in ['eg','ir']:
        results=measure(r)
        with open(f'regional-{r}.json','w') as f:json.dump(results,f,indent=2)
