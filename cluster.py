"""Linux shared workspace. Requires coherent cross-node POSIX flock and atomic rename."""
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import sys
import time
import traceback
import uuid
from contextlib import contextmanager

import server as s
import safety

POD = socket.gethostname()
stopping = False
cache = {}
watch_digest = None


@contextmanager
def lock(path, wait=True):
    with path.open('a+b') as f:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield


def atomic(path, value):
    temp = path.with_suffix('.new')
    with temp.open('w') as f:
        json.dump(value, f, allow_nan=False, separators=(',', ':'))
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(folder):
    j = json.loads((folder/'state.json').read_bytes())
    if j['id'] != folder.name:
        raise ValueError('Mismatched checkpoint')
    return j


def snapshot():
    # Only unchanged files are cached. Atomic replacements change the inode.
    found = {}
    for path in s.DATA.glob('*/state.json'):
        key = path.parent.name
        if not re.fullmatch('[a-f0-9]{32}', key):
            continue
        try:
            st = path.stat()
            sig = (st.st_ino, st.st_mtime_ns, st.st_ctime_ns, st.st_size)
            if key not in cache or cache[key][0] != sig:
                cache[key] = (sig, read(path.parent))
            found[key] = cache[key][1]
        except FileNotFoundError:
            continue
    for key in cache.keys() - found.keys():
        del cache[key]
    return sorted(found.values(), key=lambda j: j.get('events',[{}])[0].get('when',''))


def watch():
    global watch_digest
    try:
        content = (s.DATA/'watch.json').read_bytes()
    except FileNotFoundError:
        content = b'[]'
    digest = hashlib.sha256(content).hexdigest()
    if watch_digest != digest:
        s.watched[:] = json.loads(content)
        watch_digest = digest
    return digest


def current(j, digest):
    if j.get('_list') != digest or any('key' not in h for h in j.get('alerts',[])):
        j['alerts'] = safety.matches(j, s.watched)
        j['_list'] = digest
    return j


def save(j):
    # New uploads have a unique folder. Other UI edits hold the job metadata lock.
    j.setdefault('owner', j['events'][0]['actor'])
    j['revision'] = j.get('revision', 0) + 1
    j.pop('claim', None)
    j.pop('processor', None)
    j.pop('_list', None)
    current(j, watch())
    atomic(s.DATA/j['id']/'state.json', j)
    s.JOBS[j['id']] = j


def remove(key):
    # Hide immediately. A worker reaps the tombstone after outstanding I/O stops.
    folder = s.DATA/key
    safety.mark(folder)
    s.JOBS.pop(key, None)


def reap():
    for p in s.DATA.glob('*/deleted.json'):
        folder = p.parent
        if not re.fullmatch('[a-f0-9]{32}',folder.name):
            continue
        try:
            with lock(folder/'owner.lock',False), lock(folder/'meta.lock'):
                if p.exists():
                    folder.rename(s.DATA/('.trash-'+folder.name))
        except (FileNotFoundError, BlockingIOError):
            pass
    for folder in s.DATA.glob('.trash-*'):
        if re.fullmatch(r'[.]trash-[a-f0-9]{32}',folder.name):
            try:
                shutil.rmtree(folder)
            except FileNotFoundError:
                pass
            except OSError:
                print("Cleanup pending",folder.name,flush=True)


def conflict(handler):
    return handler.send({'error':'Another user or worker changed this item. Reopen it and review the latest version.'},code=409)


def replace_watch(handler, entries, args):
    with s.condition, lock(s.DATA/'watch.lock'):
        if args.get('revision') != watch():
            return conflict(handler)
        atomic(s.DATA/'watch.json', entries)
        watch()
    return handler.send(entries)


