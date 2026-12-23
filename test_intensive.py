import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import cv2
import numpy as np
from intensive import enhanced_read,reconstruct,review_union,fuse_track,sharpen,straighten
from regional import FA,EG

class IntensiveTests(TestCase):
    def test_early_exit(self):
        image=np.random.default_rng(21).integers(40,205,(38,151,3),dtype=np.uint8)
        for alphabet,text,script in [(FA,'۱۲ب۳۴۵۶۷','ir'),(EG,'١٢٣٤بجد','eg')]:
            p=np.eye(len(alphabet)+int(script=='eg'))[[alphabet.index(c) for c in text]]
            with patch('regional.logits',return_value=p) as first,patch('regional.regional_read') as more:
                out,_=enhanced_read(image,image,script,inspect=lambda *args:self.fail('unexpected branch'))
                self.assertEqual(out[0]['text'],text)
                first.assert_called_once()
                more.assert_not_called()
        with patch('intensive.reconstruct') as sr:
            fuse_track(dict(result=dict(text='AB1234',score=.98)),[],None,None)
            sr.assert_not_called()

    def test_no_fake_views(self):
        im=np.random.default_rng(22).integers(0,200,(48,155,3),dtype=np.uint8)
        self.assertIsNone(reconstruct([im]*7))
        self.assertIsNone(reconstruct([im,im]))

    def test_subpixel_resolution(self):
        high=np.full((96,384,3),205,np.uint8)
        cv2.putText(high,'A3 7024',(12,74),0,2.2,(35,35,35),4,cv2.LINE_AA)
        images=[]
        for x,y in [(0,0),(1,0),(0,1),(1,1),(-1,0),(0,-1)]:
            im=cv2.warpAffine(high,np.float32([[1,0,x],[0,1,y]]),(384,96),borderMode=cv2.BORDER_REFLECT)
            images.append(cv2.resize(im,(192,48),interpolation=cv2.INTER_AREA))
        sr,ids=reconstruct(images)
        self.assertGreaterEqual(len(ids),3)
        self.assertGreater(cv2.PSNR(high,sr),cv2.PSNR(high,cv2.resize(images[0],(384,96),interpolation=cv2.INTER_CUBIC)))

    def test_corroboration(self):
        self.assertIsNone(review_union({'text':'A?C'},[{'text':'BCD'}]))
        self.assertEqual(review_union({'text':'A?C'},[{'text':'AB?'}]),'ABC')
        def trial(letters):
            views=[dict(frame=i,readings=[dict(text='A'+v+'C')]) for i,v in enumerate(letters)]
            t=dict(number=1,views=views,result=dict(text='A?C',score=.95))
            with tempfile.TemporaryDirectory() as f,patch('intensive.reconstruct',return_value=(np.ones((50,100,3),np.uint8),[0,1,2])):
                fuse_track(t,[],Path(f),lambda image:([dict(text='AB?')],[]))
            self.assertEqual(t['result']['text'],'A?C')
            return t['superres']
        self.assertEqual(trial('BBD')['candidate'],'ABC')
        self.assertNotIn('candidate',trial('BDD'))

    def test_flat_image(self):
        image=np.full((65,155,3),153,np.uint8)
        self.assertIsNone(straighten(image))
        np.testing.assert_array_equal(sharpen(image[:,:,0]),image[:,:,0])

    def test_digit_display(self):
        from report import plate_html,latin_digits,plate_text
        for original,latin in [('۶?م۳۴۵۹۹','6?م34599'),('٤٩٨٦صنأ','4986صنأ'),('٠۰۹٩','0099')]:
            self.assertEqual(latin_digits(original),latin)
            for output in [plate_html(original),plate_text(original)]:
                self.assertIn(original,output)
                self.assertIn(latin,output)
        self.assertEqual(plate_html('ABC12').count('ABC12'),1)
        self.assertNotIn('<script>',plate_html('۳<script>'))

    def test_color_header_and_blank(self):
        from intensive import header_plane
        a=np.full((70,160,3),185,np.uint8)
        self.assertIsNone(header_plane(a))
        for i in range(160):a[:12+i//10,i]=(200,110,10)
        plane=header_plane(a)
        self.assertEqual(plane.shape,a.shape)
        self.assertLess(np.ptp((plane[:,:,0]>192).sum(axis=0)),4)

    def test_regional_rescue_is_review_only(self):
        from intensive import regional_rescue
        from watchlist import hold_reason
        raw=np.full((35,120,3),110,np.uint8)
        text='۱۲ب۳۴۵۶۷'
        prob=np.eye(len(FA))[[FA.index(c) for c in text]]
        with patch('regional.logits',return_value=prob):
            guesses,_=regional_rescue(raw,'ir',[],[],None)
        self.assertEqual(guesses[0]['text'],text)
        self.assertTrue(hold_reason({'views':[{'readings':guesses}]},text,True))

    def test_orientation_requires_unique_script_evidence(self):
        from pipeline import regional_rotation
        a=np.zeros((240,120,3),np.uint8)
        response=[dict(box=[10,10,110,44],score=.9)]
        with patch('vision.detect',side_effect=[[],response,response]),patch('regional.reader_for',return_value=lambda v:([dict(text='١٢٣بج',score=.99)],[])):
            self.assertEqual(regional_rotation(a,'eg'),0)
        with patch('vision.detect',side_effect=[[],response,[]]),patch('regional.reader_for',return_value=lambda v:([dict(text='١٢٣بج',score=.99)],[])):
            self.assertEqual(regional_rotation(a,'eg'),1)

    def test_oblique_weak_partial_not_overwritten(self):
        from intensive import oblique_read
        prior=[dict(text='۲۴??۳??۱')]
        with patch('intensive.oblique_plate',side_effect=AssertionError):
            self.assertEqual(oblique_read(np.zeros((80,136,3),np.uint8),prior,[],None),(prior,[]))
