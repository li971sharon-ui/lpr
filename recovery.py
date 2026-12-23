"""Reference processing between model calls. No trained models or calibrated scores."""
from dataclasses import dataclass
import cv2
import numpy as np


def search_views(bgr):
    """Return original and optional dark-scene retry, both in source coordinates."""
    yield bgr
    ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    if np.median(ycc[:, :, 0]) < 70:
        lut = np.rint(255 * (np.arange(256) / 255) ** .75).astype(np.uint8)
        ycc[:, :, 0] = cv2.LUT(ycc[:, :, 0], lut)
        yield cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)


def rectify(bgr, corners, size):
    """Use ordered TL, TR, BR, BL. Return original warp, enhanced view, inverse."""
    points = np.asarray(corners, np.float32)
    if (points.shape != (4, 2) or not np.isfinite(points).all()
            or not cv2.isContourConvex(points)
            or cv2.contourArea(points, oriented=True) < 16
            or np.any(points < 0)
            or np.any(points >= bgr.shape[1::-1])):
        raise ValueError("Unreliable corners: route to fragment reader")
    w, h = size
    dst = np.float32([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]])
    matrix = cv2.getPerspectiveTransform(points, dst)
    raw = cv2.warpPerspective(bgr, matrix, size, flags=cv2.INTER_CUBIC)
    ycc = cv2.cvtColor(raw, cv2.COLOR_BGR2YCrCb)
    y = ycc[:, :, 0]
    if np.percentile(y, 95) - np.percentile(y, 5) < 100:
        ycc[:, :, 0] = cv2.createCLAHE(2., (4, 2)).apply(y)
    return raw, cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR), np.linalg.inv(matrix)


@dataclass
class Observation:
    track: str
    frame: str
    layout: str
    # All arrays use the same logical slot order and class vocabulary.
    logits: np.ndarray        # [slots, classes] joint SR/OCR logits
    visible: np.ndarray       # [slots] raw evidence quality in [0,1]
    glyphs: np.ndarray        # [slots, classes] aligned raw detector scores


def decode(observations, symbols, *, threshold=.95, margin=.20, support=.60):
    """One verified track and known layout. Final scores require calibration."""
    obs = list(observations)
    if not obs or len(obs) > 5 or len({o.frame for o in obs}) != len(obs):
        raise ValueError("Supply one to five distinct source frames")
    if len({(o.track, o.layout) for o in obs}) != 1 or not all(
            o.track and o.layout for o in obs):
        raise ValueError("Track or layout uncertain")
    if len(set(symbols)) < 2 or len(set(symbols)) != len(symbols) or '?' in symbols:
        raise ValueError("Expected distinct classes, excluding the gap marker")
    z, v, g = (np.stack([getattr(o, key) for o in obs]).astype(float)
               for key in ('logits', 'visible', 'glyphs'))
    if (z.ndim != 3 or not z.shape[1] or z.shape[-1] != len(symbols)
            or z.shape != g.shape or v.shape != z.shape[:2]
            or not all(np.isfinite(a).all() for a in (z, v, g))
            or any(np.any((a < 0) | (a > 1)) for a in (v, g))):
        raise ValueError("Invalid evidence dimensions or values")
    v[v < .4] = 0
    pooled = (z * v[..., None]).sum(0) / np.maximum(v.sum(0)[:, None], 1e-8)
    p = np.exp(pooled - pooled.max(-1, keepdims=True))
    p /= p.sum(-1, keepdims=True)
    slots = []
    for i, scores in enumerate(p):
        if not v[:, i].any():
            slots.append(dict(value='?', reason='hidden', frames=[]))
            continue
        a, b = scores.argsort()[-2:][::-1]
        votes = (g[:, i] >= support) & (v[:, i, None] > 0)
        frames = [o.frame for o, ok in zip(obs, votes[:, a]) if ok]
        if np.delete(votes, a, axis=1).any():
            reason = 'conflict'
        elif not frames:
            reason = 'unsupported'
        elif scores[a] < threshold or scores[a] - scores[b] < margin:
            reason = 'uncertain'
        else:
            reason = 'accepted'
        slots.append(dict(value=symbols[a] if reason == 'accepted' else '?',
                          reason=reason, frames=frames,
                          candidates=[(symbols[j], float(scores[j])) for j in (a, b)]))
    values = [s['value'] for s in slots]
    status = ('full' if '?' not in values else
              'unreadable' if set(values) == {'?'} else 'partial')
    return dict(track=obs[0].track, layout=obs[0].layout, status=status,
                text=''.join(values), slots=slots)
