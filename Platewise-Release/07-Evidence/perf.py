import cv2,numpy as np,time,statistics as s,watchlist as w,pipeline as p,vision,sys
def timed(fun,n):
 rows=[]
 for _ in range(n):
  t=time.perf_counter()
  fun()
  rows.append((time.perf_counter()-t)*1000)
 return round(s.median(rows),3)
l=[f'{n:05d}XYZ' for n in range(10000)]
j=dict(stage=3,frames=[dict(plates=[dict(crop='c',correction='09?99XY?')])])
print('hits',len(w.matches(j,l)),'median ms',timed(lambda:w.matches(j,l),41))
x=cv2.resize(cv2.imread('static/car.jpg'),(960,320))
def scan():
 d=p.FrameDetector().detect if hasattr(p,'FrameDetector') else lambda v:vision.detect(v,p.enhance(v)[0])
 result=[d(im) for im in [x]*4+[np.zeros_like(x)]*4+[x]*4]
 assert [len(r) for r in result]==[1]*4+[0]*4+[1]*4
scan()
print('12 frame median ms',timed(scan,3))
