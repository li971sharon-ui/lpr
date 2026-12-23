"""Offline HA regression with isolated temporary data and real decoder processes."""
import io,json,os,sys,subprocess,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import server as s
import cluster as c

def request(path,data=None,user='a@corp.test'):
    body=data or b''
    url,_,query=path.partition('?')
    status=[]
    def start(code,headers):
        status.extend([int(code.split()[0]),dict(headers)])
    result=b''.join(s.application({'HTTP_HOST':'pw.corp.test','HTTP_ORIGIN':'https://pw.corp.test',
        'HTTP_X_FORWARDED_EMAIL':user,'PATH_INFO':url,'QUERY_STRING':query,
        'REQUEST_METHOD':'GET' if data is None else 'POST','CONTENT_LENGTH':str(len(body)),
        'wsgi.input':io.BytesIO(body)},start))
    return status[0],json.loads(result),status[1]


class Shared(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.root=root
        (root/'.jobs').mkdir()
        self.enterContext(patch.multiple(s,DATA=root/'.jobs',JOBS={},cluster=c,ORIGIN='https://pw.corp.test',
                                         ADMINS={'a@corp.test'},watched=[]))
        self.enterContext(patch.multiple(c,cache={},watch_digest=None))
        self.workers=[]
        self.addCleanup(self.cleanup_workers)

    def cleanup_workers(self):
        for w in self.workers:
            if w.poll() is None:
                w.kill()
            w.wait(timeout=15)

    def worker(self,label):
        code='import cluster;cluster.POD='+repr(label)+';cluster.main("worker")'
        w=subprocess.Popen([sys.executable,'-c',code],env=dict(os.environ,PLATEWISE_DATA=str(self.root)))
        self.workers.append(w)
        return w

    def add(self,content,mode='auto',name='test.jpg',user='a@corp.test'):
        code,res,_=request('/api/jobs?name='+name+'&mode='+mode+'&script=latin',content,user)
        self.assertEqual(code,200,res)
        return res['id']

    def wait(self,key,check):
        start=time.monotonic()
        while time.monotonic()-start<150:
            j=c.read(s.DATA/key)
            if check(j):
                return j
            if j['status']=='failed':
                self.fail(j['error'])
            time.sleep(.025)
        self.fail((key,j['status'],j['index']))

    def test_web_replicas(self):
        k = self.add(Path('static/car.jpg').read_bytes(),mode='guided')
        self.assertTrue(c.cycle())
        self.assertTrue(request('/api/settings')[1]['admin'])
        self.assertFalse(request('/api/settings',user='b@corp.test')[1]['admin'])
        rev=c.read(s.DATA/k)['revision']
        url='/api/jobs/'+k+'/approve?stage=1&revision='+str(rev)
        procs=[]
        for user in ['a@corp.test','b@corp.test']:
            code=("import cluster as c,server as s; from test_cluster import request;"
                  "s.cluster=c;print(request("+repr(url)+",b'',"+repr(user)+")[0])")
            procs.append(subprocess.Popen([sys.executable,'-c',code],stdout=subprocess.PIPE,
                env=dict(os.environ,PLATEWISE_DATA=str(self.root),PLATEWISE_ORIGIN='https://pw.corp.test',
                         PLATEWISE_ADMINS='a@corp.test')))
        self.assertEqual(sorted(int(p.communicate(timeout=30)[0]) for p in procs),[200,409])
        job=request('/api/jobs')[1][0]
        self.assertEqual(job['stage'],2)
        self.assertEqual(sum(e['event']=='approve' for e in job['events']),1)

    def test_controls(self):
        k=self.add(Path('static/car.jpg').read_bytes(),user='b@corp.test')
        prefix='/api/jobs/'+k+'/'
        self.assertEqual(request(prefix+'delete?revision=1',b'','b@corp.test')[0],403)
        self.assertEqual(request(prefix+'pause?revision=1',b'')[0],200)
        self.assertFalse(c.cycle())
        self.assertEqual(request(prefix+'resume?revision=2',b'')[0],200)
        self.assertTrue(c.cycle())
        job=request('/api/jobs')[1][0]
        self.assertEqual(job['owner'],'b@corp.test')
        self.assertEqual(job['status'],'done')
        self.assertTrue(job['frames'][0]['plates'])
        q=prefix+'correct?index=0&revision='+str(job['revision'])
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda u:request(q,b'KX4827',u)[0],['a@corp.test','b@corp.test']))
        self.assertEqual(sorted(results),[200,409])
        rev=request('/api/watchlist')[2]['X-Watch-Revision']
        url='/api/watchlist?revision='+rev
        self.assertEqual(request(url,b'KX4827')[0],200)
        self.assertEqual(request(url,b'ABC')[0],409)
        j=request('/api/jobs')[1][0]
        self.assertEqual(j['alerts'][0]['plate'],'KX4827')
        self.assertEqual(request(prefix+'delete?revision='+str(j['revision']),b'')[0],200)
        self.assertEqual(request('/api/jobs')[1],[])
        c.reap()
        self.assertFalse((s.DATA/k).exists())

    def test_parallel_recovery(self):
        p=self.root/'test.mp4'
        out=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*'mp4v'),10,(960,320))
        photo=cv2.resize(cv2.imread('static/car.jpg'),(960,320))
        for i in range(36):
            im=photo.copy()
            im[:20,:20]=i*5
            out.write(im)
        out.release()
        keys=[self.add(p.read_bytes(),name='movie.mp4') for _ in range(2)]
        workers={n:self.worker(n) for n in ('alpha','beta')}
        j=self.wait(keys[0],lambda v:v.get('scanned',0)>=2)
        other=self.wait(keys[1],lambda v:v.get('scanned',0)>=1)
        self.assertNotEqual(j['processor'],other['processor'])
        w=workers[j['processor']]
        w.kill()
        w.wait(timeout=10)
        self.worker('replacement')
        for key in keys:
            done=self.wait(key,lambda v:v['status']=='done')
            self.assertEqual(done['scanned'],36)
            self.assertEqual(sum(e['event']=='stage complete' for e in done['events']),3)
            self.assertEqual(sum(e['event']=='reclaimed checkpoint' for e in done['events']),int(key==keys[0]))
            self.assertEqual(len(done['tracks']),1)
            self.assertEqual(done['tracks'][0]['count'],36)
        print('Parallel video processing, forced worker loss, 72/72 frames verified')

if __name__=='__main__':
    unittest.main()
