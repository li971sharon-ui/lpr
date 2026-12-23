import unittest
import numpy as np
from regional import decode,quality_flags,reader_for,regional_read,session,DIGESTS,optical_repair
from regional_data import FA,EG
from tracks import regional_consensus
from watchlist import key
from learning import label

class RegionalTest(unittest.TestCase):
    def test_onnx_and_flat(self):
        for name in DIGESTS:
            expected=[7,1,28,20] if name=='ir-ink' else [7,1,56,40] if name=='ir-crown' else [7,1,40,30] if name=='ir-pair' else [1,1,32,128]
            self.assertEqual(session(name).get_inputs()[0].shape,expected)
        for r in ['eg','ir']:
            self.assertEqual(reader_for(r)(np.ones((25,120,3),np.uint8)*50),([],[]))

    def test_layout_and_unknown(self):
        probs=np.eye(len(FA))[[FA.index(c) for c in '۱۲ب۳۴۵۶۷']]
        probs[3]=1/len(FA)
        self.assertEqual(decode(probs,'ir')[0][0]['text'],'۱۲ب?۴۵۶۷')
        self.assertEqual(key('۱۲ب?۴۵۶۷'),'12ب?4567')
        for c in 'ضپ۴ءیھ':self.assertEqual(label(c),c)
        eg=np.eye(len(EG)+1)[[EG.index(c) if c!=' ' else len(EG) for c in '١ ١ ٢ ب ج']]
        self.assertEqual(decode(eg,'eg')[0][0]['text'],'١١٢بج')

    def test_glare_guard(self):
        im=np.full((45,150,3),80,np.uint8)
        im[:,42:71]=255
        self.assertIsNotNone(optical_repair(im,'eg')[2])
        self.assertEqual(regional_read(im,None,'eg'),([],[]))
        self.assertIn('Low contrast',quality_flags(im[:,:,0]*0+110))

    def test_conflict_veto(self):
        slots=[dict(char='?',score=0.,frames=[]),dict(char='ب',score=.99,frames=[0])]
        rows=[(i,[(c,.95),('ب',.99)],[.7]*6) for i,c in enumerate('۱۲۱')]
        r=regional_consensus(rows,[('۱',.7),('ب',.99)],dict(slots=slots))
        self.assertEqual(r['text'],'?ب')

    def test_directional_correction(self):
        from optics import deblur
        import cv2
        rng=np.random.default_rng(244)
        src=rng.integers(0,256,(64,180),dtype=np.uint8)
        for kernel in [np.ones((1,7)),np.eye(7),np.fliplr(np.eye(7))]:
            blurred=cv2.filter2D(src,-1,kernel/7)
            corrected=deblur(cv2.cvtColor(blurred,cv2.COLOR_GRAY2BGR))
            self.assertIsNotNone(corrected)
            self.assertEqual(corrected.shape,src.shape)
            self.assertLess(cv2.absdiff(corrected,src)[10:-10,10:-10].mean(),
                            cv2.absdiff(blurred,src)[10:-10,10:-10].mean())

    def test_missing_glare_evidence(self):
        from optics import deblur,highlight_view
        im=np.full((20,70,3),255,np.uint8)
        self.assertIsNone(deblur(im))
        self.assertEqual(highlight_view(im).shape,(20,70))
        for script in ['eg','ir']:
            self.assertEqual(regional_read(im,None,script),([],[]))

    def test_persian_two_three_needs_both_checks(self):
        from intensive import resolve_farsi
        before='۱۳ب۴۵۶۷۸'
        after='۱۲ب۴۵۶۷۸'
        scores=np.eye(len(FA))[[FA.index(c) for c in after]]
        slots=[(c,.85) for c in before]
        self.assertIsNone(resolve_farsi(before,slots,scores,scores,{1:[.02,.95,.03]}))
        revised=resolve_farsi(before,slots,scores,scores,{1:[.97,.01,.02]})
        self.assertEqual(''.join(c for c,_ in revised),after)
        alternative=resolve_farsi(before,slots,scores,scores,{1:[.56,.40,.04]})
        self.assertEqual(alternative[1],('?',0.))

    def test_persian_does_not_force_unknown(self):
        from intensive import resolve_farsi
        text='۱?ب۴۵۶۷۸'
        scores=np.eye(len(FA))[[FA.index(c) for c in '۱۳ب۴۵۶۷۸']]
        slots=[(c,.95) for c in text]
        self.assertIsNone(resolve_farsi(text,slots,scores,scores,{1:[.89,.1,.01]}))
        self.assertEqual(resolve_farsi(text,slots,scores,scores,{1:[.01,.98,.01]})[1][0],'۳')

    def test_no_persian_retry_on_clear_read_or_glare(self):
        from intensive import check_persian
        from unittest.mock import patch
        text='۱۲ب۳۴۵۶۷'
        image=np.full((45,150,3),80,np.uint8)
        image[:,42:71]=255
        with patch('regional.session',side_effect=AssertionError):
            self.assertEqual(check_persian(image,[],[]),([],[]))
            reads=[dict(text=text,score=.99)]
            slots=[(c,.999) for c in text]
            self.assertEqual(check_persian(np.random.default_rng(12).integers(0,220,image.shape,dtype=np.uint8),reads,slots),(reads,slots))

    def test_persian_frame_edge_consensus(self):
        from tracks import persian_track_vote
        from watchlist import hold_reason
        text='۳۸س۸۵۶۲۵'
        views=[dict(frame=i,box=[i,10,180,50],readings=[dict(text=text if i else '۸??۵۶?۲۵',score=.94)]) for i in range(4)]
        rows=[(i,[(c,.99) for c in text],[.8]*6) for i in range(1,4)]
        before=dict(text='?۸س??۶۲۵',partial=True)
        result=persian_track_vote(views,rows,before)
        self.assertEqual(result['text'],text)
        self.assertTrue(hold_reason(dict(result=result),text,True))
        self.assertIs(persian_track_vote(views,rows[:2]+rows[:1],before),before)
        views[0]['box'][0]=1
        self.assertIs(persian_track_vote(views,rows,before),before)
        views[0]['readings'][0]['text']='۲۸س۸۵۶۲۵'
        self.assertIs(persian_track_vote(views,rows,before),before)