def dispatch(handler,path,args):
    # Called only after the existing Host, identity, role and Origin checks.
    if path == '/api/watchlist' and handler.command == 'GET':
        with s.condition:
            digest = watch()
            start = handler.start
            handler.start = lambda status,headers: start(status,headers+[('X-Watch-Revision',digest)])
            return handler.send(s.watched)
    if path.startswith('/api/alphabet'):
        with lock(s.DATA/'alphabet.lock'):
            return handler.dispatch(path,args)
    if path == '/api/jobs' and handler.command == 'GET':
        with s.condition:
            digest = watch()
            s.JOBS.clear()
            for j in snapshot():
                s.JOBS[j['id']] = current(j,digest)
            return handler.dispatch(path,args)
    m = re.fullmatch(r'/(api/jobs|report|media)/([a-f0-9]{32})(/[^/]*)?',path)
    if m:
        key = m[2]
        folder = s.DATA/key
        with s.condition, lock(folder/'meta.lock'):
            j = current(read(folder),watch())
            if handler.command == 'POST' and args.get('revision') != str(j.get('revision',0)):
                return conflict(handler)
            s.JOBS[key] = j
            return handler.dispatch(path,args)
    if path.startswith('/report/'):
        raise KeyError()
    return handler.dispatch(path,args)


def healthy():
    return s.DATA.is_dir() and shutil.disk_usage(s.DATA).free > 256*1024**2


def heartbeat():
    with open('/tmp/platewise-worker','w') as f:
        f.write(str(time.time()))


def run_job(folder):
    """Caller holds owner.lock across all frames. meta.lock covers commits only."""
    with lock(folder/'meta.lock'):
        j = read(folder)
        if j['status'] not in ('queued','running'):
            return
        recovery = j['status']=='running'
        token = uuid.uuid4().hex
        j.update(status='running',processor=POD,claim=token)
        s.record(j,'reclaimed checkpoint' if recovery else 'worker started')
        atomic(folder/'state.json',j)
    try:
        while not stopping:
            heartbeat()
            prior = s.evidence_paths(j)
            try:
                if not healthy():
                    raise ValueError('Insufficient storage')
                s.process(folder,j)
                if j['index'] >= j['total']:
                    s.record(j,'stage complete')
                    if j['mode']=='guided' or (j['stage']==2 and j['script']=='ask' and not j['crop'] and s.watchlist.targets(j)):
                        j['status']='review'
                    else:
                        s.advance(j)
                        if j['status']=='queued':
                            j['status']='running'
            except Exception as exc:
                traceback.print_exc()
                j.update(status='failed',error=str(exc) if isinstance(exc,(ValueError,RuntimeError)) else 'Processing failed. Check media and storage.')
            with lock(folder/'meta.lock'):
                previous = read(folder)
                if previous.get('claim') != token or previous['status']!='running':
                    return
                if j['status']=='failed':
                    previous.update(status='failed',error=j['error'])
                    j=previous
                done = j['status']!='running'
                if done:
                    j.pop('claim',None)
                    j.pop('processor',None)
                    j['revision'] = j.get('revision',0)+1
                j.pop('_list',None)
                if j['stage']==3:
                    current(j,watch())
                atomic(folder/'state.json',j)
                for name in prior-s.evidence_paths(j):
                    (folder/name).unlink(missing_ok=True)
            if done:
                return
    finally:
        s.close_stream(folder.name)


def cycle():
    reap()
    for j in snapshot():
        if stopping:
            break
        if j['status'] not in ('queued','running'):
            continue
        folder = s.DATA/j['id']
        try:
            with lock(folder/'owner.lock',False):
                run_job(folder)
                return True
        except (BlockingIOError,FileNotFoundError):
            continue
    return False


def stop(*_):
    global stopping
    stopping = True


def main(role):
    os.umask(0o077)
    s.DATA.mkdir(parents=True,exist_ok=True,mode=0o700)
    s.cluster = sys.modules[__name__]
    if role=='worker':
        signal.signal(signal.SIGTERM,stop)
        s.actor.set('worker:'+POD)
        while not stopping:
            heartbeat()
            if not cycle():
                time.sleep(1)
    elif role=='web':
        from waitress import serve
        if not s.ORIGIN.startswith('https://') or not s.ADMINS:
            raise RuntimeError('Shared service requires HTTPS and administrator identities')
        serve(s.application,listen='127.0.0.1:8765',threads=8,connection_limit=64,
              max_request_body_size=s.MAX_BYTES+1,channel_timeout=180)
    else:
        raise ValueError('Expected web or worker')


if __name__=='__main__':
    main(sys.argv[1])
