import io
import tempfile
from pathlib import Path
import unittest
import zipfile
import cv2
import numpy as np
from openpyxl import Workbook
import learning
import tracks
import watchlist


class Workflow(unittest.TestCase):
    def test_match_boundary(self):
        candidate={'text':'AB?DE?G?IJ','score':.8}
        job=dict(stage=3,frames=[dict(plates=[dict(readings=[candidate],crop='/test')])])
        hits=watchlist.matches(job,['ABCDEFGHIJ','ABCDEFQHIJ','ABC'])
        self.assertEqual(len(hits),1)
        self.assertEqual(hits[0]['known'],7)
        candidate['text']='AB?DE?G?I?'
        self.assertFalse(watchlist.matches(job,['ABCDEFGHIJ']))
        candidate['text']='۱۲۳-٤'
        self.assertEqual(watchlist.matches(job,['1234'])[0]['kind'],'Exact match')

    def test_xlsx_and_csv(self):
        book=Workbook()
        for v in ['Plate','00123','ب ۱۲۳']:
            book.active.append([v])
        buf=io.BytesIO()
        book.save(buf)
        self.assertEqual(watchlist.parse(buf.getvalue(),'xlsx'),['00123','ب ۱۲۳'])
        self.assertEqual(watchlist.parse(b'plate,extra\nABC-123,X\nABC123,Y','csv'),['ABC123'])

    def test_train(self):
        folder=learning.ROOT
        self.addCleanup(setattr,learning,'ROOT',folder)
        with tempfile.TemporaryDirectory() as path:
            learning.ROOT=Path(path)
            im=np.zeros((48,48),np.uint8)
            cv2.putText(im,'7',(5,35),cv2.FONT_HERSHEY_SIMPLEX,1,255,2)
            png=cv2.imencode('.png',im)[1].tobytes()
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w') as z:
                z.writestr('7/one.png',png)
                z.writestr('7/two.png',png)
            self.assertEqual(learning.teach(out.getvalue(),''),{'7':2})
            self.assertEqual(learning.predict(png)[0][0],'7')
            self.assertEqual(learning.forget('7'),{})

    def test_conflict_and_recovery(self):
        def row(i,text):
            return i,[(s,.96 if s!='?' else .23) for s in text],[.7]*6
        rows=[row(0,'A?C123'),row(1,'ABC1?3')]
        self.assertEqual(tracks.consensus(rows)['text'],'ABC123')
        rows.append(row(2,'ABC128'))
        self.assertEqual(tracks.consensus(rows)['text'],'ABC12?')
        self.assertEqual(tracks.recover(rows,row(3,'ABC123')[1])['text'],'ABC12?')

    def test_two_tracks(self):
        img=np.zeros((120,400,3),np.uint8)
        job={'tracks':[]}
        for i in range(18):
            detections=[dict(box=[20+i,20,100+i,55],score=.9)]
            if i==3:
                detections.append(dict(box=[200,65,300,90],score=.9))
            tracks.ingest(job,img,detections,i,None,lambda k,v:k,lambda c:(c,'raw',None))
        self.assertEqual([t['count'] for t in job['tracks']],[18,1])
        self.assertLessEqual(len(job['tracks'][0]['views']),7)

    def test_photo(self):
        self.assertIn('KX4827',watchlist.photo(Path('static/car.jpg').read_bytes(),'vehicle','latin'))

class WatchlistCountryTests(unittest.TestCase):
    def test_digits(self):
        import watchlist as w
        for region,expected in [('eg','٠٠١٢٣٤٥٦٧٨٩'),('ir','۰۰۱۲۳۴۵۶۷۸۹')]:
            self.assertEqual(w.parse(b'plate\n00123456789\n','csv',region),[expected])
            self.assertEqual(w.local_digits(expected,'latin'),'00123456789')
            self.assertEqual(w.local_digits('02م',region),expected[:1]+expected[3]+'م')
            for read in ['00123456789','00???456789','00????56789','00123456788']:
                job=dict(stage=3,frames=[dict(plates=[dict(crop='',readings=[dict(text=read)])])])
                self.assertEqual(bool(w.matches(job,[expected])),read in ['00123456789','00???456789'])
