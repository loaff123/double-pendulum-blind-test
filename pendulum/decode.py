"""Decode with native presentation timestamps and send only the prefix to fit."""
import argparse
import hashlib
from pathlib import Path

import av
import numpy as np

from .io import read, sha, write


def check_clock(times, nominal=120):
    dt = np.diff(times)
    if not (len(dt) and np.isfinite(dt).all() and np.all(dt > 0)):
        raise ValueError("Cannot establish a monotonic presentation clock")
    if abs(nominal * np.median(dt)-1) > .02:
        raise ValueError("Frame rate conflicts with presentation timestamps")


def split(source, base, cfg, black=False):
    if sha(source) != cfg["source"]:
        raise ValueError("MP4 differs from pre-registered input")
    prefix = base/"prefix"
    prefix.mkdir(parents=True, exist_ok=True)
    end = cfg["seconds"]
    cut = end*cfg["fraction"]
    ticks, repeats, sums, hidden = [], [], set(), hashlib.sha256()
    count = 0
    with av.open(str(source)) as video:
        stream = video.streams.video[0]
        clock = stream.time_base
        for frame in video.decode(stream):
            if frame.pts is None:
                raise ValueError("Missing PTS")
            t = float(frame.pts * clock)
            if t >= end:
                break
            pixels = frame.to_ndarray(format="bgr24")
            if black and t >= cut:
                pixels.fill(0)
            if not black:
                digest = hashlib.sha256(pixels).digest()
                if digest in sums:
                    repeats.append(len(ticks))
                sums.add(digest)
            if t < cut:
                if not ticks:
                    frames = np.lib.format.open_memmap(prefix/"frames.npy", mode="w+",
                        dtype=np.uint8, shape=(round(cut*120), *pixels.shape))
                frames[count] = pixels
                count += 1
            else:
                hidden.update(pixels)
            ticks.append(frame.pts)
    times = np.array(ticks)*float(clock)
    check_clock(times)
    if count != len(frames) or len(ticks) != round(end*120) or len(ticks) <= count:
        raise ValueError("Unexpected MP4 frame count")
    frames.flush()
    manifest = dict(ticks=ticks, time_base=[clock.numerator, clock.denominator],
                    cut=count, seed=cfg["seed"], clicks=cfg["clicks"])
    write(prefix/"manifest.json", manifest)
    write(base/"decode.json", dict(black=black, source=cfg["source"], withheld_sha256=hidden.hexdigest(),
          duplicates=None if black else repeats, frame_shape=frames.shape[1:],
          min_dt=float(np.diff(times).min()), max_dt=float(np.diff(times).max()),
          frames=len(ticks), first=times[0], last=times[-1], first_hidden=times[count]))
    print("Decoded", count, "+", len(ticks)-count, "frames, black =",black, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base",type=Path)
    parser.add_argument("config",type=Path)
    parser.add_argument("--black",action="store_true")
    args = parser.parse_args()
    split(Path("data/original.mp4"),args.base,read(args.config),args.black)
