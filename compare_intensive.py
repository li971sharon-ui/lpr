from compare_optics import cases,tag,prepare_crop,ROOT,cv2,Counter,defaultdict,json,Path
from intensive import enhanced_read
from regional import regional_read

def run(region):
    results=defaultdict(lambda:defaultdict(Counter))
    oldpath=ROOT/(region+'-after.json')
    previous=json.loads(oldpath.read_text()) if oldpath.exists() else {}
    updated={}
    for i,im,truth,case in cases(region):
        uid=f'{i}-{case}'
        corrected=prepare_crop(im)[0]
        if uid not in previous:
            guesses,_=regional_read(im,corrected,region)
            previous[uid]=guesses[0]['text'] if guesses else ''
        old=previous[uid]
        guesses,_=enhanced_read(im,corrected,region)
        new=updated[uid]=guesses[0]['text'] if guesses else ''
        item=results[case]
        a,b=tag(truth,old),tag(truth,new)
        if guesses and guesses[0]['view']=='Original · high confidence':item['gates']['early_exit']+=1
        item['before'][a]+=1
        item['after'][b]+=1
        item['changes'][a+' to '+b]+=1
        if new!=old:
            item['changed']['more_correct']+=int(sum(c==d for c,d in zip(truth,new))>sum(c==d for c,d in zip(truth,old)))
            item['changed']['wrong_added']+=int(any(c=='?' and d not in ('?',k) for k,c,d in zip(truth,old,new)))
    (ROOT/(region+'-intensive.json')).write_text(json.dumps(updated,ensure_ascii=False))
    for k,d in results.items():print(region,k,dict(d['after']),dict(d.get('changed',{})),flush=True)
    return results
if __name__=='__main__':
    cv2.setNumThreads(1)
    data={r:run(r) for r in ('eg','ir')}
    Path('intensive-results.json').write_text(json.dumps(data,indent=2))
