"""Experimental single-row Arabic-script recognition using PP-OCRv5.
Run this module once to install verified weights. Inference stays local.
Candidates are visual left-to-right CTC runs, not normalized registration IDs.
"""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
import yaml
from plate_layout import compact

BASE = Path(sys.prefix) / "plate-models"
URL = "https://huggingface.co/PaddlePaddle/arabic_PP-OCRv5_mobile_rec_onnx/resolve/main/inference."
CHECKSUMS = {
    "onnx": "799113ebf267fbe742deb99eb36e8d42c9ddc5291ceacf92add41b4d52a59110",
    "yml": "21368419e6c016c31db55d316d59e11c128e1913e6e6fe10287084710043d3a6",
}


def _read(ext, install=False):
    path = BASE / ("arabic." + ext)
    if not path.exists() and install:
        BASE.mkdir(exist_ok=True)
        data = subprocess.check_output(["curl", "-fsSL", "--max-time", "60",
                                        "--max-filesize", "9000000", URL + ext])
    elif path.exists():
        data = path.read_bytes()
    else:
        raise RuntimeError("Run python scripts_ocr.py to install Arabic-script OCR.")
    if sha256(data).hexdigest() != CHECKSUMS[ext]:
        raise ValueError(f"Unexpected model checksum for {path.name}")
    if install and not path.exists():
        path.write_bytes(data)
    return data


@lru_cache(maxsize=1)
def _model():
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.log_severity_level = 3
    model = ort.InferenceSession(_read("onnx"), opts, providers=["CPUExecutionProvider"])
    labels = yaml.safe_load(_read("yml"))["PostProcess"]["character_dict"]
    return model, [""] + labels + [" "]


def _candidates(probabilities, labels):
    # CTC prefix search tracks paths ending in blank and nonblank separately.
    beam = {(): (1., 0.)}
    for row in probabilities:
        next_beam = defaultdict(lambda: [0., 0.])
        choices = np.argpartition(row, -6)[-6:]
        for prefix, (blank, glyph) in beam.items():
            total = blank + glyph
            next_beam[prefix][0] += total * float(row[0])
            for k in choices:
                if not k or row[k] < .01:
                    continue
                p = float(row[k])
                repeat = prefix and prefix[-1] == k
                if repeat:
                    next_beam[prefix][1] += glyph * p
                next_beam[prefix + (k,)][1] += (blank if repeat else total) * p
        beam = dict(sorted(next_beam.items(), key=lambda item: -sum(item[1]))[:12])

    merged = defaultdict(float)
    for path, mass in beam.items():
        text = " ".join("".join(labels[k] for k in path).split())
        merged[compact(text)] += sum(mass)
    best = max(merged.values())
    results = []
    for text, mass in sorted(merged.items(), key=lambda item: -item[1]):
        if mass < max(.001, best * .15):
            break
        glyphs = text.replace(" ", "").replace("-", "")
        if not 2 <= len(glyphs) <= 15 or not all(
                c.isdecimal() or ("\u0600" <= c <= "\u06ff" and c.isalpha())
                for c in glyphs):
            continue
        results.append({"text": text, "score": min(1., mass)})
    return results[:3]


def _trim_light_margin(image):
    """Remove generous white margins while preserving isolated marks."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if gray.std() < 12 or np.median(gray) < 145:
        return image
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    x, y, w, h = cv2.boundingRect(ink)
    if h < gray.shape[0] * .32 or w < gray.shape[1] * .15:
        return image
    margin = max(2, round(h * .16))
    return image[max(0, y-margin):y+h+margin, max(0, x-margin):x+w+margin]


def evidence(crop_bgr, script="arabic"):
    """Return uncalibrated CTC sequence scores. Arabic and Persian share a model."""
    if script not in ("arabic", "persian"):
        raise ValueError("Expected arabic or persian")
    result=_predict(crop_bgr)
    if result is None:return [],[]
    probs,labels=result
    results=_candidates(probs,labels)
    glyphs=[(c,p) for c,p in _greedy(probs,labels) if compact(c)]
    if not any(r['text']==''.join(c for c,_ in glyphs) for r in results):
        glyphs=[]
    return results,glyphs


def marker_text(image):
    result=_predict(image)
    if result is None:return '',0
    run=_greedy(*result)
    return ''.join(c for c,p in run),min((p for c,p in run),default=0)


def _predict(crop_bgr):
    h, w = crop_bgr.shape[:2]
    if h < 6 or w < 12:
        return None
    crop_bgr = _trim_light_margin(crop_bgr)
    h, w = crop_bgr.shape[:2]
    session, labels = _model()
    width = min(640, round(48 * w / h))
    if width < 8:
        return None
    x = np.zeros((1, 3, 48, max(320, width)), np.float32)
    scaled = cv2.resize(crop_bgr, (width, 48))
    x[0, :, :, :width] = scaled.transpose(2, 0, 1) / 127.5 - 1
    probs = session.run(None, {"x": x})[0][0]
    return probs,labels


def _greedy(probs,labels):
    glyphs = []
    last = 0
    for row in probs:
        k = int(row.argmax())
        if k and labels[k].strip():
            if k!=last:
                glyphs.append((labels[k],float(row[k])))
            elif glyphs:
                glyphs[-1]=(labels[k],max(glyphs[-1][1],float(row[k])))
        last=k
    return glyphs


def recognize(crop_bgr,script):
    return evidence(crop_bgr,script)[0]


if __name__ == "__main__":
    for extension in CHECKSUMS:
        _read(extension, install=True)
    _model()
    print("Arabic-script PP-OCRv5 ready.")
