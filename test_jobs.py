import io
import tempfile
import threading
import time
import unittest
from pathlib import Path

import cv2
import numpy as np
import server
from report import render
from vision import ALPHABET, _interpret


class Jobs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        server.DATA = Path(cls.temp.name)
        threading.Thread(target=server.worker,daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def add(self, name, data, **opts):
        return server.upload(io.BytesIO(data),len(data),dict({'name':name,'script':'latin'},**opts))['id']

    def wait(self, key, status):
        with server.condition:
            self.assertTrue(server.condition.wait_for(
                lambda:server.JOBS[key]['status'] in (status,'failed'),timeout=40))
            j = server.JOBS[key]
            self.assertEqual(j['status'],status,j['error'])
            return j

    def test_video_and_image(self):
        path = server.DATA/'clip.mp4'
        out = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),8,(960,320))
        img = cv2.resize(cv2.imread('static/car.jpg'),(960,320))
        for i in range(15):
            out.write(img)
        out.release()
        with server.condition:
            v = self.add('clip.mp4',path.read_bytes(),mode='auto')
            server.action(v,'pause')
            a = self.add('<sample>.jpg',Path('static/car.jpg').read_bytes())
        for stage in [1,2,3]:
            job = self.wait(a,'review')
            self.assertEqual(job['stage'],stage)
            with self.assertRaises(ValueError):
                server.action(a,'approve',str(stage-1))
            server.action(a,'approve',str(stage))
        report = render(self.wait(a,'done'))
        self.assertIn('KX4827',report)
        self.assertIn('&lt;sample&gt;',report)
        self.assertEqual(server.JOBS[v]['status'],'paused')
        server.action(v,'resume')
        job = self.wait(v,'done')
        self.assertEqual(job['scanned'],15)
        self.assertEqual(len(job['tracks']),1)
        self.assertEqual(job['tracks'][0]['result']['text'],'KX4827')
        self.assertIn('KX4827',render(job))
        for key in [a,v]:
            server.action(key,'delete')
            self.assertFalse((server.DATA/key).exists())

    def test_stop_bad_and_empty(self):
        data = cv2.imencode('.png',np.zeros((80,160,3),np.uint8))[1].tobytes()
        key = self.add('empty.png',data)
        self.wait(key,'review')
        server.action(key,'stop')
        self.assertEqual(server.JOBS[key]['status'],'stopped')
        self.wait(self.add('bad.jpg',b'damaged'),'failed')
        key = self.add('none.png',data,crop='1',mode='auto')
        self.assertIn('No plate detected',render(self.wait(key,'done')))

    def test_language_gate_and_short_sighting(self):
        path=server.DATA/'brief.mp4'
        video=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),9,(960,320))
        scene=cv2.resize(cv2.imread('static/car.jpg'),(960,320))
        for i in range(25):
            video.write(scene if i==13 else np.zeros_like(scene))
        video.release()
        k=self.add('brief.mp4',path.read_bytes(),mode='auto',script='ask')
        j=self.wait(k,'review')
        self.assertEqual(j['stage'],2)
        self.assertEqual(j['scanned'],25)
        self.assertEqual(j['tracks'][0]['start'],13)
        with self.assertRaises(ValueError):
            server.action(k,'approve','2')
        server.action(k,'approve','2',['latin'])
        self.assertIn('KX4827',render(self.wait(k,'done')))
        server.action(k,'delete')

    def test_uncertainty(self):
        probs = np.zeros((4,len(ALPHABET)))
        probs[0,1]=probs[1,2]=1
        probs[2,3:5]=probs[3,5:7]=.5
        result = _interpret(probs)
        self.assertEqual(result[0]['text'],'12??')
        self.assertEqual(len(result),3)
