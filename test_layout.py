import unittest
from unittest.mock import patch
import numpy as np
import cv2
import plate_layout as layout
import watchlist
import scripts_ocr
from report import card
from tracks import group_sightings
from test_movie import track


class LayoutTests(unittest.TestCase):
    def test_separators_keep_dotted_letters(self):
        self.assertEqual(layout.compact('پ.۳·۵•ب ٠١'),'پ۳۵ب٠١')
        self.assertEqual(watchlist.key('پ.۳·۵•ب ٠١'),'پ35ب01')
        labels=['','پ','·','۵','ب','۴']
        self.assertEqual(scripts_ocr._candidates(np.eye(6)[[1,2,3,4]],labels)[0]['text'],'پ۵ب')

    def test_grid_indices_and_no_truncation(self):
        img=np.arange(81*201*3,dtype=np.uint8).reshape(81,201,3)
        cells=layout.scene_plates(img,img,layout.grid_size('2x3'))
        self.assertEqual([p['cell'] for p in cells],list(range(1,7)))
        self.assertEqual(cells[-1]['box'],[134,40,201,81])
        self.assertIsNone(cells[0]['score'])
        for v in ('0x3','200x2','13x12','-1x2','1x2x3'):
            with self.assertRaises(ValueError):layout.grid_size(v)

    def test_two_lines(self):
        frame=np.zeros((96,154,3),np.uint8)
        cv2.putText(frame,'AB',(40,38),0,1.1,(255,255,255),2)
        cv2.putText(frame,'1212',(18,84),0,1.1,(255,255,255),2)
        self.assertIsNotNone(layout.split_rows(frame))
        def fake(img):
            text='AB1212' if img.shape[1]>160 else 'AB' if img.mean()<frame.mean() else '1212'
            return [dict(text=text,score=.96)],[(c,.97) for c in text]
        reads,chars=layout.read_plate(frame,frame,fake,'stacked')
        self.assertEqual(reads[0]['text'],'AB1212')
        self.assertEqual(''.join(c for c,p in chars),'AB1212')

    def test_prefix_is_not_a_watchlist_character(self):
        item=dict(crop='x',place=dict(name='UAE · Dubai',source='Reviewer'),readings=[dict(text='J5914',score=.93)])
        j=dict(stage=3,frames=[dict(plates=[item])])
        self.assertEqual(len(watchlist.matches(j,['J5914'])),1)
        html=''.join(card(1,item,[item],[],False))
        self.assertIn('UAE · Dubai',html)
        self.assertIn('J5914',html)

    def test_different_regions_keep_separate_tracks(self):
        a,b=track(1,0,10,'ABC1234'),track(2,16,22,'ABC1234')
        a['place']=dict(name='Dubai')
        b['place']=dict(name='Sharjah')
        j=dict(tracks=[a,b],sampling='',script='latin')
        group_sightings(j)
        self.assertEqual(j['vehicleCount'],2)

    def test_bilingual_one_registration(self):
        image=np.full((100,230,3),100,np.uint8)
        with patch('vision.evidence',return_value=([dict(text='4734AGJ',score=.99)],[])),patch('scripts_ocr.marker_text',side_effect=[('٤٧٣٤',.95),('اقح',.96)]):
            reads,_=layout.read_plate(image,image,None,'parallel')
        self.assertEqual(len(reads),1)
        self.assertEqual(reads[0]['text'],'4734AGJ')
        self.assertEqual(reads[0]['otherScript'],'٤٧٣٤اقح')
        self.assertTrue(watchlist.hold_reason({'layoutReview':True},'4734AGJ',False))

    def test_no_place_from_script(self):
        with patch('scripts_ocr.marker_text',return_value=('UNKNOWN',.99)):
            self.assertIsNone(layout.read_marker(np.full((80,260,3),100,np.uint8)))

    def test_high_score_does_not_trigger_second_reader(self):
        with patch('plate_layout.bilingual',side_effect=AssertionError):
            result=layout.read_plate(np.zeros((70,100,3),np.uint8),None,lambda x:([dict(text='12345',score=.99)],[]))
        self.assertEqual(result[0][0]['text'],'12345')

    def test_two_framed_plates_are_separate(self):
        image=np.full((100,200,3),255,np.uint8)
        for y in (0,50):
            cv2.rectangle(image,(2,y+2),(197,y+47),(0,0,0),2)
        with patch('vision.detect',return_value=[dict(box=[0,0,200,50],score=.92)]):
            boxes=layout.stacked_panels(image,[0,0,200,100])
            self.assertEqual([d['box'] for d in boxes],[[0,0,200,50],[0,50,200,100]])
            image[50:]=255
            self.assertFalse(layout.stacked_panels(image,[0,0,200,100]))

    def test_yellow_requires_detector_confirmation(self):
        image=np.zeros((700,1000,3),np.uint8)
        image[200:210,300:320]=(0,200,255)
        with patch('vision.detect',return_value=[dict(box=[50,55,70,65],score=.65)]):
            self.assertEqual(list(layout.distant_candidates(image,[])),[])
        with patch('vision.detect',return_value=[dict(box=[50,55,70,65],score=.94)]):
            found=list(layout.distant_candidates(image,[]))
            self.assertEqual(found[0]['box'],[300,200,320,210])
            self.assertFalse(list(layout.distant_candidates(image,found)))

    def test_restoration_requires_agreement_and_review(self):
        raw=np.zeros((30,120,3),np.uint8)
        def vote(text):
            return [dict(text=text,score=.95)],[]
        with patch('optics.deblur',return_value=raw[:,:,0]):
            disagree=unittest.mock.Mock(side_effect=[vote('12345'),vote('12346')])
            self.assertEqual(layout.restoration_retry(raw,disagree,[],[],None),([],[]))
            agree=unittest.mock.Mock(return_value=vote('12345'))
            result,_=layout.restoration_retry(raw,agree,[],[],None)
            self.assertTrue(watchlist.hold_reason(dict(readings=result),'12345',False))
