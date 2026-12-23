"""Offline negative control. Provide the GTSRB test parquet from tanganke/gtsrb."""
import sys,cv2,numpy as np,pyarrow.parquet as pq,json
from collections import Counter
from vision import detect,vehicle_support,vehicle_boxes
from pipeline import enhance,prepare_crop
from restoration import read_crop
from vision import evidence
cv2.setNumThreads(1)
data=pq.read_table(sys.argv[1])
classes=Counter()
c=Counter()
for i,label in enumerate(data['label'].to_pylist()):
 if classes[label]>=10:continue
 classes[label]+=1
 a=cv2.imdecode(np.frombuffer(data['image'][i].as_py()['bytes'],np.uint8),1)
 h,w=a.shape[:2]
 a=cv2.resize(a,(round(400*w/max(h,w)),round(400*h/max(h,w))),interpolation=cv2.INTER_CUBIC)
 boxes=detect(a,enhance(a)[0])
 c['images']+=1
 c['images_with_box']+=bool(boxes)
 for d in boxes:
  c['boxes']+=1
  x,y,r,b=d['box']
  crop=a[y:b,x:r]
  if vehicle_support(d['box'],vehicle_boxes(a)):c['vehicle_supported']+=1
  if read_crop(crop,prepare_crop(crop)[0],evidence)[0]:c['with_ocr']+=1
print(json.dumps(dict(counts=c,classes=len(classes))))
