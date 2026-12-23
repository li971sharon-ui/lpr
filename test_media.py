"""Generate real compressed fixtures with FFmpeg, including nonuniform presentation times."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from PIL import Image
import media


class MediaTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def clip(self, ext, codec, *extra, rate='7'):
        path = self.folder/('example.'+ext)
        subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i',
                        f'testsrc2=size=160x96:rate={rate}','-frames:v','15',
                        '-c:v',codec,*extra,str(path)],check=True,capture_output=True)
        return path

    def test_vfr_unknown_extension(self):
        path = self.clip('mp4','libx264','-vf','setpts=if(lt(N\\,7)\\,N\\,7+4*(N-7))','-fps_mode','vfr',rate='10')
        other = path.rename(self.folder/'recorder.export')
        job = {}
        times = [t for _,t in media.stream(other,job)]
        self.assertEqual(times[0],0)
        self.assertAlmostEqual(times[-1],3.5,places=3)
        self.assertEqual(len(set(times)),15)
        self.assertGreater(len(set(round(t-s,2) for s,t in zip(times,times[1:]))),1)
        print('VFR samples',times)

    def test_raw_h264(self):
        path = self.clip('h264','libx264')
        job = {}
        times=[t for _,t in media.stream(path,job)]
        self.assertEqual(times,[None]*15)

    def test_containers(self):
        for ext,codec,rate in [('ts','libx264','30000/1001'),('mov','libx265','5'),
                               ('webm','libvpx-vp9','60'),('mkv','libx264','1'),
                               ('avi','mjpeg','15')]:
            with self.subTest(ext=ext):
                path = self.clip(ext,codec,rate=rate)
                frames=list(media.stream(path,{}))
                image,t=frames[-1]
                print(ext,t)
                self.assertEqual(image.shape,(96,160,3))
                self.assertEqual(len(frames),15)
                self.assertAlmostEqual(t,14/eval_rate(rate),delta=.003)

    def test_photos(self):
        for ext in ('heic','avif','png','jpeg','bmp','webp','gif','tiff','jp2','ppm'):
            with self.subTest(ext=ext):
                photo = self.folder/('photo.'+ext)
                Image.new('RGB',(128,72),'orange').save(photo)
                self.assertEqual(media.source(photo,0,{})[0].shape,(72,128,3))


def eval_rate(value):
    from fractions import Fraction
    return float(Fraction(value))
