"""Paired tests on detected crops, separate from frame-level localization accuracy."""
from collections import Counter
from pathlib import Path
import json
import cv2
import numpy as np
from benchmark import iou
from vision import evidence,detect
from pipeline import enhance,prepare_crop
from tracks import composite,quality,supported_recovery
from restoration import read_crop
import sys


def prepared(folder):
    data=Path('.bench')/folder
    cache=data/'cache'
    cache.mkdir(exist_ok=True)
    for f in sorted(data.glob('*.txt')):
        _,x,y,w,h,g=f.read_text().strip().split(maxsplit=5)
        x,y,w,h=map(int,(x,y,w,h))
        out=cache/(f.stem+'.png')
        if not out.exists():
            im=cv2.imread(str(f.with_suffix('.jpg')))
            hits=[d for d in detect(im,enhance(im)[0]) if iou(d['box'],[x,y,x+w,y+h])>=.5]
            if not hits:
                yield None,g
                continue
            a,b,c,e=max(hits,key=lambda d:d['score'])['box']
            cv2.imwrite(str(out),im[b:e,a:c])
        yield cv2.imread(str(out)),g.replace(' ','').upper()


def count(out,truth,text):
    if not text or not text.strip('?'):
        out['abstain']+=1
    elif truth==text:
        out['full']+=1
    elif len(truth)==len(text) and all(c in ('?',t) for c,t in zip(text,truth)):
        out['partial']+=1
        out['partial70']+=int(text.count('?')*10<=3*len(text))
    else:
        out['wrong']+=1


def conditions(x):
    h,w=x.shape[:2]
    yield 'clean',x
    yield 'small',cv2.resize(x,(max(1,round(w*12/h)),12),interpolation=cv2.INTER_AREA)
    yield 'dark',np.clip((x.astype(float)/255)**2*45+np.random.default_rng(2).normal(0,4,x.shape),0,255).astype(np.uint8)
    yield 'blur',cv2.blur(x,(max(3,round(w*.052)),1))


def run(folder):
    from collections import defaultdict
    metrics=defaultdict(Counter)
    for x,gt in prepared(folder):
        metrics['coverage']['total']+=1
        if x is None:continue
        metrics['coverage']['located']+=1
        for label,crop in conditions(x):
            original,_=evidence(crop)
            corrected=prepare_crop(crop)[0]
            after,_=read_crop(crop,corrected,evidence)
            if not original:
                original,_=evidence(corrected)
            for name,guesses in [('before',original),('after',after)]:
                count(metrics[label+'_'+name],gt,guesses[0]['text'] if guesses else '')
        images=[]; rows=[]; previous=[]
        for i,c in enumerate([.22,.5,.78]):
            z=x.copy()
            z[:,int(z.shape[1]*(c-.06)):int(z.shape[1]*(c+.06))]=127
            images.append(z)
            original_symbols=evidence(z)[1]
            if len(original_symbols)>=2: previous.append((i,original_symbols,quality(z)))
            _,symbols=read_crop(z,prepare_crop(z)[0],evidence)
            if len(symbols)>=2:
                rows.append((i,symbols,quality(z)))
        from tracks import recover
        base,_=composite(images,strict=True)
        result=recover(previous,evidence(base)[1] if base is not None else [])
        count(metrics['obstruction_before'],gt,result['text'] if result else '')
        accepted=[]
        med,_=composite(images,accepted)
        m=evidence(med)[1] if med is not None else []
        result=supported_recovery(rows,m,accepted,med)
        count(metrics['moving_obstruction'],gt,result['text'] if result else '')
    return metrics


if __name__=='__main__':
    folder=sys.argv[1] if len(sys.argv)>1 else ''
    results=run(folder)
    print(json.dumps(results,indent=2))
    Path('recovery-'+(folder or 'eu')+'.json').write_text(json.dumps(results,indent=2))
