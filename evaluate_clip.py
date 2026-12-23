"""Local traffic clip instrumentation. No operator data, labels or notifications."""
import sys,tempfile,time,json
from pathlib import Path
from pipeline import process
from statistics import median

def evaluate(path):
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        job=dict(id=folder.name,source=str(path.resolve()),frames=[],script='latin',crop=False)
        start=time.monotonic()
        for stage in (1,2,3):
            job.update(stage=stage,index=0,total=1)
            while job['index']<job['total']:
                process(folder,job)
        tracks=job['tracks']
        results=[t.get('result') for t in tracks]
        return dict(frames=job['scanned'],tracks=len(tracks),multi=sum(t['count']>1 for t in tracks),
                    combined=sum(bool(t.get('combined')) for t in tracks),
                    complete_suggestions=sum(bool(r and '?' not in r['text']) for r in results),
                    partial_suggestions=sum(bool(r and '?' in r['text']) for r in results),
                    seconds=round(time.monotonic()-start,2))

if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1])),indent=2))
