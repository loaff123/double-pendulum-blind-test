"""External references for the scoring process only. No data is loaded on import."""

from hashlib import sha256
from pathlib import Path
import json
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
TRZ_SHA = "625fc0f3fc863b9ec0aa02dc8dfc629c3d5a72b0ed638bb99ab41427c40ae9c2"
N = 480


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def extract(trz):
    """Recreate the compact CSV from the exact ComPADRE Tracker archive."""
    _require(sha256(trz.read_bytes()).hexdigest() == TRZ_SHA, "Unexpected TRZ version")
    with zipfile.ZipFile(trz) as archive:
        movie = archive.read("videos/Double Pendulum_DoublePendulum.mp4")
        _require(sha256(movie).hexdigest() == sha256((DATA / "original.mp4").read_bytes()).hexdigest(),
                 "Tracker does not describe the supplied video")
        root = ET.fromstring(archive.read("Double Pendulum_DoublePendulum.trk"))

    def prop(node, name):
        return node.find(f"property[@name='{name}']")

    clip = prop(root, "videoclip").find("object")
    _require([int(prop(clip, k).text) for k in ("startframe", "stepsize", "stepcount")] == [0, 1, 1402],
             "Different frame indexing")
    _require(prop(root, "referenceframe").text == "masa A", "Unexpected moving reference")
    axes = prop(root, "coords").find("object/property[@name='framedata']/property/object")
    _require(float(prop(axes, "angle").text) == -90, "Unexpected axes")
    origin = [float(prop(axes, k).text) for k in ("xorigin", "yorigin")]
    tracks = {}
    for body in prop(root, "tracks").findall("property/object"):
        if not body.get("class").endswith(".PointMass"):
            continue
        keys = prop(body, "keyFrames").find("property").text.strip("{}").split(",")
        _require(set(range(N)) <= set(map(int, keys)), "Missing key frames")
        points = {int(p.get("name").strip("[]")): p.find("object") for p in prop(body, "framedata")}
        tracks[prop(body, "name").text] = [
            [float(prop(points[i], axis).text) for axis in ("x", "y")] for i in range(N)
        ]
    rows = np.column_stack((np.arange(N), np.tile(origin, (N, 1)), tracks["masa A"], tracks["masa B"]))
    _check_convention(rows[:, 1:].reshape(-1, 3, 2))
    np.savetxt(DATA / "tracker.csv", rows, fmt=["%d"] + ["%.6f"] * 6, delimiter=",",
               header="frame,pivot_x,pivot_y,elbow_x,elbow_y,tip_x,tip_y", comments="")


def _angles(xy):
    """Absolute angles from image down, positive toward image right."""
    d = np.diff(xy, axis=1)
    return np.arctan2(d[..., 0], d[..., 1])


def _check_convention(xy):
    _require(xy.shape == (N, 3, 2) and np.isfinite(xy).all(), "Incomplete reference")
    # The first link starts right of the pivot, the second hangs slightly left.
    a, b = np.rad2deg(_angles(xy)[0])
    _require(75 < a < 85 and -6 < b < 0, "Reference angles inconsistent with release image")
    # Check a second pose on the opposite side, without inferring a lag or offset.
    a, b = np.rad2deg(_angles(xy)[40])
    _require(-65 < a < -55 and 15 < b < 30, "Reference angles inconsistent with frame 40")


def tracker_reference():
    """Native 1280×720 image points, indexed by decoded MP4 frame number."""
    raw = np.loadtxt(DATA / "tracker.csv", delimiter=",", skiprows=1)
    _require(np.array_equal(raw[:, 0], np.arange(N)), "Non-contiguous Tracker frame numbers")
    xyz = raw[:, 1:].reshape(-1, 3, 2)
    _check_convention(xyz)
    return xyz


def _summary(xy, reference, valid):
    valid = np.asarray(valid) & np.isfinite(xy).all(axis=(1, 2))
    out = {"total": len(valid), "observed": int(valid.sum()), "median_px": None, "max_px": None,
           "median_angle_deg": None}
    if valid.any():
        observed, truth = xy[valid], reference[valid]
        dist = np.linalg.norm(observed - truth, axis=-1)
        delta = _angles(observed) - _angles(truth)
        error = np.rad2deg(abs(np.arctan2(np.sin(delta), np.cos(delta))))
        out.update(median_px=np.median(dist, axis=0).round(3).tolist(),
                   max_px=dist.max(axis=0).round(3).tolist(),
                   median_angle_deg=np.median(error, axis=0).round(3).tolist())
    return out


def _visual(rows, xy, valid):
    frames = [row["frame"] for row in rows]
    truth = np.array([row["joints"] for row in rows])
    return _summary(xy[frames], truth, valid[frames])


def _masked_trial(rows, clicks):
    import av
    from .tracking import track

    # In a separate replay, cover part of each tip for three frames. Keep the
    # occluder fixed in camera space during each pass. Mask coordinates are
    # never passed to the tracker, forecast or headline score.
    masks = {r["frame"] + lag: r["joints"][2] for r in rows for lag in (-1, 0, 1)}
    if clicks is None:
        clicks = json.loads((DATA / "protocol.json").read_text())["clicks"]

    def frames():
        with av.open(str(DATA / "original.mp4")) as stream:
            for i, frame in enumerate(stream.decode(video=0)):
                if i > max(masks) + 1:
                    break
                image = frame.to_ndarray(format="bgr24")
                if i in masks:
                    x, y = masks[i]
                    image[y-32:y+32, x-9:x+9] = 130
                yield image

    points, flags = track(frames(), clicks)
    valid = np.asarray(flags) == "ok"
    result = _visual(rows, points, valid)
    result["center_flags"] = {str(r["frame"]): flags[r["frame"]] for r in rows}
    return result


def validate(xy, flags, clicks=None):
    """Compare the real-image track with separate visual and Tracker proxies."""
    xy = np.asarray(xy)
    valid = np.asarray(flags) == "ok"
    _require(xy.shape == (N, 3, 2) and valid.shape == (N,), "Requires the original four-second clip")
    labels = json.loads((DATA / "annotations.json").read_text())
    clear = [r for r in labels if r["condition"] == "clear"]
    masks = [r for r in labels if r["condition"] == "occluded"]
    ref = tracker_reference()
    return {
        "clear": _visual(clear, xy, valid),
        "occluded_artificial": _masked_trial(masks, clicks),
        "tracking_vs_tracker": _summary(xy, ref, valid),
        "tracker_vs_visual": _visual(clear, ref, np.ones(N, dtype=bool)),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Recreate the scoring-only Tracker export")
    parser.add_argument("trz", type=Path)
    extract(parser.parse_args().trz)
