"""Local worker regression tests use independent module state, never the live queue."""
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class WorkstationQueue(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location('isolated_queue',Path(__file__).with_name('server.py'))
        s=self.s=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(s)
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        s.DATA=Path(folder.name)/'.jobs'
        s.restore()

    def add(self,name):
        return self.s.upload(io.BytesIO(b'x'),1,dict(name=name,mode='auto',script='latin'))['id']

    def test_continuous_status_and_fifo(self):
        s=self.s
        ids=[self.add(str(n)+'.mp4') for n in range(3)]
        order=[]
        def process(folder,j):
            self.assertEqual(j['status'],'running')
            order.append(j['id'])
            j.update(total=3,index=j['index']+1)
        with patch.object(s,'process',process):
            for key in ids:
                for i in range(9):
                    self.assertTrue(s.work_once())
                    self.assertEqual(s.JOBS[key]['status'],'done' if i==8 else 'running')
        self.assertEqual(order,[key for key in ids for _ in range(9)])

    def test_worker_exit_then_recovery(self):
        s=self.s
        key=self.add('first.mp4')
        later=self.add('second.mp4')
        with patch.object(s,'process',side_effect=SystemExit):
            for expected in ['queued','failed']:
                with self.assertRaises(SystemExit):
                    s.work_once()
                s.recover_worker()
                self.assertEqual(s.JOBS[key]['status'],expected)
        self.assertEqual(s.next_step()['id'],later)

    def test_manual_pause_survives_recovery(self):
        s=self.s
        key=self.add('paused.mp4')
        def pause_and_exit(folder,j):
            s.action(key,'pause')
            raise SystemExit
        with patch.object(s,'process',pause_and_exit),self.assertRaises(SystemExit):
            s.work_once()
        s.recover_worker()
        self.assertEqual(s.JOBS[key]['status'],'paused')
        self.assertIsNone(s.next_step())

    def test_first_launch_with_previous_folders(self):
        s=self.s
        for n in ['PWOld123','PWNew123','PlatewiseUser']:
            (s.DATA.parent/'Programs'/n).mkdir(parents=True)
        key=self.add('existing.mp4')
        with patch.object(s,'process',side_effect=lambda folder,j:j.update(total=3,index=1)):
            s.work_once()
        s.JOBS.clear()
        s.restore()
        self.assertEqual(s.JOBS[key]['status'],'queued')
        self.assertEqual(s.JOBS[key]['index'],1)
        self.assertEqual(len(s.JOBS),1)

    def test_stop_resume_same_checkpoint_after_restart(self):
        s=self.s
        first=self.add('first.mp4')
        other=self.add('other.mp4')
        s.action(other,'pause')
        with patch.object(s,'process',side_effect=lambda folder,j:j.update(total=6,index=2)):
            s.work_once()
        s.action(first,'stop')
        s.JOBS.clear()
        s.restore()
        s.action(first,'resume')
        self.assertEqual((s.JOBS[first]['index'],s.JOBS[first]['status']),(2,'queued'))
        self.assertEqual(s.JOBS[other]['status'],'paused')
        self.assertEqual(len(s.JOBS),2)

    def test_failed_step_can_resume_without_partial_mutation(self):
        s=self.s
        key=self.add('broken.mp4')
        def fail(folder,j):
            j['frames'].append(dict(plates=[]))
            j['index']=99
            raise ValueError('Temporary failure')
        with patch.object(s,'process',fail):
            s.work_once()
        self.assertEqual(s.JOBS[key]['status'],'failed')
        s.action(key,'resume')
        self.assertEqual(s.JOBS[key]['frames'],[])
        self.assertEqual(s.JOBS[key]['index'],0)
        self.assertFalse(s.JOBS[key]['error'])
        self.assertIs(s.next_step(),s.JOBS[key])

    def test_stop_at_review_returns_to_approval(self):
        s=self.s
        key=self.add('guide.mp4')
        s.JOBS[key].update(status='review',mode='guided',index=1,total=1)
        s.action(key,'stop')
        s.action(key,'resume')
        self.assertEqual(s.JOBS[key]['status'],'review')
        self.assertIsNone(s.next_step())

    def test_missing_source_is_not_requeued(self):
        s=self.s
        key=self.add('gone.mp4')
        s.action(key,'stop')
        (s.DATA/key/s.JOBS[key]['source']).unlink()
        with self.assertRaisesRegex(ValueError,'source is missing'):
            s.action(key,'resume')
        self.assertEqual(s.JOBS[key]['status'],'stopped')
