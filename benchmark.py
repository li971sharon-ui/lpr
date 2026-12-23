"""Evaluate the local models on all 108 EU scenes. Ground truth is evaluation-only."""
import json
from pathlib import Path
import cv2
import numpy as np
from pipeline import enhance
from tracks import quality, composite, recover
from vision import detect, evidence


def iou(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0]))
    h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-w*h)


def run():
    files=sorted(Path('.bench').glob('*.txt'))
    assert len(files)==108,len(files)
    counts=dict(scenes=len(files),labels=0,detections=0,matched=0,full=0,top3=0,
                simulated_first=0,simulated_fused=0,simulated_partial_correct=0,
                simulated_wrong_visible=0,simulated_unreadable=0)
    for label in files:
        im=cv2.imread(str(label.with_suffix('.jpg')))
        truth=[]
        for line in label.read_text().splitlines():
            if not line.strip():
                continue
            _,x,y,w,h,plate=line.strip().split(maxsplit=5)
            x,y,w,h=map(int,(x,y,w,h))
            truth.append(([x,y,x+w,y+h],plate.upper().replace(' ','')))
        counts['labels']+=len(truth)
        for pred in sorted(detect(im,enhance(im)[0]),key=lambda p:-p['score']):
            counts['detections']+=1
            if not truth:
                continue
            box=pred['box']
            gt=max(truth,key=lambda g:iou(g[0],box))
            if iou(gt[0],box)<.5:
                continue
            truth.remove(gt)
            counts['matched']+=1
            x,y,r,b=box
            crop=im[y:b,x:r]
            reads,_=evidence(crop)
            guesses=[a['text'] for a in reads]
            counts['full']+=int(guesses[:1]==[gt[1]])
            counts['top3']+=int(gt[1] in guesses)
            # Controlled stress test: different 12% vertical occlusions of one detected crop.
            rows=[]
            images=[]
            for i,center in enumerate([.22,.5,.78]):
                v=crop.copy()
                v[:,int(v.shape[1]*(center-.06)):int(v.shape[1]*(center+.06))]=127
                images.append(v)
                guesses,slots=evidence(v)
                if not i:
                    counts['simulated_first']+=int(bool(guesses) and guesses[0]['text']==gt[1])
                if len(slots)>=2:
                    rows.append((i,slots,quality(v)))
            merged,_=composite(images)
            combined=recover(rows,evidence(merged)[1] if merged is not None else [])
            if not combined:
                counts['simulated_unreadable']+=1
            elif combined['text']==gt[1]:
                counts['simulated_fused']+=1
            elif len(combined['text'])==len(gt[1]) and all(c in ('?',t) for c,t in zip(combined['text'],gt[1])):
                counts['simulated_partial_correct']+=1
            else:
                counts['simulated_wrong_visible']+=1
    print(counts)
    Path('benchmark-results.json').write_text(json.dumps(counts,indent=2))
if __name__=='__main__':
    run()
