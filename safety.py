"""Evidence lifecycle and privacy controls. No network clients."""
import hashlib
import json
import os
import re
import shutil
import threading
from datetime import datetime,timezone
from pathlib import Path

if os.name=='posix':
    import fcntl

audit_lock=threading.Lock()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def matches(job,watched):
    import watchlist
    hits=watchlist.matches(job,watched)
    valid={}
    for hit in hits:
        key=digest([job['id'],hit['location'],hit['plate'],hit['read'],hit['kind'],hit['crop']])
        hit['key']=key
        decision=job.get('reviews',{}).get(key)
        if decision:
            valid[key]=decision
            hit['decision']=decision
    job['reviews']=valid
    return hits


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def audit(folder,user,event,job=''):
    # Append a hash-linked record without plate numbers, media names or request bodies.
    with audit_lock, (folder/'audit.jsonl').open('a+b') as f:
        if os.name=='posix':
            fcntl.flock(f,fcntl.LOCK_EX)
        f.seek(0,2)
        size=f.tell()
        prev='0'*64
        if size:
            f.seek(max(0,size-16384))
            tail=f.read()
            if not tail.endswith(b'\n'):
                raise OSError('Audit log needs recovery')
            last=json.loads(tail.splitlines()[-1])
            prev=last.pop('hash')
            if prev!=digest(last):
                raise OSError('Audit log integrity check failed')
        row=dict(when=timestamp(),actor=user,event=event,job=job,previous=prev)
        row['hash']=digest(row)
        f.write((json.dumps(row)+'\n').encode())
        f.flush()
        os.fsync(f.fileno())


def verify(path):
    previous='0'*64
    with path.open('rb') as f:
        for index,line in enumerate(f,1):
            row=json.loads(line)
            actual=row.pop('hash')
            if not line.endswith(b'\n') or previous!=row['previous'] or actual!=digest(row):
                raise ValueError('Audit mismatch at record '+str(index))
            previous=actual
    return previous


def mark(folder):
    os.replace(folder/'state.json',folder/'deleted.json')
    if os.name=='posix':
        fd=os.open(folder,os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def cleanup(root,active=None):
    for p in root.glob('*/deleted.json'):
        folder=p.parent
        if folder.name==active or not re.fullmatch('[a-f0-9]{32}',folder.name):
            continue
        try:
            folder.rename(root/('.trash-'+folder.name))
        except OSError:
            print('Deletion pending',folder.name,flush=True)
    for folder in root.glob('.trash-*'):
        if re.fullmatch(r'[.]trash-[a-f0-9]{32}',folder.name):
            try:
                shutil.rmtree(folder)
            except OSError:
                print('Cleanup pending',folder.name,flush=True)


if __name__=='__main__':
    import sys
    print(verify(Path(sys.argv[1])))
