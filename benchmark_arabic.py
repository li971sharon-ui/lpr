"""Separate EALPR few-shot test. No changes to the reviewer library."""
import json, subprocess, tempfile
from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import learning

rev='668df5de5d44c6dfce4d7b57ca372b5cfb364caa'
root=Path('.bench')
root.mkdir(exist_ok=True)
index=root/'egypt.json'
if not index.exists():
    subprocess.run(['curl','-fsSL','--max-time','30',f'https://api.github.com/repos/ahmedramadan96/EALPR/git/trees/{rev}?recursive=1','-o',index],check=True)
groups=defaultdict(dict)
for entry in json.loads(index.read_text())['tree']:
    path=entry['path']
    if '/Characters/' in path and path.endswith('.png'):
        name=Path(path).name
        c=name.split('-')[-2]
        if len(c)==1 and c.isalnum():
            groups[c][int(name.split('_')[0])]=path
items=[]
for c,examples in sorted(groups.items()):
    for purpose,ids in [('train',[i for i in sorted(examples) if i<=1000]),('test',[i for i in sorted(examples) if i>1000])]:
        for i in ids[:5]:
            items.append((purpose,c,examples[i]))
def get(item):
    mode,c,path=item
    file=root/Path(path).name
    if not file.exists():
        subprocess.run(['curl','-fsSL','--max-time','20','--max-filesize','500000','--retry','2',f'https://raw.githubusercontent.com/ahmedramadan96/EALPR/{rev}/'+quote(path),'-o',file],check=True)
    return mode,c,file.read_bytes()
with ThreadPoolExecutor(5) as pool:
    data=list(pool.map(get,items))
with tempfile.TemporaryDirectory() as d:
    learning.ROOT=Path(d)
    for mode,c,image in data:
        if mode=='train':
            learning.teach(image,c)
    metrics=dict(classes=len(learning.stats()),examples=len(learning.inventory()),tested=0,top1=0,top3=0,invalid=0)
    for mode,c,image in data:
        if mode=='test':
            metrics['tested']+=1
            try:
                guesses=[g for g,s in learning.predict(image)]
            except (OSError,ValueError):
                metrics['invalid']+=1
                continue
            metrics['top1']+=int(c==guesses[0])
            metrics['top3']+=int(c in guesses)
    print(metrics)
    Path('benchmark-arabic.json').write_text(json.dumps(metrics,indent=2))
