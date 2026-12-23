import unittest
from unittest.mock import patch
import numpy as np
from pipeline import FrameDetector
import watchlist as w

class Performance(unittest.TestCase):
    def test_exact_only(self):
        x=np.zeros((24,52,3),np.uint8)
        with patch('vision.detect',return_value=[dict(box=[0,0,8,4],score=.9)]) as fn:
            detector=FrameDetector()
            detector.detect(x)[0]['box'][1]=100
            self.assertEqual(detector.detect(x.copy())[0]['box'][1],0)
            x[0,0,0]=1
            detector.detect(x)
            detector.detect(x[:,1:])
            FrameDetector().detect(x[:,1:])
            self.assertEqual(fn.call_count,4)
            self.assertEqual(detector.reused,1)

    def test_index(self):
        entries=['ABC-1234','ABD1234','ABC1534','abc1234']
        item=dict(crop='',correction='AB?1?34')
        j=dict(stage=3,frames=[dict(plates=[item])])
        self.assertEqual([a['plate'] for a in w.matches(j,entries)],['abc1234','ABD1234','ABC1534'])
        entries[:]=['ABZ1234']
        self.assertEqual(w.matches(j,entries)[0]['plate'],'ABZ1234')
        item.update(correction='56?59111')
        self.assertEqual(len(w.matches(j,['56+59111'])),1)
        item.update(correction='5659111')
        self.assertFalse(w.matches(j,['56+59111']))

    def test_restart_refresh(self):
        from pathlib import Path
        import tempfile, json, server
        with tempfile.TemporaryDirectory() as d, patch.object(server,'DATA',Path(d)), patch.object(server,'JOBS',{}), patch.object(server,'watched',[]):
            key='a'*32
            folder=Path(d)/key
            folder.mkdir()
            (Path(d)/'watch.json').write_text('["ABC1234"]')
            (folder/'state.json').write_text(json.dumps(dict(id=key,stage=3,status='done',alerts=[],frames=[dict(plates=[dict(crop='c',correction='ABC1234')])])))
            server.restore()
            self.assertEqual(server.JOBS[key]['alerts'][0]['plate'],'ABC1234')
