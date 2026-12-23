"""Exercise the private gateway trust boundary with synthetic identities."""
import io
import unittest
from unittest.mock import patch
import server


class AccessTest(unittest.TestCase):
    def call(self,method,path,origin='https://plates.example.test',email='reviewer@example.test'):
        status=[]
        env=dict(HTTP_HOST='plates.example.test',HTTP_X_FORWARDED_EMAIL=email,HTTP_ORIGIN=origin,
                 PATH_INFO=path,QUERY_STRING='',REQUEST_METHOD=method,CONTENT_LENGTH='0')
        env['wsgi.input']=io.BytesIO()
        with patch.object(server,'ORIGIN','https://plates.example.test'),patch.object(server,'ADMINS',{'admin@example.test'}):
            body=server.application(env,lambda line,headers:status.append(line))
        return status[0][:3],body[0]

    def test_gateway_identity(self):
        self.assertEqual(self.call('GET','/api/settings',email='')[0],'403')
        self.assertIn(b'"admin": false',self.call('GET','/api/settings')[1])
        self.assertIn(b'"admin": true',self.call('GET','/api/settings',email='admin@example.test')[1])

    def test_reviewer_restrictions(self):
        for path in ['/api/alphabet/teach','/api/watchlist','/api/jobs/'+'0'*32+'/delete']:
            self.assertEqual(self.call('POST',path)[0],'403')
        self.assertEqual(self.call('POST','/api/jobs',origin='https://elsewhere.test')[0],'403')


class DirectoryTest(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        self.site=json.loads((Path(__file__).parent/'deploy/directory.example.json').read_text())

    def test_profiles(self):
        from deploy.active_directory import configure
        for mode,issuer in [('entra','login.microsoftonline.com/'),('adfs','adfs.example.invalid/adfs'),('ldaps','login.example.invalid/dex')]:
            env,bridge=configure(dict(self.site,mode=mode),'c'*40,'p$private')
            self.assertIn('https://'+issuer,env)
            self.assertNotIn('p$private',env+str(bridge))
            if mode=='ldaps':
                ldap=bridge['connectors'][0]['config']
                self.assertFalse(ldap['insecureSkipVerify'])
                self.assertEqual(ldap['bindPW'],'$PLATEWISE_BIND')
                self.assertTrue(ldap['host'].endswith(':636'))
                self.assertFalse(bridge['enablePasswordDB'])
                self.assertIn('groups',env)
            else:
                self.assertIsNone(bridge)

    def test_invalid_settings(self):
        from deploy.active_directory import configure
        for changes in [dict(mode='adfs',issuer='http://untrusted.test'),dict(mode='ldaps'),
                        dict(reviewer_group=''),dict(ip='0.0.0.0'),dict(host='host/path'),dict(mode='local')]:
            with self.assertRaises(ValueError):
                configure(dict(self.site,**changes))
