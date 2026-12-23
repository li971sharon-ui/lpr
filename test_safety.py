import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import server as s
import safety
import retention


class Safety(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base=Path(t.name)
        data=self.base/'.jobs'
        data.mkdir()
        self.enterContext(patch.multiple(s,DATA=data,JOBS={},watched=[],ORIGIN='',ADMINS=set(),active=None,cluster=None))
        self.key='a'*32

    def call(self,path,method='GET',cookie='',body=b'',origin='http://127.0.0.1:8765',host='127.0.0.1:8765',site='none'):
        result=[]
        def start(status,headers):
            result.extend([int(status[:3]),dict(headers)])
        path,_,qs=path.partition('?')
        content=b''.join(s.application(dict(HTTP_COOKIE=cookie,HTTP_HOST=host,HTTP_SEC_FETCH_SITE=site,**({} if origin is None else {'HTTP_ORIGIN':origin}),
            REQUEST_METHOD=method,PATH_INFO=path,QUERY_STRING=qs,CONTENT_LENGTH=str(len(body)),**{'wsgi.input':io.BytesIO(body)}),start))
        return result[0],result[1],content

    def job(self):
        j=dict(id=self.key,name='private.jpg',mode='auto',script='latin',status='done',
            frames=[dict(plates=[dict(crop='c',correction='ABC1234')])],stage=3,crop=False,events=[],sampling='')
        (s.DATA/self.key).mkdir()
        with s.condition:
            s.persist(j)
        return j

    def test_workstation_direct_access(self):
        status,headers,body=self.call('/')
        self.assertEqual(status,200)
        self.assertNotIn(b'lockSession',body)
        self.assertNotIn(b'/unlock',body)
        self.assertNotIn('Set-Cookie',headers)
        self.assertEqual(self.call('/api/jobs')[0],200)
        self.assertEqual(self.call('/api/settings',cookie='pw_session=obsolete')[0],200)
        self.assertFalse((self.base/'access-code.txt').exists())

    def test_local_origin(self):
        for origin in ('null','','https://other.test','http://127.0.0.1:8766'):
            self.assertEqual(self.call('/api/watchlist','POST',body=b'[]',origin=origin)[0],403)
        self.assertEqual(self.call('/api/jobs',origin='https://other.test')[0],403)
        self.assertEqual(self.call('/api/jobs',site='cross-site')[0],403)
        self.assertEqual(self.call('/api/settings',host='remote.test')[0],403)
        self.assertEqual(self.call('/api/watchlist','POST',origin=None)[0],403)
        self.assertEqual(self.call('/',origin=None)[0],200)

    def test_shared_still_requires_identity(self):
        with patch.object(s,'ORIGIN','https://company.test'):
            self.assertEqual(self.call('/')[0],403)
            self.assertEqual(self.call('/api/jobs',host='company.test')[0],403)
            self.assertEqual(self.call('/')[1]['Referrer-Policy'],'no-referrer')

    def test_pending_delete_restart(self):
        self.job()
        s.active=self.key
        s.action(self.key,'delete')
        self.assertTrue((s.DATA/self.key/'deleted.json').exists())
        s.restore()
        self.assertFalse((s.DATA/self.key).exists())
        self.assertFalse(s.JOBS)

    def test_cleanup_retry(self):
        self.job()
        with patch('safety.shutil.rmtree',side_effect=PermissionError):
            s.action(self.key,'delete')
        self.assertTrue((s.DATA/('.trash-'+self.key)).exists())
        safety.cleanup(s.DATA)
        self.assertFalse((s.DATA/('.trash-'+self.key)).exists())

    def test_decision_and_correction(self):
        s.watched.append('ABC1234')
        cookie=''
        hit=self.job()['alerts'][0]
        self.assertNotIn('decision',hit)
        url='/api/jobs/'+self.key+'/decision?choice=confirmed&hit='+hit['key']
        self.assertEqual(self.call(url,'POST',cookie)[0],200)
        self.assertEqual(self.call(url,'POST',cookie)[0],409)
        self.assertEqual(s.JOBS[self.key]['alerts'][0]['decision']['status'],'confirmed')
        self.assertEqual(self.call('/api/jobs/'+self.key+'/correct?index=0','POST',cookie,b'ABC1235')[0],200)
        self.assertFalse(s.JOBS[self.key]['reviews'])
        self.assertEqual(self.call(url,'POST',cookie)[0],400)
        self.assertNotIn('ABC1234',(s.DATA/'audit.jsonl').read_text())

    def test_audit_integrity(self):
        for _ in range(3):
            safety.audit(s.DATA,'reviewer','approved',self.key)
        file=s.DATA/'audit.jsonl'
        self.assertEqual(len(safety.verify(file)),64)
        file.write_bytes(file.read_bytes().replace(b'approved',b'edited',1))
        with self.assertRaises(ValueError):
            safety.verify(file)

    def test_retention_plan(self):
        s.watched.append('ABC1234')
        self.job()
        p=s.DATA/self.key/'state.json'
        os.utime(p,(0,0))
        self.assertFalse(list(retention.inspect(self.base,7,'jobs')))
        j=json.loads(p.read_text())
        j['alerts']=[]
        p.write_text(json.dumps(j))
        os.utime(p,(0,0))
        self.assertEqual(list(retention.inspect(self.base,7,'jobs')),[p])
        self.assertTrue(p.is_file())
