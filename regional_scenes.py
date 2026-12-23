"""Evaluate the full detector and Egyptian reader on single-plate test scenes."""
import json,zipfile
from collections import Counter
from pathlib import Path
from regional_data import samples,ROOT,decode,EG
from regional_benchmark import normalize,count
from benchmark import iou
from vision import detect
from pipeline import enhance,prepare_crop
from regional import regional_read

seen={normalize(label) for split in ['train','validation'] for _,label,_ in samples('eg',split)}
out=Counter()
with zipfile.ZipFile(ROOT/'egypt.zip') as z:
    root=z.namelist()[0].split('/')[0]+'/'
    for path in sorted(z.namelist()):
        if 'Characters Labeling/' not in path or not Path(path).stem.endswith('_license_plate_1'):continue
        n=Path(path).stem.split('_')[0]
        if int(n)<=1750:continue
        chars=sorted((float(x),EG[int(c)]) for c,x,y,w,h in (s.split() for s in z.read(path).decode().splitlines() if s.strip()))
        text=normalize(''.join(c for x,c in chars))
        if not text or text in seen:continue
        base=root+'EALPR Vechicles dataset/Vehicles'
        try:
            truth=z.read(base+' Labeling/'+n+'.txt').decode().strip().splitlines()
            if len(truth)!=1:continue
            im=decode(z.read(base+'/'+n+'.jpg'))
        except KeyError:continue
        seen.add(text)
        _,x,y,w,h=map(float,truth[0].split())
        H,W=im.shape[:2]
        target=[(x-w/2)*W,(y-h/2)*H,(x+w/2)*W,(y+h/2)*H]
        out['scenes']+=1
        det=detect(im,enhance(im)[0])
        out['boxes']+=len(det)
        hit=next((d for d in sorted(det,key=lambda d:-d['score']) if iou(d['box'],target)>=.5),None)
        if hit is None:
            out['miss']+=1
            continue
        x,y,a,b=hit['box']
        crop=im[max(y,0):b,max(x,0):a]
        guesses,_=regional_read(crop,prepare_crop(crop)[0],'eg')
        count(out,text,normalize(guesses[0]['text']) if guesses else '')
print(out)
Path('regional-scenes.json').write_text(json.dumps(out,indent=2))
