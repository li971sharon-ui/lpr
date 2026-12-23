import unittest
import numpy as np
from restoration import read_crop, wiener
from tracks import composite, supported_recovery


class RestorationTest(unittest.TestCase):
    def test_complementary_occlusions(self):
        src=np.random.default_rng(17).integers(0,255,(38,180,3),dtype=np.uint8)
        images=[]
        for offset in (15,75,135):
            x=src.copy()
            x[:,offset:offset+22]=127
            images.append(x)
        stack=[]
        image,n=composite(images,stack,[2,5,9])
        self.assertEqual(n,3)
        np.testing.assert_array_equal(image,src)
        letters=[(c,.99) for c in 'A23']
        result=supported_recovery([],letters,stack,image)
        self.assertEqual(result['text'],'A23')
        self.assertEqual(result['slots'][0]['frames'],[5,9])
        conflict=[(9,[('B',.95),('2',.99),('3',.99)],[1]*6)]
        self.assertEqual(supported_recovery(conflict,letters,stack,image)['text'],'?23')
        self.assertIsNone(supported_recovery([],letters,stack[:1],image))

    def test_retry_preserves_original(self):
        raw=np.zeros((14,50,3),np.uint8)
        def reader(x):
            text='AB' if x is raw else 'AC'
            return [dict(text=text,score=.4)],[(text[0],.95),(text[1],.72)]
        guesses,_=read_crop(raw,None,reader)
        self.assertEqual({r['text'] for r in guesses},{'AB','AC'})
        self.assertEqual(guesses[0]['view'],'Original')
        for axis in [0,1]:
            np.testing.assert_array_equal(wiener(raw,axis,3),raw)
