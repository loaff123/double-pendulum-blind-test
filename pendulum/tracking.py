"""Forward-only tracking of the two dark end caps in the wooden-arm clip."""

import cv2
import numpy as np


def _kernel(radius):
    """Zero-mean detector for a dark disk, light rim and off-centre reflection."""
    half = int(np.ceil(radius * 1.5))
    y, x = np.mgrid[-half:half+1, -half:half+1] / radius
    r = np.hypot(x, y)
    rim = (r > 1.04) & (r < 1.45)
    disk = r < 0.94
    shine = np.exp(-((x + 0.35)**2 + y**2) / (2 * 0.16**2))
    return (rim / rim.sum() - 1.55 * disk / disk.sum()
            + 0.55 * shine / shine.sum()).astype(np.float32)


def _candidates(frame, expected, kernel, span):
    """Collect local peaks after suppressing neighbours and flat masks."""
    pad = kernel.shape[0] // 2
    lo = np.maximum(0, np.floor(expected - span - pad).astype(int))
    hi = np.minimum(frame.shape[1::-1], np.ceil(expected + span + pad).astype(int))
    if np.any(hi - lo < kernel.shape[0]):
        return []
    roi = frame[lo[1]:hi[1], lo[0]:hi[0]]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    response = cv2.matchTemplate(gray.astype(np.float32), kernel, cv2.TM_CCORR)
    result = []
    for _ in range(4):
        _, value, _, (u, v) = cv2.minMaxLoc(response)
        if value < 18:
            break
        # A flat mask or the dark edge of the support can also produce a
        # positive disk response. Require a glint inside the dark cap.
        x, y = u + pad, v + pad
        half = pad // 2
        central = gray[y-half:y+half+1, x-half:x+half+1]
        width = max(1, pad // 5)
        shine_x = x - pad // 4
        glint = gray[y-width:y+width+1, shine_x-width:shine_x+width+1]
        peak = glint.max()
        if peak > 125 and peak - central.mean() > 45:
            result.append((lo + [x, y], value))
        cv2.circle(response, (u, v), half, 0, -1)
    return result


def _pair(sets, expected, pivot, radius, lengths, span):
    """Select both caps jointly under rigid-link and motion constraints."""
    best = -np.inf
    pair = None
    for elbow, a in sets[0]:
        for tip, b in sets[1]:
            points = np.array([pivot, elbow, tip])
            ratios = np.linalg.norm(np.diff(points, axis=0), axis=1) / lengths
            # A wide-angle lens changes apparent lengths across the image.
            if np.max(abs(ratios - 1)) > .20:
                continue
            shift = np.linalg.norm(points[1:] - expected, axis=1)
            if np.max(shift) > span:
                continue
            motion_cost = 16 * np.sum((shift / radius)**2)
            length_cost = 10 * np.sum(((ratios - 1) / .08)**2)
            score = a + b - motion_cost - length_cost
            if score > best:
                best = score
                pair = points
    return pair


def track(frames, clicks):
    """Return (N×3×2 pixel centres, status strings) for consecutive BGR frames.

    Clicks are ordered pivot, elbow, tip. The fixed pivot and link lengths
    come from frame zero. A failed match returns a missing row of NaNs.
    """
    initial = np.asarray(clicks, dtype=float)
    if initial.shape != (3, 2) or not np.isfinite(initial).all():
        raise ValueError("Expected three finite (x, y) coordinates.")
    lengths = np.linalg.norm(np.diff(initial, axis=0), axis=1)
    if np.min(lengths) < 20:
        raise ValueError("Link length too small for marker detection.")
    result, flags = [], []
    pivot = initial[0]
    last = initial[1:]
    velocity = np.zeros_like(last)
    last_idx = 0
    for i, frame in enumerate(frames):
        if i == 0:
            if np.any(initial < 0) or np.any(initial >= frame.shape[1::-1]):
                raise ValueError("A clicked coordinate lies outside the image.")
            radius = lengths.min() / 10
            kernel = _kernel(radius)
            result.append(initial)
            flags.append("ok")
            continue
        # Velocity guides the next search only. Never report extrapolations.
        dt = i - last_idx
        expected = last + velocity * dt
        span = (2.0 if i == 1 else .92 + min(dt - 1, 5) * .55) * radius
        sets = [_candidates(frame, p, kernel, span) for p in expected]
        pair = _pair(sets, expected, pivot, radius, lengths, span)
        if pair is None:
            result.append(np.full_like(initial, np.nan))
            flags.append("missing")
            continue
        velocity = .8 * (pair[1:] - last) / dt + .2 * velocity
        last = pair[1:]
        last_idx = i
        result.append(pair)
        flags.append("ok")
    return np.array(result).reshape(-1, 3, 2), flags
