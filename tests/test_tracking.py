"""Image tests with analytically known marker identities and projected paths."""

from pathlib import Path

import av
import cv2
import numpy as np
import pytest

from pendulum.tracking import _pair, track


def _frames(angles, blocked=()):
    """Draw two links of unequal length on a stationary camera."""
    clips, actual = [], []
    for i, (a, b) in enumerate(angles):
        pivot = np.array([320, 310])
        elbow = pivot + np.rint(100 * np.array([np.sin(a), np.cos(a)])).astype(int)
        tip = elbow + np.rint(160 * np.array([np.sin(b), np.cos(b)])).astype(int)
        frame = np.full((620, 640, 3), 124, np.uint8)
        cv2.polylines(frame, [np.array([pivot, elbow, tip])], False, (208, 212, 242), 28)
        for p in (elbow, tip):
            cv2.circle(frame, p, 10, (12, 16, 16), -1)
            cv2.circle(frame, p - [3, 0], 2, (255, 255, 255), -1)
        if i in blocked:
            cv2.rectangle(frame, tip - 44, tip + 44, (179, 179, 179), -1)
        clips.append(frame)
        actual.append([pivot, elbow, tip])
    return clips, np.array(actual)


def _prefix():
    source = Path(__file__).resolve().parents[1] / "data" / "original.mp4"
    with av.open(str(source)) as stream:
        for frame in stream.decode(video=0):
            if frame.time >= 2:
                break
            yield frame.to_ndarray(format="bgr24")


def test_real_prefix_marker_detection():
    clicks = [[610, 98], [808, 136], [790, 540]]
    xy, flags = track(_prefix(), clicks)
    assert xy.shape == (240, 3, 2)
    assert flags == ["ok"] * 240
    # Detect frozen, swapped or discontinuous trajectories.
    assert np.ptp(xy[:, 1, 0]) > 350
    assert np.ptp(xy[:, 2, 0]) > 475
    assert abs(np.diff(xy, n=2, axis=0)).max() < 12

    # An injected occlusion is a stress test, not an independent label.
    blocked = np.isin(np.arange(len(xy)) % 30, [17, 18])

    def masked():
        for i, frame in enumerate(_prefix()):
            if blocked[i]:
                x, y = xy[i, 2].astype(int)
                frame[y-40:y+40, x-40:x+40] = (i // 30 % 4) * 85
            yield frame

    after, states = track(masked(), clicks)
    np.testing.assert_array_equal(np.array(states) == "missing", blocked)
    np.testing.assert_allclose(after[~blocked], xy[~blocked], atol=2)


def test_folded_arms_crossing_and_wrap():
    # Tip passes through the line of the upper link and crosses the ±π seam.
    angles = [(0.25 * a, np.arctan2(np.sin(a), -np.cos(a))) for a in np.linspace(-.8, .8, 41)]
    images, actual = _frames(angles)
    xy, flags = track(iter(images), actual[0])
    assert flags == ["ok"] * len(images)
    np.testing.assert_allclose(xy, actual, atol=2)


def test_brief_tip_occlusion_recovers_without_backfilling():
    images, actual = _frames([(.3, a) for a in np.linspace(-.35, .35, 21)], blocked=(9, 10))
    xy, flags = track(images, actual[0])
    assert flags == ["ok"] * 9 + ["missing"] * 2 + ["ok"] * 10
    assert np.isnan(xy[9:11]).all()
    np.testing.assert_allclose(xy[11:], actual[11:], atol=2)


def test_tip_swap_rejected_even_with_higher_scores():
    pivot, elbow, tip = np.array([[300, 120], [400, 120], [400, 280]])
    lengths = np.array([100, 160])
    expected = np.stack([elbow, tip])
    sets = [[(tip, 5000), (elbow, 75)], [(elbow, 5000), (tip, 75)]]
    pair = _pair(sets, expected, pivot, 10, lengths, span=200)
    np.testing.assert_array_equal(pair, [pivot, elbow, tip])
    assert _pair([s[:1] for s in sets], expected, pivot, 10, lengths, span=200) is None


def test_bad_initial_points_raise():
    with pytest.raises(ValueError):
        track([], [[5, 4], [5, 4], [120, 175]])
    with pytest.raises(ValueError):
        track([], [[5, 4], [50, np.nan], [120, 175]])
