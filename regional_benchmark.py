"""Full and partial first-choice evaluation. All unknowns count as an abstention."""
from regional_data import ROOT,samples
from compare_recovery import count
from pipeline import prepare_crop
from restoration import read_crop
from collections import Counter
import cv2,sys,json,unicodedata

def normalize(s):
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in s if c not in ' -')

def benchmark(region,split,version):
    if version=='old':
        from scripts_ocr import evidence as reader
    else:
        from regional import reader_for
        reader=reader_for(region)
    results=Counter()
    records=[]
    for im,label,_ in samples(region,split):
        guesses,_=read_crop(im,prepare_crop(im)[0],reader)
        text=guesses[0]['text'] if guesses else ''
        count(results,normalize(label),normalize(text))
        records.append((label,text))
    print(region,version,split,len(records),results,flush=True)
    (ROOT/f'{region}-{version}-{split}.json').write_text(json.dumps(records,ensure_ascii=False))

if __name__=='__main__':
    for r in ['eg','ir']:benchmark(r,sys.argv[1],sys.argv[2])
