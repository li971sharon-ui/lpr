"""Decode complete public clips. Keep crops privately for paired recognizer runs."""
from regional_data import ROOT
from pipeline import process
from tracks import read_track
import json,time,sys
from pathlib import Path

clips={'iran':'ir','Ahmed-Khaled2':'eg','AhmAshraf1':'eg'}
for name,region in clips.items():
    folder=ROOT/(name+'-cache')
    folder.mkdir(exist_ok=True)
    cache=folder/'scanned.json'
    if not cache.exists():
        job=dict(id=folder.name,source=str((ROOT/(name+'.mp4')).resolve()),frames=[],script='arabic',crop=False)
        start=time.monotonic()
        for stage in (1,2):
            job.update(stage=stage,index=0,total=1)
            while job['index']<job['total']:process(folder,job)
        job['seconds']=time.monotonic()-start
        cache.write_text(json.dumps(job))
    job=json.loads(cache.read_text())
    print(name,job['scanned'],len(job['tracks']),job['seconds'],flush=True)
    for variant in sys.argv[1:]:
        for track in job['tracks']:
            read_track(track,folder,region if variant in ('new','optics','intensive') else 'arabic')
        (folder/(variant+'.json')).write_text(json.dumps(job,ensure_ascii=False))