class PersianDetailTest(unittest.TestCase):
    def test_conflict_and_unrelated_gaps(self):
        from intensive import refine_digits
        text='۱۲ب۳۴?۶۷'
        slots=[(c,.87) for c in text]
        votes=np.zeros((8,len(FA)))
        votes[1,3]=.66
        pair={1:[.2,.78,.02],5:[.9,.09,.01]}
        detail={1:([.12,.8,.08],None),5:(np.array([.9,.1,0]),None)}
        out=refine_digits(slots,votes,pair,detail)
        self.assertEqual(''.join(c for c,_ in out),'۱۳ب۳۴?۶۷')
        self.assertEqual(slots[1][0],'۲')
        votes[1,3]=.1
        self.assertEqual(refine_digits(slots,votes,pair,detail),slots)

    def test_margin_requires_shared_evidence(self):
        from intensive import check_margin
        from unittest.mock import patch
        raw=np.zeros((45,160,3),np.uint8)
        text='۱۲ب۳۴۵۶۷'
        probs=np.eye(len(FA))[[FA.index(c) for c in text]]
        with patch('regional.logits',return_value=probs):
            self.assertIsNone(check_margin(raw,'۹۹??۹۹۹۹'))
            self.assertIsNone(check_margin(raw,'۱۲ب۳۴۵۶?'))
            self.assertEqual(''.join(c for c,_ in check_margin(raw,'?۱?ب۳۴۵?')),text)

    def test_blank_and_joined_ink(self):
        from intensive import glyphs
        a=np.full((80,320),160,np.uint8)
        self.assertEqual(glyphs(a),{})
        a[20:60,25:92]=0
        self.assertEqual(glyphs(a),{})
