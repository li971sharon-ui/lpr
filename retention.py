"""Offline, explicit retention maintenance. Stop all replicas and take an approved backup first."""
import argparse
import json
import os
import re
import time
from pathlib import Path
import safety


def inspect(base,days,kind):
    cutoff=time.time()-days*86400
    jobs=base/'.jobs'
    if days<1 or not jobs.is_dir():
        raise ValueError('Use the data directory and a positive number of days')
    if kind=='jobs':
        for state in jobs.glob('*/state.json'):
            folder=state.parent
            if not re.fullmatch('[a-f0-9]{32}',folder.name) or folder.is_symlink():
                continue
            j=json.loads(state.read_bytes())
            if j.get('id')!=folder.name or j.get('status') not in ('done','stopped','failed'):
                continue
            if any(not h.get('decision') for h in j.get('alerts',[])):
                continue
            if state.stat().st_mtime<cutoff:
                yield state
    else:
        sources=[jobs/'watch.json'] if kind=='watchlist' else (base/'.alphabet').glob('*/*.png')
        for p in sources:
            if p.is_file() and p.resolve().is_relative_to(base.resolve()) and not p.is_symlink() and p.stat().st_mtime<cutoff:
                yield p


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('base',type=Path)
    cli.add_argument('kind',choices=['jobs','watchlist','training'])
    cli.add_argument('--days',type=int,required=True)
    cli.add_argument('--apply-offline',metavar='APPROVED_PLAN_DIGEST')
    a=cli.parse_args()
    os.umask(0o077)
    paths=sorted(inspect(a.base,a.days,a.kind))
    plan=safety.digest([str(a.base.resolve()),a.kind,a.days,[(str(p.relative_to(a.base)),p.stat().st_mtime_ns,p.stat().st_size) for p in paths]])
    print('Eligible:',len(paths),'Plan:',plan)
    for path in paths:
        print(path.relative_to(a.base))
    if a.apply_offline:
        if a.apply_offline!=plan:
            cli.error('Inventory changed. Review a fresh plan.')
        jobs=a.base/'.jobs'
        safety.audit(jobs,'offline-maintenance',a.kind+' retention '+plan)
        for p in paths:
            if a.kind=='jobs':
                safety.mark(p.parent)
            elif a.kind=='watchlist':
                tmp=p.with_suffix('.expired')
                tmp.write_text('[]')
                tmp.replace(p)
                for state in jobs.glob('*/state.json'):
                    data=json.loads(state.read_bytes())
                    data.update(alerts=[],reviews={})
                    data.pop('_list',None)
                    t=state.with_suffix('.expired')
                    t.write_text(json.dumps(data))
                    t.replace(state)
            else:
                p.unlink()
        if a.kind=='jobs':
            safety.cleanup(jobs)
            if any(p.parent.exists() or (jobs/('.trash-'+p.parent.name)).exists() for p in paths):
                raise SystemExit('Pending cleanup. Inspect the filesystem.')
