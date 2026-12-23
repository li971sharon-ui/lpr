"""Plate-local tracking. Each retained observation belongs to one source frame."""
from pathlib import Path
import cv2
import numpy as np

KEEP = 7


def quality(crop):
    gray = cv2.cvtColor(cv2.resize(crop,(168,40)),cv2.COLOR_BGR2GRAY)
    scores = []
    for patch in np.array_split(gray[4:-4],6,axis=1):
        sharp = min(1.,cv2.Laplacian(patch,cv2.CV_32F).var()**.5/60)
        contrast = min(1.,patch.std()/55)
        unclipped = 1-np.mean((patch<4)|(patch>251))
        scores.append(float(.4*sharp+.4*contrast+.2*unclipped))
    return scores


def geometry(box):
    x,y,r,b = box
    return np.array([(x+r)/2,(y+b)/2,r-x,b-y],float)


def context(img,box):
    x,y,r,b=box
    w,h=r-x,b-y
    patch=img[max(0,y-h):b+h,max(0,x-w//2):r+w//2]
    return cv2.resize(patch,(8,4),interpolation=cv2.INTER_AREA).flatten().tolist()


def match(tracks, detections, i, time):
    """Mutual best match with motion prediction and an ambiguity veto."""
    costs=np.full((len(tracks),len(detections)),np.inf)
    for k,t in enumerate(tracks):
        gap=i-t['end']
        if gap<=0:
            continue
        elapsed=time-t['last_time'] if time is not None and t['last_time'] is not None else None
        if (elapsed is not None and not 0<=elapsed<=2) or (elapsed is None and gap>15):
            continue
        prev=geometry(t['box'])
        if elapsed is not None and 'velocity' in t:
            pred=prev[:2]+np.asarray(t['velocity'])*min(elapsed,.27)
        else:
            pred=prev[:2]+np.array(t['speed'])*min(gap,8)
        for j,d in enumerate(detections):
            new=geometry(d['box'])
            dist=np.linalg.norm((new[:2]-pred)/np.maximum(prev[2:], [10,12]))
            size=np.max(abs(np.log(new[2:]/prev[2:])))
            delta=np.mean(abs(np.array(t['context'])-d['context']))/255
            # Longer gaps need a better appearance match. Account for changes
            # in scale when a vehicle approaches the camera.
            dist=min(dist,np.linalg.norm((new[:2]-pred)/np.maximum(new[2:], [10,12])))
            aspect=abs(np.log((new[2]/new[3])/(prev[2]/prev[3])))
            if (elapsed>.18 if elapsed is not None else gap>5):
                accept=delta<.125 and aspect<.30 and size<.85 and dist<1.15
            else:
                accept=(dist<.95 and size<.52 and delta<.24) or (
                    dist<1.25 and size<.84 and aspect<.31 and delta<.15)
            if accept:
                costs[k,j]=dist+.55*size+delta*2
    result={}
    for k,j in zip(*np.where(np.isfinite(costs))):
        value=costs[k,j]
        if np.sum(costs[k,:]<value+.14)==1 and np.sum(costs[:,j]<value+.14)==1:
            result[j]=tracks[k]
    return result


def selected(views):
    # Greedy coverage of six regions, then retain high-quality diverse views.
    remaining=list(views)
    chosen=[]
    covered=np.zeros(6)
    while remaining and len(chosen)<KEEP:
        def gain(v):
            novelty=min([abs(v['frame']-p['frame']) for p in chosen] or [5])
            return v['quality'] + .9*np.maximum(0,v['parts']-covered).sum()+.01*min(novelty,5)
        best=max(remaining,key=gain)
        remaining.remove(best)
        chosen.append(best)
        covered=np.maximum(covered,best['parts'])
    return chosen


def ingest(job, image, detections, i, time, save, prepare):
    tracks=job['tracks']
    for d in detections:
        d['context']=context(image,d['box'])
    matches=match([t for t in tracks if (0<=time-t['last_time']<=2
                   if time is not None and t.get('last_time') is not None else i-t['end']<=15)],detections,i,time)
    vehicles=None
    for j,d in enumerate(detections):
        t=matches.get(j)
        if t is None:
            t=dict(number=len(tracks)+1,start=i,first_time=time,end=i,count=0,speed=[0,0],views=[])
            tracks.append(t)
        else:
            motion=(geometry(d['box'])[:2]-geometry(t['box'])[:2])/(i-t['end'])
            if time is not None and t.get('last_time') is not None and time>t['last_time']:
                velocity=motion*(i-t['end'])/(time-t['last_time'])
                t['velocity']=(.7*velocity+.3*np.asarray(t.get('velocity',velocity))).tolist()
            t['speed']=(.7*motion+.3*np.array(t['speed'])).tolist()
        t.update(end=i,last_time=time,count=t['count']+1,box=d['box'],context=d['context'])
        x,y,r,b=d['box']
        crop=image[y:b,x:r]
        # Check the unmarked scene, sharing inference between detections.
        # Retry as the plate becomes larger or the viewpoint changes.
        if job.get('video') and len(t.get('vehicleFrames',[]))<2:
            last=t.get('checkedHeight',0)
            if not last or b-y>=last*1.45 or t['count'] in (2,4,12) or i-t['checkedFrame']>=60:
                from vision import vehicle_boxes,vehicle_support
                if vehicles is None:
                    vehicles=vehicle_boxes(image)
                score=vehicle_support(d['box'],vehicles)
                if score:
                    t.setdefault('vehicleFrames',[]).append(i)
                t.update(vehicle=max(score,t.get('vehicle',0)),checkedHeight=b-y,checkedFrame=i)
        parts=quality(crop)
        q=float(.65*np.mean(parts)+.2*d['score']+.15*min(1.,(b-y)/65))
        view=dict(frame=i,time=time,box=d['box'],score=d['score'],quality=q,parts=parts,readings=[])
        view['touchesEdge']=x<=0 or y<=0 or r>=image.shape[1] or b>=image.shape[0]
        pool=t['views']+[view]
        keep=selected(pool)
        # Close Egyptian plates can have a moving specular reflection. Retain two
        # additional sharp observations with different timestamps for corroboration.
        if job.get('script')=='eg' and r-x>=120 and len(pool)>KEEP:
            remaining=[v for v in pool if v not in keep and v['quality']>=.65*keep[0]['quality']]
            for _ in range(2):
                if not remaining:break
                def utility(v):
                    gap=min(abs(v['frame']-p['frame']) for p in keep)
                    return v['quality']+.25*min(1.,gap/24)
                pick=max(remaining,key=utility)
                keep.append(pick)
                remaining.remove(pick)
        if view not in keep:
            continue
        mod,methods,_=prepare(crop)
        view.update(crop=save(f"track{t['number']}",crop),
                    corrected=save(f"mod{t['number']}",mod),methods=methods)
        if keep[0] is view:
            scale=min(1,960/image.shape[1])
            marked=cv2.resize(image,None,fx=scale,fy=scale)
            cv2.rectangle(marked,(int(x*scale),int(y*scale)),(int(r*scale),int(b*scale)),(65,245,158),2)
            t['overview']=save(f"scene{t['number']}",marked)
        t['views']=keep
        if keep[0] is view:
            t['bestContext']=d['context']


def consensus(rows):
    """Each row is (frame, [(glyph, model score), ...], six quality values)."""
    if not rows:
        return None
    lengths={}
    for _,symbols,weights in rows:
        lengths[len(symbols)]=lengths.get(len(symbols),0)+float(np.mean(weights))
    ranked=sorted(lengths,key=lengths.get,reverse=True)
    n=ranked[0]
    if len(ranked)>1 and lengths[n]<1.5*lengths[ranked[1]]:
        return None
    slots=[]
    for i in range(n):
        evidence={}
        for frame,symbols,weights in rows:
            if len(symbols)!=n:
                continue
            char,p=symbols[i]
            if p<.60 or char in '? _':
                continue
            local=weights[min(5,int((i+.5)*6/n))]
            evidence.setdefault(char,[]).append((p,local,frame))
        ordered=sorted(evidence,key=lambda c:sum(p*(.3+q) for p,q,_ in evidence[c]),reverse=True)
        slot=dict(char='?',frames=[],score=0.,options=ordered)
        if ordered:
            c=ordered[0]
            support=evidence[c]
            competing=any(p>=.80 for other in ordered[1:] for p,_,_ in evidence[other])
            score=sum(p*(.3+q) for p,q,_ in support)/sum(.3+q for _,q,_ in support)
            if not competing and (score>=.85 or len(support)>=2 and score>=.75):
                slot.update(char=c,score=score,frames=[f for p,q,f in support])
        slots.append(slot)
    accepted=[s['score'] for s in slots if s['char']!='?']
    if not accepted:
        return None
    return dict(text=''.join(s['char'] for s in slots),slots=slots,
                score=sum(accepted)/len(accepted),partial=len(accepted)!=n)


def read_track(t,folder,script,layout='auto',markers=True):
    from vision import evidence as latin
    from scripts_ocr import evidence as arabic
    from regional import reader_for
    reader=reader_for(script) if script in ('eg','ir') else latin if script=='latin' else arabic
    rows=[]
    images=[]
    for v in t['views']:
        images.append(cv2.imread(str(folder/Path(v['crop']).name)))
        from restoration import read_crop
        def preview(method,image):
            name=f"{t['number']}-optics{v['frame']}.png"
            if not cv2.imwrite(str(folder/name),image):
                raise OSError('Cannot save optical preview')
            v.update(optical=f'/media/{folder.name}/{name}',optical_method=method)
        from plate_layout import read_plate
        results,symbols=read_plate(images[-1],cv2.imread(str(folder/Path(v['corrected']).name)),reader,layout,preview)
        v['readings']=results
        if len(symbols)>=2:
            rows.append((v['frame'],symbols,v['parts']))
    stack=[]
    merged,count=composite(images,stack,[v["frame"] for v in t["views"]])
    combined=[]
    if merged is not None:
        name=f"{t['number']}-combined.png"
        if not cv2.imwrite(str(folder/name),merged):
            raise OSError("Cannot save combined image")
        t['combined']=f'/media/{folder.name}/{name}'
        t['aligned']=count
        t['candidates'],combined=reader(merged) if layout in ('auto','single') else read_plate(merged,merged,reader,layout)
    t['result']=supported_recovery(rows,combined,stack,merged)
    if script in ('eg','ir'):
        t['result']=regional_consensus(rows,combined,t['result'])
    t['result']=progressive(rows,t['result'],require_repeat=script!='latin')
    if script=='ir' and layout in ('auto','single'):
        t['result']=persian_track_vote(t['views'],rows,t['result'])
    if script=='latin' and layout in ('auto','single'):
        if not t['result'] or t['result']['partial']:
            motion_retry(t,images,folder,reader,rows)
    if t['result']:
        target=t['result']['text']
        def support(v):
            first=(v['readings'] or [{}])[0]
            text=first.get('text','')
            agreement=sum(c==d!='?' for c,d in zip(target,text)) if len(text)==len(target) else 0
            return agreement,first.get('score',0)*.2+v['quality']
        t['preferred']=max(range(len(t['views'])),key=lambda i:support(t['views'][i]))
    if layout=='parallel' or any((v['readings'] or [{}])[0].get('otherScript') for v in t['views']):
        t['layoutReview']=True
        alternate=(t['views'][t.get('preferred',0)]['readings'] or [{}])[0]
        if alternate.get('otherScript'):
            t.update(parallel=alternate['otherScript'],parallelScore=alternate['otherScore'])
    if markers and t.get('result'):
        from plate_layout import read_marker
        t['place']=read_marker(images[t.get('preferred',0)])
    if layout=='dubai' and not t.get('place'):
        t['place']=dict(name='UAE · Dubai',source='Selected layout')
    from intensive import fuse_track
    fuse_track(t,images,folder,reader)


def composite(images,accepted=None,frames=None,strict=False):
    """Align against the best crop and suppress transient occluders with a median."""
    if len(images)<3:
        return None,0
    ref=images[0]
    h,w=ref.shape[:2]
    if min(h,w)<12:
        return None,0
    g=cv2.cvtColor(ref,cv2.COLOR_BGR2GRAY)
    stack=[ref]
    ids=[0]
    for index,img in enumerate(images[1:],1):
        if abs(img.shape[1]/img.shape[0]*h/w-1)>.22:
            continue
        resized=cv2.resize(img,(w,h))
        gray=cv2.cvtColor(resized,cv2.COLOR_BGR2GRAY)
        def similarity(a,b):
            return float(cv2.matchTemplate(a,b,cv2.TM_CCOEFF_NORMED)[0,0])
        before=similarity(g,gray)
        try:
            _,matrix=cv2.findTransformECC(g,gray,np.eye(2,3,dtype=np.float32),
                cv2.MOTION_TRANSLATION,(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,25,.001))
            if max(abs(matrix[0,2])/w,abs(matrix[1,2])/h)<.12:
                aligned=cv2.warpAffine(resized,matrix,(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
                after=similarity(g,cv2.cvtColor(aligned,cv2.COLOR_BGR2GRAY))
                if after>before+.008:
                    resized,before=aligned,after
        except cv2.error:
            pass
        if before>=.65 or (not strict and before>.38 and np.mean(cv2.absdiff(g,cv2.cvtColor(resized,cv2.COLOR_BGR2GRAY))<=8)>.65):
            stack.append(resized)
            ids.append(index)
    if len(stack)<3:
        return None,len(stack)
    if accepted is not None:
        accepted.extend((frames[i] if frames is not None else i,v) for i,v in zip(ids,stack))
    return np.median(np.stack(stack),axis=0).astype(np.uint8),len(stack)


def recover(rows,merged):
    # Require matching source evidence for each glyph in a reconstructed reading.
    if not merged:
        return consensus(rows)
    aligned=[r for r in rows if len(r[1])==len(merged)]
    if not aligned:
        return consensus(rows)
    slots=[]
    for i,(char,p) in enumerate(merged):
        support=[f for f,s,_ in aligned if s[i][0]==char and s[i][1]>=.60]
        rivals=[s[i][0] for _,s,_ in aligned if s[i][0]!=char and s[i][1]>=.85]
        good=bool(support) and not rivals and p>=.80
        slots.append(dict(char=char if good else '?',score=p if good else 0.,
                          frames=support,options=sorted(set([char]+rivals))))
    scores=[s['score'] for s in slots if s['char']!='?']
    if not scores:
        return None
    return dict(text=''.join(s['char'] for s in slots),slots=slots,
                score=sum(scores)/len(scores),partial=len(scores)!=len(slots))


def supported_recovery(rows,merged,stack,image):
    from restoration import pixel_support
    if not merged or len(merged)<2 or len(stack)<3:
        return recover(rows,merged)
    support=pixel_support(stack,image,len(merged))
    slots=[]
    for i,(char,score) in enumerate(merged):
        frames=support[i]
        visible=[(f,s[i]) for f,s,_ in rows if len(s)==len(merged) and f in frames]
        matches=[f for f,(c,p) in visible if c==char and p>=.60]
        contrary=[c for _,(c,p) in visible if c!=char and p>=.85 and c!='?']
        # A high-confidence composite can fill a deletion only when the stroke
        # pattern recurs in multiple aligned original crops.
        ok=not contrary and ((score>=.8 and matches) or (score>=.97 and len(frames)>=2))
        slots.append(dict(char=char if ok else '?',score=score if ok else 0.,
                          frames=frames if ok else [],options=sorted(set([char]+contrary))))
    scores=[s['score'] for s in slots if s['char']!='?']
    if not scores:
        return None
    return dict(text=''.join(s['char'] for s in slots),slots=slots,
                score=sum(scores)/len(scores),partial=len(scores)!=len(slots))


def regional_consensus(rows,merged,result):
    """Retain independent temporal evidence lost to the median, without filling conflicts."""
    votes=consensus(rows)
    if not votes or not merged or not result or len(votes['slots'])!=len(merged):
        return result
    for i,(slot,vote) in enumerate(zip(result['slots'],votes['slots'])):
        c=vote['char']
        if slot['char']!='?' or c=='?' or len(set(vote['frames']))<2:continue
        if merged[i][0]!=c and merged[i][1]>=.8:continue
        if any(len(s)==len(merged) and s[i][0]!=c and s[i][1]>=.8 for _,s,_ in rows):continue
        slot.update(vote)
    result['text']=''.join(s['char'] for s in result['slots'])
    result['partial']='?' in result['text']
    result['score']=float(np.mean([s['score'] for s in result['slots'] if s['char']!='?']))
    return result


def group_sightings(job):
    """One representative per supported registration, without destroying the source tracks."""
    from watchlist import key
    tracks=job['tracks']
    def reading(t):
        return key(t.get('correction') or (t.get('result') or {}).get('text',''))
    def rank(t):
        s=reading(t)
        return (not t['uncertain'],bool(s) and '?' not in s,bool(t.get('correction')),len(s)-s.count('?'),
                (t.get('result') or {}).get('score',0),t['views'][0]['quality'])
    for t in tracks:
        t.pop('duplicateOf',None)
        t.pop('related',None)
        text=reading(t)
        known=len(text)-text.count('?')
        latin=t.get('script',job['script'])=='latin'
        partial='?' in text
        t['belowMinimum']=partial and known<job.get('minKnown',4)
        plausible=known>=(1 if partial else 4 if latin else 2) and (not latin or any(c.isdigit() for c in text)
            or len({v.get('frame') for v in t['views'] if v.get('frame') is not None
                    and key((v.get('readings') or [{}])[0].get('text',''))==text})>=2)
        short=t['count']<3 and (known<5 or t['views'][0]['score']<.50)
        if known>=6 and '?' not in text and t.get('vehicle',0)>=.42 and (t.get('result') or {}).get('score',0)>=.93:
            short=False
        if 'checkedFrame' in t and t['count']>=2 and len(set(t.get('vehicleFrames',[])))<2:
            short=True
        t['uncertain']=t['belowMinimum'] or not (t.get('correction') or (t.get('vehicle') and plausible and not short))
        if t.get('excluded'):
            t['uncertain']=True
        elif t.get('script')=='skip':
            t['uncertain']=not t.get('vehicle')
    def agrees(a,b):
        # Never group simultaneous vehicles or resolve a conflict by guessing.
        left=(a.get('place') or {}).get('name')
        right=(b.get('place') or {}).get('name')
        if (left and right and left!=right) or a.get('excluded') or b.get('excluded'):
            return False
        if a.get('script',job['script'])!=b.get('script',job['script']):
            return False
        if not (a['end']<b['start'] or b['end']<a['start']):
            return False
        x,y=reading(a),reading(b)
        if not x or not y:
            return False
        if len(x)!=len(y):
            # Require temporal proximity, a unique match and a visible prefix or suffix.
            earlier,later=(a,b) if a['end']<b['start'] else (b,a)
            gap=(later['start']-earlier['end'])/30
            if later.get('first_time') is not None and earlier.get('last_time') is not None:
                gap=(later['first_time']-earlier['last_time'])
            if gap<0 or gap>1.5:
                return False
            short,long=sorted((x,y),key=len)
            if (not a.get('correction') and not b.get('correction') and len(long)==len(short)+1
                    and '?' not in long and '?' in short and len(short)-short.count('?')>=4
                    and len(long)>=7 and short[:3]==long[:3] and np.mean(np.abs(
                        np.asarray(a.get('bestContext',a['context']))-b.get('bestContext',b['context'])))<22
                    and any(all(c=='?' or c==d for c,d in zip(short,long[:k]+long[k+1:])) for k in range(len(long)))
                    and sum(key((v.get('readings') or [{}])[0].get('text',''))[:3]==long[:3]
                            for v in (a if len(x)<len(y) else b)['views'])>=2):
                return True
            return (not a.get('correction') and not b.get('correction') and gap<=1.5
                    and np.mean(np.abs(np.asarray(a.get('bestContext',a['context']))-b.get('bestContext',b['context'])))<32
                    and len(short)>=4 and '?' not in short+long and len(long)>=6
                    and (long.startswith(short) or long.endswith(short))
                    and (len(short)>=6 or gap<=1/6))
        if x and y and any(c!=d and '?' not in (c,d) for c,d in zip(x,y)):
            return False
        if x==y and len(x)>=5 and '?' not in x:
            return True
        if a.get('correction') or b.get('correction'):
            return False
        overlap=sum(c==d!='?' for c,d in zip(x,y))
        if overlap>=4 and '?' not in x and len(x)>=6 and sum(
                key((v.get('readings') or [{}])[0].get('text',''))==x for v in b['views'])>=2:
            return True
        if overlap<4 or 10*overlap<7*max(len(x),len(y)):
            return False
        ca=a.get('bestContext',a['context'])
        cb=b.get('bestContext',b['context'])
        return np.mean(np.abs(np.asarray(ca)-cb))<32
    groups=[]
    for t in sorted(tracks,key=rank,reverse=True):
        compatible=[g for g in groups if reading(t) and agrees(g[0],t) and all(
            (p['end']<t['start'] or t['end']<p['start']) and
            (len(reading(p))!=len(reading(t)) or all(x==y or '?' in (x,y) for x,y in zip(reading(p),reading(t))))
            for p in g)]
        if len(compatible)!=1:
            groups.append([t])
            continue
        group=compatible[0]
        group.append(t)
        t['duplicateOf']=group[0]['number']
        group[0].setdefault('related',[]).append(t['number'])
    job['groupingPending']=False
    job['vehicleCount']=sum(not g[0]['uncertain'] for g in groups)
    job['uncheckedCount']=len(groups)-job['vehicleCount']
    job['sampling']=job['sampling'].split(' · Grouped results')[0]+(
        f" · Grouped results: {job['vehicleCount']} vehicles, {job['uncheckedCount']} unverified")


def progressive(rows,current,require_repeat=False):
    """Prefer a complete observed string over clipped prefixes, never splice strings."""
    if current and not current['partial'] and current['score']>=.90 and len(current['text'])>=max((len(s) for _,s,_ in rows),default=0):
        return current
    options={}
    for f,s,_ in rows:
        if len(s)<5 or any(c=='?' or p<.90 for c,p in s):
            continue
        text=''.join(c for c,_ in s)
        if current and len(current['text'])==len(text) and any(c!='?' and c!=d for c,d in zip(current['text'],text)):
            continue
        if current and len(current['text'])>len(text):
            continue
        full=[]
        fragments=[]
        conflict=False
        for frame,symbols,_ in rows:
            observed=''.join(c if p>=.8 else '?' for c,p in symbols)
            if len(observed)==len(text):
                if any(c!='?' and c!=d for c,d in zip(observed,text)):
                    conflict=True
                    break
                if observed==text:
                    full.append(frame)
            elif 4<=len(observed)<len(text) and '?' not in observed and (text.startswith(observed) or text.endswith(observed)):
                fragments.append(frame)
        if not conflict and (len(set(full))>=2 or (not require_repeat and len(set(fragments))>=2 and min(p for _,p in s)>=.97)):
            options[text]=(f,full,fragments)
    if not options:
        return current
    best=max(options,key=len)
    if any(x not in best for x in options):
        return current
    result=consensus([r for r in rows if len(r[1])==len(best)])
    if result and result['text']==best:
        result['completeFrame']=options[best][0]
        result['fragmentFrames']=options[best][2]
        return result
    return current


def motion_retry(t,images,folder,reader,rows):
    """Use only independently repeated symbols to support a weak video read."""
    from restoration import phone_views
    votes=[]
    for v,raw in zip(t['views'],images):
        guesses=v['readings']
        if guesses and '?' not in guesses[0]['text'] and guesses[0]['score']>=.80:
            continue
        evidence=[]
        best=None
        for method,gray in phone_views(raw):
            proposals,symbols=reader(cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR))
            if not proposals:
                continue
            p=proposals[0]
            known=sum(c!='?' for c in p['text'])
            if known<3:
                continue
            evidence.append(symbols)
            if best is None or (known,p['score'])>best[:2]:
                best=(known,p['score'],method,gray,p)
        if not best:
            continue
        _,_,method,gray,p=best
        name=f"{t['number']}-deblur{v['frame']}.png"
        if not cv2.imwrite(str(folder/name),gray):
            raise OSError('Cannot store motion preview')
        v.update(optical=f'/media/{folder.name}/{name}',optical_method=method)
        if not any(x['text']==p['text'] for x in guesses):
            guesses.append(dict(p,view=method+' (inspection only)'))
        # Two filters on a frame count as at most one vote.
        same=[s for s in evidence if len(s)==len(p['text'])]
        if len(same)<2:
            continue
        stable=[]
        for group in zip(*same):
            chars=[c for c,score in group if score>=.90 and c!='?']
            stable.append((chars[0],.90) if len(chars)>=2 and len(set(chars))==1 else ('?',0.))
        votes.append((v['frame'],stable,v['parts']))
    voted=consensus(votes)
    if not voted:
        return
    # Require support on two distinct source frames and no strong raw rival.
    for i,slot in enumerate(voted['slots']):
        if len(set(slot['frames']))<2 or any(len(s)==len(voted['slots']) and s[i][1]>=.8 and s[i][0] not in ('?',slot['char']) for _,s,_ in rows):
            slot.update(char='?',score=0.,frames=[])
    text=''.join(x['char'] for x in voted['slots'])
    if len(text)-text.count('?')>=3:
        t['motionSuggestion']=text


def persian_track_vote(views,rows,current):
    # A cropped-off field can shift all eight symbols. It must not veto a
    # repeated, intact reading, but conflicting intact observations still do.
    if current and not current.get('partial'):return current
    originals={}
    full=set()
    for view in views:
        if not view.get('readings'):continue
        reading=view['readings'][0]
        if reading.get('view')=='Persian character verification':
            if len(view['readings'])<2:continue
            reading=view['readings'][1]
        text=reading['text']
        if len(text)!=8:continue
        if '?' not in text:full.add(text)
        x,y,*_=view.get('box',[1,1])
        if view.get('touchesEdge') or x<=0 or y<=0:continue
        originals[view['frame']]=reading
    if len(full)!=1:return current
    value=next(iter(full))
    if current and any(c not in ('?',d) for c,d in zip(current['text'],value)):return current
    if any(any(c not in ('?',d) for c,d in zip(r['text'],value)) for r in originals.values()):return current
    accepted={f for f,r in originals.items() if r['text']==value and r['score']>=.80}
    support=[row for row in rows if row[0] in accepted and ''.join(c for c,_ in row[1])==value]
    if len({row[0] for row in support})<3:return current
    vote=consensus(support)
    if not vote or vote['text']!=value:return current
    vote['needsReview']=True
    return vote
