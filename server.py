"""Local single-reviewer app. Run .venv/bin/python server.py."""
import hashlib
import safety
import json
import os
import sys
from contextvars import ContextVar
import onnxruntime as ort
ort.disable_telemetry_events()
import learning
import watchlist
watched=[]
import zipfile
import mimetypes
import re
import shutil
import threading
import time
import traceback
import uuid
from copy import deepcopy
from http import HTTPStatus
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl

from pipeline import process, close_stream, evidence_paths
from report import render,plate_text,export_rows

ROOT = Path(__file__).resolve().parent
BASE = Path(os.environ.get('PLATEWISE_DATA', ROOT)).resolve()
DATA = BASE / '.jobs'
learning.ROOT = BASE / '.alphabet'
ORIGIN=os.getenv('PLATEWISE_ORIGIN','')
ADMINS={x.strip().lower() for x in os.getenv('PLATEWISE_ADMINS','').split(',') if x.strip()}
actor=ContextVar('actor',default='system')
MAX_BYTES=int(os.getenv('PLATEWISE_MAX_MIB','512'))*1024**2
LOCAL_ALERT=False
JOBS = {}
condition = threading.Condition()
active = None
engine = None
cluster = None


def persist(job):
    if cluster:
        return cluster.save(job)
    job['revision']=job.get('revision',0)+1
    job['alerts']=safety.matches(job,watched)
    job.pop('notification',None)
    folder = DATA / job['id']
    tmp = folder / 'new.json'
    with tmp.open('w') as f:
        json.dump(job,f,allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(folder / 'state.json')
    JOBS[job['id']] = job
    condition.notify_all()


def advance(job):
    if job['stage'] == (2 if job['crop'] else 3):
        job['status'] = 'done'
    else:
        job.update(index=0, progress=0, stage=job['stage']+1, status='queued')


def review_cards(job):
    """Use report grouping and evidence ranking, with a stable identity per stage."""
    from report import records, interpretations, best_view
    stage=job['stage']
    video=bool(job.get('video'))
    cards=[]
    if stage>=2:
        for n,(item,views) in enumerate(records(job),1):
            options=list(interpretations(item,views,video)) if stage==3 else []
            best=best_view(options,views)
            if item.get('parallel'):
                options.append((item['parallel'],item.get('parallelScore'),'Same registration'))
            cards.append(dict(label=('Vehicle ' if video else 'Plate ')+str(n),
                before=best['crop'],after=best['corrected'],options=options,
                place=(item.get('place') or {}).get('name'),frame=best.get('frame'),
                warning='Verify detection' if item.get('supplemental') or item.get('vehicle')==0 else '',
                score=best.get('score'),script=item.get('script',job.get('script'))))
    if not cards:
        for n,f in enumerate(job.get('frames') or [{}],1):
            cards.append(dict(label=('Video preview' if video else 'Image') if stage==1 else 'No reportable plate',
                before=f.get('original'),after=f.get('enhanced'),options=[],
                warning='Check unverified detections in Details' if stage>1 and job.get('tracks') else ''))
    accepted=set(job.get('acceptedCards',[]))
    for card in cards:
        token=hashlib.sha256(json.dumps([job['id'],stage,card],sort_keys=True).encode()).hexdigest()
        card.update(token=token,accepted=token in accepted)
    return cards


def accept_cards(job,choices):
    if job['status'] not in ('review','done') or not isinstance(choices,list) or not choices or any(type(k)!=str for k in choices):
        raise ValueError('Select current review items.')
    cards=review_cards(job)
    pending={c['token'] for c in cards if not c['accepted']}
    if not set(choices)<=pending or len(set(choices))!=len(choices):
        raise ValueError('Results changed. Reload the review list.')
    selected=set(choices)
    job['acceptedCards']=[c['token'] for c in cards if c['accepted'] or c['token'] in selected]
    record(job,'approved results')
    job['events'][-1]['items']=choices
    return len(job['acceptedCards'])==len(cards)


def action(key, op, expected=None, languages=None, revision=None):
    with condition:
        job = deepcopy(JOBS[key])
        status = job['status']
        if op=='accept':
            if revision!=str(job.get('revision',0)) or expected!=str(job['stage']):
                raise ValueError('Job changed. Reload the review list.')
            if job['stage']==2 and not job['crop'] and job.get('script')=='ask' and watchlist.targets(job):
                raise ValueError('Choose the language in Details first.')
            complete=accept_cards(job,languages)
            if complete and status=='review':
                op,languages='approve',None
            else:
                safety.audit(DATA,actor.get(),'approved results',key)
                persist(job)
                return
        if op == 'delete':
            safety.audit(DATA,actor.get(),'delete requested',key)
            if cluster:
                return cluster.remove(key)
            safety.mark(DATA/key)
            del JOBS[key]
            safety.cleanup(DATA,active)
            return
        if status in ('running','queued') and op == 'pause':
            job['status'] = 'paused'
        elif op == 'resume' and status in ('paused','stopped','failed','queued'):
            if any(k not in job for k in ('stage','index','total','source','mode','script','crop','frames')):
                raise ValueError('Incomplete saved job. Submit the original file again.')
            if not (DATA/key/job['source']).is_file():
                raise ValueError('The saved source is missing. Submit the original file again.')
            # A stopped approval is still an approval. Never skip review or process beyond EOF.
            review=job.pop('stoppedAtReview',False) or (
                status=='stopped' and job['index']>=job['total'] and
                (job['mode']=='guided' or (job['stage']==2 and job['script']=='ask' and not job['crop'])))
            job.update(status='review' if review else 'queued',error='')
            job.pop('interruptedAt',None)
            if not cluster and engine is not None:
                ensure_engine()
        elif op == 'stop' and status in ('review','queued','running','paused'):
            job['stoppedAtReview']=status=='review'
            job['status'] = 'stopped'
        elif op == 'approve' and status == 'review' and str(job['stage']) == expected:
            if job['stage']==2 and not job['crop']:
                items=watchlist.targets(job)
                if languages is None:
                    languages=[job['script']]*len(items)
                if job.get('video') and isinstance(languages,list) and len(languages)==1 and items:
                    languages=languages*len(items)
                    if languages[0]!='skip':
                        job['script']=languages[0]
                if not isinstance(languages,list) or len(languages)!=len(items) or any(x not in ('latin','arabic','persian','eg','ir','skip') for x in languages):
                    raise ValueError('Choose a language or skip each plate before continuing.')
                for item,script in zip(items,languages):
                    item['script']=script
            if job['stage']==(2 if job['crop'] else 3):
                job['acceptedCards']=[c['token'] for c in review_cards(job)]
            else:
                job.pop('acceptedCards',None)
            advance(job)
        else:
            raise ValueError('This job has changed. Check its current stage.')
        safety.audit(DATA,actor.get(),op,key)
        record(job,op)
        persist(job)


def record(job,event):
    job.setdefault('events',[]).append(dict(when=datetime.now(timezone.utc).isoformat(),event=event,stage=job['stage'],actor=actor.get()))


def submission_order(job):
    events=job.get('events') or [{}]
    return str(events[0].get('when','')) if isinstance(events,list) and isinstance(events[0],dict) else ''


def eligible():
    return min((j for j in JOBS.values() if j['status']=='queued'),key=submission_order,default=None)


def next_step():
    # Only the single local worker calls this while holding the queue lock.
    # A running job between frames remains runnable at its original FIFO position.
    return min((j for j in JOBS.values() if j['status'] in ('queued','running')),
               key=submission_order, default=None)


def queue_log(message):
    # Do not record plate numbers, file names or exception messages.
    try:
        with (DATA.parent/'queue.log').open('a',encoding='utf8') as f:
            f.write(datetime.now(timezone.utc).isoformat()+' '+message+'\n')
    except OSError:
        pass


def work_once():
    global active
    with condition:
        current=condition.wait_for(next_step,timeout=2)
        if not current:
            return False
        key=current['id']
        active=key
        for other in JOBS.values():
            if other is not current and other['status']=='running':
                other['status']='queued'
        current['status']='running'
        job=deepcopy(current)
        if job['index']==0:
            queue_log('starting stage '+str(job['stage']))
        condition.notify_all()
    try:
        if shutil.disk_usage(DATA).free<256*1024**2:
            raise ValueError('Low storage. Free space before submitting another job.')
        process(DATA/key, job)
        if job['index'] >= job['total']:
            record(job,'stage complete')
            if job['mode']=='guided' or (job['stage']==2 and job['script']=='ask' and not job['crop'] and watchlist.targets(job)):
                job['status']='review'
            else:
                advance(job)
    except Exception as exc:
        queue_log('processing error '+type(exc).__name__)
        msg = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else 'Processing failed. Check media format and available storage.'
        # Discard transient changes made before a decoder or OCR failure.
        job=deepcopy(current)
        job.update(status='failed', error=msg)
    with condition:
        if key not in JOBS or JOBS[key]['status'] in ('paused','stopped') or job['status']=='failed':
            close_stream(key)
        if key not in JOBS:
            safety.cleanup(DATA)
        elif JOBS[key]['status'] in ('running','queued'):
            retired = evidence_paths(JOBS[key])-evidence_paths(job)
            if job['status'] in ('queued','running'):
                job['status']='running' if next_step()['id']==key else 'queued'
            try:
                persist(job)
            except (OSError,ValueError) as exc:
                queue_log('checkpoint error '+type(exc).__name__)
                JOBS[key].update(status='failed',error='Checkpoint error. Check free storage before retrying.')
                condition.notify_all()
                close_stream(key)
            else:
                for filename in retired:
                    try:
                        (DATA/key/filename).unlink(missing_ok=True)
                    except OSError as exc:
                        queue_log('retired evidence cleanup deferred '+type(exc).__name__)
        active=None
    return True


def worker():
    last_cleanup=time.monotonic()
    while True:
        if not work_once() and time.monotonic()-last_cleanup>=30:
            last_cleanup=time.monotonic()
            with condition:
                safety.cleanup(DATA,active)


def recover_worker():
    global active
    with condition:
        key=active
        active=None
        if key is not None:
            try:
                close_stream(key)
            except Exception as exc:
                queue_log('decoder cleanup error '+type(exc).__name__)
            job=JOBS.get(key)
            if job and job['status'] in ('running','queued'):
                # Bound retries at a particular checkpoint so a bad job cannot starve the queue.
                point=[job['stage'],job['index']]
                if job.get('interruptedAt')==point:
                    job.update(status='failed',error='Processing stopped twice at the same step. Check queue.log and submit this file again.')
                else:
                    job.update(status='queued',interruptedAt=point)
                try:
                    persist(job)
                except Exception as exc:
                    queue_log('recovery checkpoint error '+type(exc).__name__)
                    job.update(status='failed',error='Cannot save processing state. Check storage and permissions.')
        condition.notify_all()


def supervise():
    # Restart only after the previous worker has exited. Never race a slow decoder.
    while True:
        thread=threading.Thread(target=worker,name='Platewise processor',daemon=True)
        thread.start()
        thread.join()
        queue_log('worker exited, restarting')
        try:
            recover_worker()
        except Exception as exc:
            queue_log('recovery error '+type(exc).__name__)
        time.sleep(.5)


def ensure_engine():
    global engine
    with condition:
        if engine is None or not engine.is_alive():
            engine=threading.Thread(target=supervise,name='Platewise queue supervisor',daemon=True)
            engine.start()
        condition.notify_all()


def partial_minimum(value):
    if not re.fullmatch(r'(?:[1-9]|1[0-5])',str(value)):
        raise ValueError('Choose between 1 and 15 known characters.')
    return int(value)


def upload(stream, size, args):
    name = args.get('name','')
    ext = Path(name).suffix.lower()
    mode = args.get('mode','guided')
    script = args.get('script','ask')
    if not re.fullmatch(r'[.][a-z0-9]{1,12}', ext):
        ext = '.bin'
    if not name or len(name)>512:
        raise ValueError('Choose a file with a shorter name.')
    if not 0 < size <= MAX_BYTES:
        raise ValueError(f'Select a nonempty file up to {MAX_BYTES//1048576} MiB.')
    if mode not in ('guided','auto') or script not in ('latin','arabic','persian','eg','ir','ask'):
        raise ValueError('Unknown processing option.')
    from plate_layout import grid_size
    grid=grid_size(args.get('grid',''))
    layout=args.get('layout','auto')
    if layout not in ('auto','single','stacked','parallel','dubai'):raise ValueError('Choose a valid plate layout.')
    key = uuid.uuid4().hex
    job = dict(id=key, name=name,layout=layout,grid=grid,markers=args.get('markers','1')!='0', source='input'+ext, mode=mode, script=script,
               minKnown=partial_minimum(args.get('minKnown',4)),
               crop=args.get('crop')=='1', status='queued', stage=1,
               index=0, progress=0, total=1, error='', sampling='', frames=[])
    if shutil.disk_usage(DATA).free<size+256*1024**2:
        raise ValueError('Insufficient local storage.')
    safety.audit(DATA,actor.get(),'upload started',key)
    record(job,'uploaded')
    folder = DATA/key
    folder.mkdir(mode=0o700)
    try:
        with (folder/job['source']).open('wb') as out:
            while size:
                block = stream.read(min(size, 1024**2))
                if not block:
                    raise ValueError('Upload interrupted.')
                out.write(block)
                size -= len(block)
        with condition:
            if not cluster and engine is not None:
                ensure_engine()
            persist(job)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    if not cluster:
        queue_log('upload queued')
    return {'id':key}


class Handler:
    def __init__(self,environ,start):
        self.headers={k[5:].replace('_','-').title():v for k,v in environ.items() if k.startswith('HTTP_')}
        self.headers['Content-Length']=environ.get('CONTENT_LENGTH') or '0'
        self.rfile=environ['wsgi.input']
        self.command=environ['REQUEST_METHOD']
        self.path=environ['PATH_INFO']+'?'+environ['QUERY_STRING']
        self.start=start

    def send(self,body,mime='application/json',code=200):
        if mime=='application/json':
            body=json.dumps(body,allow_nan=False)
        if isinstance(body,str):
            body=body.encode()
        policy="default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'"
        policy_referrer='no-referrer' if ORIGIN else 'same-origin'
        self.start(f'{code} {HTTPStatus(code).phrase}',[
            ('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),
            ('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),
            ('Cross-Origin-Resource-Policy','same-origin'),('Content-Security-Policy',policy),
            ('Referrer-Policy',policy_referrer)]+getattr(self,'extra',[]))
        return [body]

    def route(self):
        host = self.headers.get('Host')
        port = 8765
        if self.command not in ('GET','POST'):
            return self.send({'error':'Method not allowed'},code=405)
        url = urlsplit(self.path)
        args = dict(parse_qsl(url.query))
        path = url.path
        local=host in (f'localhost:{port}',f'127.0.0.1:{port}')
        if path=='/health' and local:
            ok=(cluster.healthy() if cluster else engine.is_alive() and shutil.disk_usage(DATA).free>256*1024**2)
            return self.send({'ready':ok},code=200 if ok else 503)
        if ORIGIN:
            # The application and identity proxy share an isolated loopback namespace.
            user=self.headers.get('X-Forwarded-Email','').strip().lower()
            if host!=urlsplit(ORIGIN).netloc or not re.fullmatch(r'[^, @]+@[^, @]+',user):
                return self.send({'error':'Company sign-in required'},code=403)
            admin=user in ADMINS
        else:
            if not local:
                return self.send({'error':'Local access only'},code=403)
            # Single-user mode trusts the dedicated workstation. Reject unrelated
            # web origins even on reads. All writes require a matching Origin below.
            if (self.headers.get('Origin','http://'+host)!='http://'+host or
                    self.headers.get('Sec-Fetch-Site','none') not in ('none','same-origin')):
                return self.send({'error':'Request origin rejected'},code=403)
            user,admin='workstation',True
        self.admin=admin
        actor.set(user)
        if self.command=='POST':
            if self.headers.get('Origin')!=(ORIGIN or 'http://'+host):
                return self.send({'error':'Request origin rejected'},code=403)
            restricted=path.endswith(('/delete','/forget','/teach')) or (path=='/api/watchlist' and not args.get('preview'))
            if restricted and not admin:
                return self.send({'error':'Administrator access required'},code=403)
        if cluster:
            return cluster.dispatch(self,path,args)
        return self.dispatch(path,args)

    def dispatch(self,path,args):
        limit=re.fullmatch('/api/jobs/([a-f0-9]{32})/(minimum|exclude)',path)
        if limit and self.command=='POST':
            with condition:
                job=deepcopy(JOBS[limit[1]])
                if not job.get('video') or job['crop'] or job['status'] not in ('review','done') or job['stage']!=3 or 'vehicleCount' not in job:
                    raise ValueError('Wait until video recognition finishes.')
                if limit[2]=='exclude':
                    index=int(args.get('index','-1'))
                    if not 0<=index<len(job['tracks']) or args.get('value') not in ('0','1'):
                        raise ValueError('Invalid detection.')
                    exclude=args['value']=='1'
                    job['tracks'][index]['excluded']=exclude
                    change=('excluded detection ' if exclude else 'restored detection ')+str(index+1)
                else:
                    job['minKnown']=partial_minimum(args.get('value'))
                    change='minimum partial characters '+str(job['minKnown'])
                from tracks import group_sightings
                group_sightings(job)
                record(job,change)
                safety.audit(DATA,actor.get(),change,job['id'])
                persist(job)
            return self.send({'ok':True})
        if path=='/api/settings':
            return self.send(dict(account=safety.digest(actor.get()),admin=self.admin,shared=bool(ORIGIN),localAlert=LOCAL_ALERT,maxMiB=MAX_BYTES//1048576))
        if path=='/health':
            ok=(cluster.healthy() if cluster else engine.is_alive() and shutil.disk_usage(DATA).free>256*1024**2)
            return self.send({'ready':ok},code=200 if ok else 503)
        if path=='/api/watchlist':
            if self.command=='GET':
                return self.send(watched)
            size=int(self.headers.get('Content-Length',0))
            if not 0<=size<=32*1024**2:
                raise ValueError('Upload up to 32 MB.')
            try:
                kind=args.get('kind','txt')
                if kind in ('listimage','vehicle','plateimage'):
                    return self.send(watchlist.photo(self.rfile.read(size),kind,args.get('script')))
                entries=watchlist.parse(self.rfile.read(size),kind,args.get('digits'))
            except (UnicodeError,zipfile.BadZipFile,KeyError,IndexError,OSError):
                raise ValueError('Check the file format. Use UTF-8 text, CSV or XLSX.') from None
            if args.get('preview'):
                return self.send(entries)
            safety.audit(DATA,actor.get(),'watchlist replacement requested')
            if cluster:
                return cluster.replace_watch(self,entries,args)
            with condition:
                tmp=DATA/'watch.tmp'
                tmp.write_text(json.dumps(entries))
                tmp.replace(DATA/'watch.json')
                watched[:]=entries
                for current in list(JOBS.values()):
                    if current['stage']==3:
                        persist(current)
            return self.send(entries)
        if path=='/api/alphabet' and self.command=='GET':
            return self.send(learning.stats())
        if self.command == 'POST':
            if path.startswith('/api/alphabet/'):
                length=int(self.headers.get('Content-Length',0))
                if not 0<=length<=100*1024**2:
                    raise ValueError('Choose a smaller file.')
                data=self.rfile.read(length)
                if path in ('/api/alphabet/teach','/api/alphabet/forget'):
                    safety.audit(DATA,actor.get(),path+' requested')
                c=args.get('label','')
                try:
                    if path=='/api/alphabet/teach':
                        return self.send(learning.teach(data,c))
                    if path=='/api/alphabet/predict':
                        return self.send(learning.predict(data))
                    if path=='/api/alphabet/forget':
                        return self.send(learning.forget(c))
                except (OSError,zipfile.BadZipFile,RuntimeError):
                    raise ValueError('Check the image or labeled ZIP file.') from None
            match=re.fullmatch('/api/jobs/([a-f0-9]{32})/decision',path)
            if match:
                with condition:
                    j=deepcopy(JOBS[match[1]])
                    label=args.get('choice')
                    key=args.get('hit')
                    if label not in ('confirmed','dismissed') or j['status'] not in ('review','done') or j['stage']!=3:
                        raise ValueError('Finish recognition and check the source first.')
                    hits=safety.matches(j,watched)
                    if not any(h['key']==key for h in hits):
                        raise ValueError('Match changed. Reopen the results.')
                    if key in j['reviews']:
                        return self.send({'error':'Match already reviewed.'},code=409)
                    j['reviews'][key]=dict(status=label,actor=actor.get(),when=safety.timestamp())
                    record(j,'watchlist '+label)
                    safety.audit(DATA,actor.get(),'watchlist '+label,j['id'])
                    persist(j)
                return self.send({'ok':True})
            correction=re.fullmatch('/api/jobs/([a-f0-9]{32})/(correct|place)',path)
            if correction:
                size=int(self.headers.get('Content-Length',0))
                if not 0<=size<=128:
                    raise ValueError('Enter a short plate reading.')
                text=self.rfile.read(size).decode().strip()
                with condition:
                    j=deepcopy(JOBS[correction[1]])
                    targets=j['tracks'] if j.get('video') else j['frames'][0]['plates']
                    k=int(args['index'])
                    if j['status'] not in ('review','done') or j['stage']!=3 or not 0<=k<len(targets):
                        raise ValueError('The recognition stage must be complete.')
                    if correction[2]=='place':
                        if len(text)>48 or any(not(c.isalnum() or c in " -·.'") for c in text):
                            raise ValueError('Enter a country or city name.')
                        targets[k]['place']=dict(name=text,source='Reviewer') if text else None
                    else:
                        from plate_layout import compact
                        targets[k]['correction']=compact(text)
                    if j.get('video') and 'vehicleCount' in j:
                        from tracks import group_sightings
                        group_sightings(j)
                    event='updated place' if correction[2]=='place' else 'corrected reading'
                    safety.audit(DATA,actor.get(),event,j['id'])
                    record(j,event+' '+str(k+1))
                    persist(j)
                return self.send({'ok':True})
            if path=='/api/jobs':
                return self.send(upload(self.rfile,int(self.headers.get('Content-Length',0)),args))
            m = re.fullmatch('/api/jobs/([a-f0-9]{32})/([a-z]+)',path)
            if m:
                length=int(self.headers.get('Content-Length',0))
                if not 0<=length<=1024*1024:
                    raise ValueError('Invalid request.')
                choices=json.loads(self.rfile.read(length)) if length else None
                action(*m.groups(),args.get('stage'),choices,args.get('revision'))
                return self.send({'ok':True})
        elif re.fullmatch('/api/jobs/[a-f0-9]{32}/cards',path):
            with condition:
                job=JOBS[path.split('/')[3]]
                if job['status'] not in ('review','done'):
                    raise ValueError('Job no longer available for review.')
                return self.send(dict(stage=job['stage'],revision=job.get('revision',0),
                    needsLanguage=bool(job['stage']==2 and not job['crop'] and job.get('script')=='ask' and watchlist.targets(job)),
                    cards=review_cards(job)))
        elif path=='/api/jobs':
            with condition:
                ordered=sorted(JOBS.values(),key=submission_order)
                if args.get('export')=='excel':
                    selected=args.get('job')
                    return self.send([row for j in ordered if j['status']=='done' and not j['crop']
                                      and (not selected or selected==j['id']) for row in export_rows(j)])
                if 'detail' in args:
                    fields=('id','name','stage','status','progress','mode','script','minKnown','crop','scanned','video','alerts','revision','owner','processor')
                    snapshot=[deepcopy(j) if j['id']==args['detail'] else
                              {k:j[k] for k in fields if k in j}
                              for j in ordered]
                else:
                    snapshot=deepcopy(ordered)
            return self.send(snapshot)
        elif path.startswith('/report/'):
            with condition:
                job = JOBS[path[8:]]
                if job['status']!='done':
                    raise ValueError('Review the remaining stages first.')
            return self.send(render(job),'text/html; charset=utf-8')
        elif path=='/' or re.fullmatch('/static/(index.html|compare.html|compare.js|workbooks.js|app.js|training.js|print.js|style.css|car.jpg)',path):
            file = ROOT/'static'/('index.html' if path=='/' else path[8:])
            return self.send(file.read_bytes(),mimetypes.guess_type(file)[0])
        else:
            m = re.fullmatch('/media/([a-f0-9]{32})/([0-9]+-[a-z0-9]+[.]png)',path)
            if m and m[1] in JOBS:
                return self.send((DATA/m[1]/m[2]).read_bytes(),'image/png')
        raise KeyError()


def application(environ,start):
    handler=Handler(environ,start)
    try:
        return handler.route()
    except (KeyError,FileNotFoundError):
        return handler.send({'error':'Not found'},code=404)
    except ValueError as exc:
        return handler.send({'error':str(exc)},code=400)
    except Exception:
        traceback.print_exc()
        return handler.send({'error':'Unable to complete request.'},code=500)


def restore():
    DATA.mkdir(mode=0o700, parents=True,exist_ok=True)
    safety.cleanup(DATA)
    if (DATA/'watch.json').exists():
        watched[:]=json.loads((DATA/'watch.json').read_text())
    for saved in sorted(DATA.glob('*/state.json'),key=lambda p:p.stat().st_mtime):
        try:
            j=json.loads(saved.read_text())
            if j['id']!=saved.parent.name or not re.fullmatch('[a-f0-9]{32}',j['id']):
                raise ValueError('Unexpected job identifier')
            if j.get('status') in ('running','queued') and any(k not in j for k in ('stage','index','total','source','mode','script','crop','frames')):
                j.update(status='failed',error='Incomplete previous job. Submit the source again.')
                j.setdefault('stage',1)
                j.setdefault('frames',[])
                j.setdefault('crop',False)
            if j['status']=='running':
                j['status']='queued'
            # A list update can be interrupted between replacing watch.json and refreshing jobs.
            j['alerts']=safety.matches(j,watched)
            JOBS[j['id']]=j
        except (ValueError,OSError,KeyError):
            print('Check damaged job record',saved.parent.name,flush=True)


if __name__=='__main__':
    from waitress import serve
    os.umask(0o077)
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=(DATA/'service.lock').open('a')
    if sys.platform=='win32':
        import msvcrt
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    else:
        import fcntl
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if (ORIGIN or ADMINS) and (not ORIGIN.startswith('https://') or not ADMINS):
        raise ValueError('Configure a private HTTPS origin and administrator identities.')
    restore()
    queue_log('starting local queue')
    ensure_engine()
    print('Platewise http://127.0.0.1:8765',flush=True)
    serve(application,listen='127.0.0.1:8765',threads=5,connection_limit=48,
          max_request_body_size=MAX_BYTES+1,channel_timeout=180)
