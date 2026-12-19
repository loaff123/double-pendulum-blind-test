"""Only after locking and replaying the prediction, open the reference tracks."""
from pathlib import Path
import itertools
import sys

import av
import numpy as np

from .io import read, sha, write
from .score import evaluate, angular_error
from .tracking import track
from .validate import tracker_reference, validate

MODELS = ["rigid","ideal","velocity","frozen"]


def compare(pred, ref, valid, cfg):
    args = [pred["times"], pred["manifest"]["cut"]]
    return {name: {str(int(100*q)): evaluate(*args, pred[name], ref, valid, pred["length"],
                                              threshold=q, sustain=cfg["sustain"])
                   for q in cfg["thresholds"]} for name in MODELS}


def judge(output):
    cfg = read(output/"protocol.json")
    audit = read(output/"audit.json")
    if sha(output/"lock.json") != audit["lock_sha256"] or not audit["identical"]:
        raise ValueError("Forecast does not match replay")
    p = read(output/"lock.json")
    n = len(p["times"])
    with av.open("data/original.mp4") as video:
        stream = itertools.islice(video.decode(video=0),n)
        observed,flags = track((f.to_ndarray(format="bgr24") for f in stream),cfg["clicks"])
    assert flags[:p["manifest"]["cut"]] == p["flags"]
    validation = validate(observed,flags,cfg["clicks"])
    reference = tracker_reference()[:n]
    valid = np.isfinite(reference).all(axis=(1,2))
    valid_obs = np.asarray(flags) == "ok"
    scores = compare(p,reference,valid,cfg)
    secondary = compare(p,observed,valid_obs,cfg)
    errors = np.linalg.norm(np.array(p["rigid"])[:,2]-reference[:,2],axis=1)
    angles = angular_error(p["rigid"],reference)
    def clean(arr,mask):
        return [row if ok else None for row,ok in zip(arr,mask)]
    write(output/"score.json",dict(
        lock_sha256=audit["lock_sha256"],tracker_sha256=sha("data/tracker.csv"),
        scores=scores, image_tracker_scores=secondary,
        source="ComPADRE Tracker marker centres (external proxy)",
        reference=clean(reference,valid), tip_px=clean(errors,valid), angles_deg=clean(angles,valid),
        observations=clean(observed,valid_obs), flags=flags, validation=validation))
    print("First sustained misses from first held-out PTS",flush=True)
    for name in MODELS:
        print(name,scores[name]["5"])


if __name__ == "__main__":
    judge(Path(sys.argv[1]))
