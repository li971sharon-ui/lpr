"""Local detection and Latin OCR. Run once as a script to provision pinned weights."""
from functools import cache
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from open_image_models.detection.factory import create_detector

MODELS = Path(__file__).resolve().parent / ".venv" / "plate-models"
DETECTOR = "yolo-v9-s-608-license-plates-end2end.onnx"
READER = "cct_s_v2_global.onnx"
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_"
DIGESTS = {
    DETECTOR: "2b878b38d9aa07b6ddc3ea75c4ffcb39869bc5c218e0a14002f60ab2f7b0be9a",
    READER: "384bbbd2cea3ef54761d3df70822ef3a349ee1a112aeafddbe0e3ba06bc6e47b",
}


@cache
def _model(name):
    path = MODELS / name
    if not path.exists() or sha256(path.read_bytes()).hexdigest() != DIGESTS[name]:
        raise RuntimeError(f"Missing or damaged {name}. Run python vision.py to install.")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    if name == DETECTOR:
        return create_detector(path, backend="yolo_v9", class_labels=["plate"],
                               conf_thresh=.35, providers=["CPUExecutionProvider"],
                               sess_options=opts)
    return ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])


def detect(original_bgr, enhanced_bgr):
    """Merge both views in native coordinates. Retry misses on overlapping tiles."""
    h, w = original_bgr.shape[:2]
    boxes, scores = [], []

    def scan(view, left=0, top=0):
        for pred in _model(DETECTOR).predict(view):
            b = pred.bounding_box
            x = max(left, int(b.x1) + left)
            y = max(top, int(b.y1) + top)
            width = min(view.shape[1], int(b.x2)) + left - x
            height = min(view.shape[0], int(b.y2)) + top - y
            if width >= 8 and height >= 4:
                boxes.append([x, y, width, height])
                scores.append(float(pred.confidence))

    scan(original_bgr)
    if not np.array_equal(original_bgr, enhanced_bgr):
        scan(enhanced_bgr)
    if not boxes and max(h, w) > 1280:
        side = max(1080, int(np.ceil(max(h, w) / 3.25)))
        def starts(n):
            end = max(0, n - side)
            return np.linspace(0, end, 1 + int(np.ceil(end / (.75 * side))), dtype=int)
        for y in starts(h):
            for x in starts(w):
                scan(enhanced_bgr[y:y+side, x:x+side], int(x), int(y))
    results = []
    for i in cv2.dnn.NMSBoxes(boxes, scores, .35, .45):
        x, y, width, height = boxes[i]
        results.append(dict(box=[x, y, x+width, y+height], score=scores[i]))
    return results


def _interpret(probs):
    """Top joint hypotheses. Do not treat an uncertain slot as a confirmed glyph."""
    beam = [("", 1.)]
    for row in probs:
        expanded = []
        for prefix, score in beam:
            for i in row.argsort()[::-1][:3]:
                c = ALPHABET[i]
                if prefix.endswith("_") and c != "_":
                    continue
                if row[i] >= .08:
                    expanded.append((prefix + c, score * float(row[i])))
        beam = sorted(expanded, key=lambda pair: -pair[1])[:5]
    results = []
    if beam:
        best, score = beam[0]
        if score < .35:
            # Marginalize unknown positions, retaining only well-supported slots.
            chosen = [float(probs[i, ALPHABET.index(c)]) for i, c in enumerate(best.rstrip("_"))]
            mask = [i for i, p in enumerate(chosen) if p >= .8]
            if len(mask) >= 2:
                text = "".join(c if i in mask else "?" for i, c in enumerate(best.rstrip("_")))
                if "?" in text:
                    results.append(dict(text=text, score=float(np.prod([chosen[i] for i in mask]))))
        for seq, s in beam:
            text = seq.rstrip("_")
            if len(text) >= 2 and s >= max(.02, score * .1):
                results.append(dict(text=text, score=s))
    return results[:3]


def evidence(crop_bgr):
    """CCT-S v2: up to ten slots A-Z/0-9. Uncalibrated model scores."""
    rgb = cv2.cvtColor(cv2.resize(crop_bgr, (128, 64)), cv2.COLOR_BGR2RGB)
    probs = _model(READER).run(["plate"], {"input": rgb[None]})[0][0]
    symbols=[]
    for row in probs:
        c = ALPHABET[int(row.argmax())]
        if c == '_':
            break
        symbols.append((c,float(row.max())))
    return _interpret(probs),symbols


def recognize(crop_bgr):
    return evidence(crop_bgr)[0]


if __name__ == "__main__":
    from fast_plate_ocr.inference import hub as ocr
    from open_image_models.detection.core import hub as detection
    def damaged(name):
        path = MODELS / name
        return path.exists() and sha256(path.read_bytes()).hexdigest() != DIGESTS[name]

    detection.download_model("yolo-v9-s-608-license-plate-end2end", MODELS,
                             force_download=damaged(DETECTOR))
    ocr.download_model("cct-s-v2-global-model", MODELS, force_download=damaged(READER))
    for model in DIGESTS:
        _model(model)
    print("Detector and OCR models ready.")


@cache
def vehicle_model():
    path=MODELS/'vehicle.onnx'
    if sha256(path.read_bytes()).hexdigest()!='4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186':
        raise RuntimeError('Vehicle verification model failed its integrity check.')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    opts.log_severity_level=3
    return ort.InferenceSession(str(path),sess_options=opts,providers=['CPUExecutionProvider'])


def vehicle_boxes(image):
    """OpenCV Zoo NanoDet-Plus 416, COCO car, motorcycle, bus, truck."""
    h,w=image.shape[:2]
    scale=416/max(h,w)
    a,b=max(1,round(w*scale)),max(1,round(h*scale))
    x,y=(416-a)//2,(416-b)//2
    canvas=np.zeros((416,416,3),np.float32)
    canvas[y:y+b,x:x+a]=cv2.resize(image,(a,b),interpolation=cv2.INTER_AREA)
    canvas-=[103.53,116.28,123.675]
    canvas/=[57.375,57.12,58.395]
    outputs=vehicle_model().run(None,{'input.1':canvas.transpose(2,0,1)[None]})
    boxes=[]
    for stride,classes,bins in zip((8,16,32),outputs[:3],outputs[3:]):
        scores=classes[0]
        ids=np.flatnonzero((scores.max(1)>=.24)&np.isin(scores.argmax(1),[2,3,5,7]))
        if not len(ids):
            continue
        logits=bins[0,ids].reshape(-1,4,8)
        prob=np.exp(logits-logits.max(axis=-1,keepdims=True))
        offsets=(prob@np.arange(8))/prob.sum(-1)*stride
        for k,(l,u,r,d) in zip(ids,offsets):
            cy,cx=divmod(int(k),416//stride)
            cx=(cx+.5)*stride-.5-x
            cy=(cy+.5)*stride-.5-y
            boxes.append(((cx-l)/scale,(cy-u)/scale,(cx+r)/scale,(cy+d)/scale,float(scores[k].max())))
    return boxes


def vehicle_support(box,vehicles):
    x,y,r,b=box
    cx,cy=(x+r)/2,(y+b)/2
    return max((p for l,t,right,bottom,p in vehicles
                if l+.06*(right-l)<=cx<=right-.06*(right-l)
                and t+.25*(bottom-t)<=cy and b<=bottom-.025*(bottom-t)
                and r-x>=.055*(right-l)
                and right-l>=1.7*(r-x) and bottom-t>=2.1*(b-y)
                and min(r,right)-max(x,l)>=.85*(r-x)),default=0.)
