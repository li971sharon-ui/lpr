"""Score paired first readings on native crops and controlled glare/motion trials."""
from regional_stress import *
from pathlib import Path
import sys
import base64
def cases(region):
    labels=set()
    digests=set()
    for split in ['train','validation','test']:
        n=0
        for i,(im,label,_) in enumerate(samples(region,split)):
            digest=hashlib.sha256(im.tobytes()).digest()
            if split!='test':
                digests.add(digest);labels.add(normalize(label));continue
            if digest in digests or normalize(label) in labels:continue
            labels.add(normalize(label));digests.add(digest)
            yield i,im,label,'native'
            if n%(1 if region=='eg' else 5)==0:
                for name,x in stresses(im):
                    if name in ('glare','horizontal motion','diagonal motion'):
                        yield i,x,label,name
            n+=1

def tag(truth,read):
    out=Counter()
    count(out,normalize(truth),normalize(read))
    return next(iter(out))

def pair(region,baseline=False):
    from regional import previous_read
    reader=previous_read if baseline else regional_read
    cache=ROOT/f'{region}-paired.json'
    old={} if baseline else json.loads(cache.read_text())
    results=defaultdict(lambda:defaultdict(Counter))
    new={}
    for i,img,truth,case in cases(region):
        uid=str(i)+'-'+case
        corrected=prepare_crop(img)[0]
        guesses,_=reader(img,corrected,region)
        reading=guesses[0]['text'] if guesses else ''
        new[uid]=reading
        if baseline:continue
        a=tag(truth,old[uid]);b=tag(truth,reading)
        item=results[case]
        item['before'][a]+=1
        item['after'][b]+=1
        item['changes'][a+' to '+b]+=1
    if baseline:cache.write_text(json.dumps(new,ensure_ascii=False))
    else:
        (ROOT/f'{region}-after.json').write_text(json.dumps(new,ensure_ascii=False))
        for k,d in results.items():print(region,k,dict(d['after']),flush=True)
    return results

if __name__=='__main__':
    cv2.setNumThreads(1)
    baseline='--baseline' in sys.argv
    results={r:pair(r,baseline) for r in ['eg','ir']}
    if not baseline:Path('optics-results.json').write_text(json.dumps(results,indent=2))
