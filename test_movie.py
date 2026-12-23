import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile,json,io
import numpy as np
import cv2
import server as s, tracks, watchlist, vision
from restoration import line_restore


def track(n,start,end,text,vehicle=.8):
    return dict(number=n,start=start,end=end,count=end-start+1,context=[120]*96,
                views=[dict(score=.9,crop='crop',quality=.9,readings=[dict(text=text)])],
                vehicle=vehicle,result=dict(text=text,score=.99))


class MovieTests(unittest.TestCase):
    def test_reappearance(self):
        a,b,c=track(1,0,15,'ABC1234'),track(2,90,102,'ABC1234'),track(3,20,30,'ABC1?34')
        j=dict(script='latin',sampling='',tracks=[a,b,c],video=True,stage=3,groupingPending=True)
        self.assertFalse(watchlist.matches(j,['ABC1234']))
        tracks.group_sightings(j)
        self.assertEqual(j['vehicleCount'],1)
        self.assertEqual(len(watchlist.matches(j,['ABC1234'])),1)
        b['correction']='ABC1235'
        tracks.group_sightings(j)
        self.assertEqual(j['vehicleCount'],2)
        self.assertNotIn('duplicateOf',b)

    def test_coexisting(self):
        j=dict(script='latin',sampling='',tracks=[track(1,0,20,'ABC1234'),track(2,1,15,'ABC1234')])
        tracks.group_sightings(j)
        self.assertEqual(j['vehicleCount'],2)

    def test_sign_is_recoverable_and_silent(self):
        j=dict(script='latin',video=True,stage=3,sampling='',tracks=[track(1,0,45,'EXIT123',0)])
        tracks.group_sightings(j)
        self.assertEqual(j['uncheckedCount'],1)
        self.assertFalse(watchlist.matches(j,['EXIT123']))
        j['tracks'][0]['correction']='ABC1234'
        tracks.group_sightings(j)
        self.assertEqual(len(watchlist.matches(j,['ABC1234'])),1)

    def test_camera_car(self):
        img=cv2.imread('static/car.jpg')
        boxes=vision.vehicle_boxes(img)
        self.assertGreater(vision.vehicle_support(vision.detect(img,img)[0]['box'],boxes),0)
        self.assertEqual(vision.vehicle_support([0,0,80,20],[(0,40,400,300,.92)]),0)

    def test_progressive_reading(self):
        def row(i,s):return i,[(c,.99) for c in s],[.8]*6
        rows=[row(1,'ABC12'),row(2,'ABC123'),row(3,'ABC12345')]
        self.assertEqual(tracks.progressive(rows,None)['text'],'ABC12345')
        self.assertIsNone(tracks.progressive(rows+[row(4,'ABC12346')],None))

    def test_motion_filter(self):
        a=np.full((48,210),200,np.uint8)
        cv2.putText(a,'ABC123',(12,36),0,1.2,20,2)
        b=cv2.blur(a,(9,1))
        out=line_restore(b,9,0)
        self.assertLess(cv2.norm(out,a),cv2.norm(b,a))

    def test_fifo_and_movie_language(self):
        with tempfile.TemporaryDirectory() as temp,patch.multiple(s,DATA=Path(temp),JOBS={},cluster=None,watched=[]):
            for n in [3,1,2]:
                key=str(n)*32
                (Path(temp)/key).mkdir()
                s.JOBS[key]=dict(id=key,stage=2,crop=False,mode='auto',video=True,script='ask',status='queued',events=[dict(when=str(n))],tracks=[{},{}])
            self.assertEqual(s.eligible()['id'],'1'*32)
            s.JOBS['1'*32]['status']='review'
            self.assertEqual(s.eligible()['id'],'2'*32)
            s.action('1'*32,'approve','2',['ir'])
            self.assertEqual([x['script'] for x in s.eligible()['tracks']],['ir','ir'])
            self.assertEqual(s.eligible()['id'],'1'*32)

    def test_minimum_after_matching(self):
        a=track(1,0,20,'ABC?123')
        b=track(2,41,60,'ABC4123')
        j=dict(script='latin',sampling='',tracks=[a],video=True,stage=3,minKnown=7)
        tracks.group_sightings(j)
        self.assertTrue(a['belowMinimum'])
        self.assertFalse(watchlist.matches(j,['ABC4123']))
        j['minKnown']=6
        tracks.group_sightings(j)
        self.assertEqual(len(watchlist.matches(j,['ABC4123'])),1)
        j['tracks'].append(b)
        for k in (1,6,15):
            j['minKnown']=k
            tracks.group_sightings(j)
            self.assertEqual(j['vehicleCount'],1)
            self.assertEqual(a['duplicateOf'],2)
            self.assertEqual([hit['kind'] for hit in watchlist.matches(j,['ABC4123'])],['Exact match'])
        for bad in ('',0,'2.5',16,'abc'):
            with self.assertRaises(ValueError):
                s.partial_minimum(bad)

    def test_curb_at_vehicle_edge(self):
        boxes=[(10,20,410,320,.88)]
        self.assertEqual(vision.vehicle_support([150,304,270,328],boxes),0)
        self.assertEqual(vision.vehicle_support([150,205,270,229],boxes),.88)

    def test_independent_support(self):
        t=track(1,0,20,'ABC?123')
        t.update(checkedFrame=1,vehicleFrames=[0])
        j=dict(script='latin',video=True,stage=3,sampling='',tracks=[t])
        tracks.group_sightings(j)
        self.assertTrue(t['uncertain'])
        t['vehicleFrames'].append(1)
        tracks.group_sightings(j)
        t['views'][0]['frame']=0
        t['views'].append(dict(t['views'][0]))
        def check(entries):
            return watchlist.matches(j,entries)
        self.assertIn('holdReason',check(['ABCD123'])[0])
        t['views'][1]['frame']=1
        self.assertNotIn('holdReason',check(['ABCD123'])[0])
        self.assertEqual(sum('holdReason' in h for h in check(['ABCD123','ABCE123'])),2)
        t.update(correction='ABCD123',excluded=True)
        tracks.group_sightings(j)
        self.assertFalse(check(['ABCD123']))
        t['excluded']=False
        tracks.group_sightings(j)
        self.assertEqual(len(check(['ABCD123'])),1)

    def test_persian_repeat(self):
        def row(i,s):return i,[(c,.99) for c in s],[.8]*6
        rows=[row(1,'۱۲ب۳۴'),row(2,'۱۲ب۳۴۵'),row(3,'۱۲ب۳۴۵۶۷')]
        self.assertIsNone(tracks.progressive(rows,None,True))
        self.assertEqual(tracks.progressive(rows+[row(4,'۱۲ب۳۴۵۶۷')],None,True)['text'],'۱۲ب۳۴۵۶۷')

    def test_compact_report(self):
        from report import render
        a,b=track(1,0,8,'ABC1234'),track(2,15,27,'ABC1234')
        for t in (a,b):
            t.update(overview='overview.png')
            t['views'][0].update(frame=t['start'],time=0,box=[0,0,100,30],crop=str(t['number'])+'.png',
                readings=[dict(text='ABC1234',score=.95),dict(text='ABC12',score=.99),
                          dict(text='ABC1235',score=.6),dict(text='ABC1235',score=.83)])
        a['views'][0]['quality']=.6
        j=dict(script='latin',sampling='',tracks=[a,b],video=True,stage=3,crop=False,mode='auto',name='movie')
        tracks.group_sightings(j)
        html=render(j)
        self.assertEqual(html.count('<section class="vehicle">'),1)
        summary,evidence=html.split('<details>')
        self.assertEqual(summary.count('<img'),1)
        self.assertIn('2.png',summary)
        self.assertEqual(summary.count('ABC1234'),1)
        self.assertEqual(summary.count('ABC1235'),1)
        self.assertIn('83.0%',summary)
        self.assertNotIn('ABC12<',summary)
        self.assertIn('ABC12<',evidence)
        self.assertIn('1.png',evidence)
        self.assertIn('2.png',evidence)

    def test_report_normalization(self):
        from report import interpretations
        item=dict(readings=[dict(text='۱۲ب۳۴۵',score=.9),dict(text='12ب345',score=.87)])
        self.assertEqual(len(list(interpretations(item,[item],False))),1)
        item['correction']='۱۲ب۳۴۶'
        self.assertEqual(list(interpretations(item,[item],False))[0],('۱۲ب۳۴۶',None,'Reviewer'))
