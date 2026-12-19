"""Worker. Run from a folder containing only the allowed clock and prefix."""
from pathlib import Path

import numpy as np

from .io import read, sha, write
from .model import fit_predict
from .tracking import track


def freeze():
    cfg = read("manifest.json")
    assert set(cfg) == {"ticks","time_base","cut","seed","clicks"}
    t = np.array(cfg["ticks"]) * (cfg["time_base"][0] / cfg["time_base"][1])
    frames = np.load("frames.npy", mmap_mode="r")
    assert len(frames) == cfg["cut"]
    xy, flags = track(frames, cfg["clicks"])
    valid = np.asarray(flags) == "ok"
    if valid.mean() < .85:
        raise ValueError("Insufficient prefix coverage. Check first-frame centres.")
    lengths = np.median(np.linalg.norm(np.diff(xy[valid],axis=1), axis=-1),axis=0)
    metadata = dict(manifest=cfg, input_hashes={n:sha(n) for n in ["manifest.json","frames.npy"]},
                    code_hashes={n:sha(Path(__file__).with_name(n))
                                 for n in ["forecast.py","tracking.py","model.py"]},
                    length=float(sum(lengths)), flags=flags, times=t)
    print("Fitting",valid.sum(),"samples. Reference length", metadata["length"], flush=True)
    result = fit_predict(t, xy, valid, seed=cfg["seed"])
    for name in ["rigid","velocity","ideal","frozen"]:
        assert np.shape(result[name]) == (len(t),3,2)
    write("lock.json",dict(**metadata, **result))
    Path("lock.sha256").write_text(sha("lock.json")+"  lock.json\n")


if __name__ == "__main__":
    freeze()
