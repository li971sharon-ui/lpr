"""Isolated reproducible load check. Never writes operator jobs or notifications."""
from pathlib import Path
import io,json,tempfile,threading,time
import cv2
import numpy as np
import server


def submit(name,data):
    return server.upload(io.BytesIO(data),len(data),dict(name=name,mode='auto',script='latin'))['id']


def wait(keys):
    with server.condition:
        if not server.condition.wait_for(lambda:all(server.JOBS[k]['status'] in ('done','failed') for k in keys),timeout=1800):
            raise TimeoutError('Load check exceeded time budget')
        jobs=[server.JOBS[k] for k in keys]
        assert all(j['status']=='done' for j in jobs)
        return jobs


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        server.DATA=Path(work)
        threading.Thread(target=server.worker,daemon=True).start()
        photo=cv2.resize(cv2.imread('static/car.jpg'),(960,320))
        start=time.monotonic()
        keys=[submit(f'{n}.jpg',cv2.imencode('.jpg',photo,[cv2.IMWRITE_JPEG_QUALITY,70+n%30])[1].tobytes()) for n in range(100)]
        results=wait(keys)
        stats=dict(images=len(results),image_seconds=round(time.monotonic()-start,2))
        clip=server.DATA/'test.mp4'
        writer=cv2.VideoWriter(str(clip),cv2.VideoWriter_fourcc(*'mp4v'),5,(960,320))
        for i in range(1500):
            writer.write(photo if i%50<30 else np.zeros_like(photo))
        writer.release()
        start=time.monotonic()
        key=submit('test.mp4',clip.read_bytes())
        result=wait([key])[0]
        stats.update(video_seconds=round(time.monotonic()-start,2),fps=5,duration=300,scanned=result['scanned'],tracks=len(result['tracks']))
        assert stats['scanned']==1500
        stats.update(bytes_on_disk=sum(p.stat().st_size for p in server.DATA.rglob("*") if p.is_file()),clip_bytes=clip.stat().st_size)
        print(stats)
        Path('.bench/docs/load.json').write_text(json.dumps(stats,indent=2))
