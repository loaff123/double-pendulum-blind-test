"""Sample-based first sustained miss. No lookahead during prediction."""
import numpy as np


def angular_error(prediction, reference):
    links = [np.diff(np.array(x, float), axis=1) for x in (prediction, reference)]
    a, b = (np.arctan2(d[..., 0], d[..., 1]) for d in links)
    return abs(np.degrees(np.arctan2(np.sin(a-b), np.cos(a-b))))


def evaluate(times, cut, prediction, reference, valid, length, threshold=.05, sustain=.10):
    """Use exposure timestamps. 'cut' is the first hidden frame, zero based.

    When censored, a short unresolved exceedance only establishes a bound to
    its onset. Invalid frames break the run, never confirm it.
    """
    t = np.array(times, float)
    if not (0 < cut < len(t) and length > 0 and np.isfinite(t).all() and np.all(np.diff(t) > 0)):
        raise ValueError("Invalid length, timestamps or cut")
    distance = np.linalg.norm(np.asarray(prediction)[:, 2] - np.asarray(reference)[:, 2], axis=1)
    ok = np.asarray(valid, bool) & np.isfinite(distance)
    max_interval = 1.5 * np.median(np.diff(t[:cut+1]))
    onset = miss = last = confirmed = None
    for i in range(cut, len(t)):
        if t[i] - t[i-1] > max_interval or not ok[i] or distance[i] <= threshold*length:
            onset = None
        if not ok[i]:
            continue
        last = i
        if distance[i] > threshold*length:
            if onset is None:
                onset = i
            if t[i] - t[onset] >= sustain - 1e-10:
                miss, confirmed = onset, i
                break
    bound = onset if onset is not None else last
    return dict(miss=miss, confirmed=confirmed,
                seconds=None if bound is None else float(t[bound]-t[cut]),
                frames=None if bound is None else int(bound-cut),
                valid=int(ok[cut:].sum()), total=len(ok)-int(cut))
