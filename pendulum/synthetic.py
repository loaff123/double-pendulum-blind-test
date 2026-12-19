"""A separate, fixed-seed challenge for the forecaster, scored against exact joints."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np


# Frozen before running the benchmark. Development tests use disjoint seeds.
SEEDS = tuple(range(615701, 615713))
CONTROL = 904127
MODELS = ("rigid", "ideal", "velocity", "frozen")
TIMES = np.arange(240, dtype=float) / 60
CUT = len(TIMES) // 2
HORIZONS = [h / 10 for h in range(19)]
CACHE = Path("work/synthetic")
OUTPUT = Path("results/synthetic.json")


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def experiment(seed, group):
    """Generate truth with a finer time step and then simulate prefix observations."""
    from .model import coefficients, project, simulate

    rng = np.random.default_rng(seed)
    upper = rng.uniform(160, 220)
    lengths = [upper, upper * rng.uniform(1.5, 2.25)]
    pivot = [610., 98.]
    physics = dict(
        rate=rng.uniform(35, 70),
        mass=rng.uniform(.4, .8),
        end1=rng.uniform(.10, .35),
        end2=rng.uniform(.08, .30),
        d1=rng.uniform(.03, .30),
        d2=rng.uniform(.02, .18),
    )
    state = [rng.choice([-1, 1]) * rng.uniform(.4, 1.5),
             rng.uniform(-1, 1), *rng.uniform(-1.5, 1.5, 2)]
    # Half-open ranges are dropped entirely, including both joint measurements.
    gaps = []
    if group == "clear":
        noise = rng.uniform(.1, .5)
    elif group == "interior":
        noise = rng.uniform(.7, 1.8)
        start = int(rng.integers(24, 80))
        gaps = [(start, start + int(rng.integers(3, 10)))]
    elif group == "cutoff":
        noise = rng.uniform(1.8, 3.0)
        gaps = [(42, 49), (CUT - int(rng.integers(4, 9)), CUT)]
    elif group == "small_motion":
        # The threshold exceeds the excursion. A static baseline can survive.
        state = [.003, -.004, 0., 0.]
        noise = 0.
    else:
        raise ValueError("Unknown synthetic condition")
    coeff = coefficients(lengths, **physics)
    states = simulate(TIMES, state, coeff, step=1/1920)
    truth = np.asarray(project(states, lengths, pivot))
    xy = truth[:CUT].copy()
    xy[:, 1:] += rng.normal(0., noise, size=xy[:, 1:].shape)
    valid = np.ones(CUT, dtype=bool)
    for start, stop in gaps:
        valid[start:stop] = False

    # No truth, simulation seed, physical parameters or future observations
    # enter the worker. Only the output clock extends beyond the prefix.
    request = {
        "times": TIMES.tolist(), "seed": 9,
        "observations": [row.tolist() if ok else None for row, ok in zip(xy, valid)],
    }
    meta = dict(seed=seed, condition=group, lengths_px=lengths, initial=state,
                physics=physics, noise_px=noise, missing=gaps)
    return request, truth, meta


def predict(request):
    from .model import fit_predict

    rows = request["observations"]
    times = np.asarray(request["times"])
    valid = np.array([row is not None for row in rows])
    xy = np.full((len(rows), 3, 2), np.nan)
    xy[valid] = [row for row in rows if row is not None]
    output = fit_predict(times, xy, valid, seed=request["seed"])
    return {name: np.asarray(output[name]).tolist() for name in MODELS}


def run_worker(request):
    result = subprocess.run(
        [sys.executable, "-m", "pendulum.synthetic", "--predict"],
        input=encode(request), check=True, stdout=subprocess.PIPE,
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
    )
    return json.loads(result.stdout)


def freeze(request, engine, directory, fresh=False):
    """Checkpoint the forecast before opening it for scoring. Resume by input hash."""
    digest = sha(encode(request))
    path = directory / f"{digest}-{engine}.json"
    if fresh or not path.exists():
        data = dict(input=request, engine=engine, predictions=run_worker(request))
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(encode({"lock": data, "sha256": sha(encode(data))}))
        tmp.replace(path)
    saved = json.loads(path.read_bytes())
    lock = saved["lock"]
    if (sha(encode(lock)) != saved["sha256"] or
            sha(encode(lock["input"])) != digest or lock["engine"] != engine):
        raise ValueError("Invalid checkpoint. Run again with --fresh.")
    return lock["predictions"], digest, saved["sha256"]


def measure(predictions, truth, length):
    from .score import evaluate

    scores = {}
    valid = np.ones(len(truth), dtype=bool)
    for name in MODELS:
        xy = np.asarray(predictions[name])
        if xy.shape != truth.shape or not np.isfinite(xy).all():
            raise ValueError(f"Malformed {name} trajectory")
        tip_error = xy[CUT:, 2] - truth[CUT:, 2]
        row = {"tip_rmse_px": float(np.sqrt(np.mean(np.sum(tip_error**2, axis=1))))}
        for threshold in (.02, .05, .10):
            result = evaluate(TIMES, CUT, xy, truth, valid, length, threshold=threshold)
            score = {k: result[k] for k in ("seconds", "frames", "miss")}
            if threshold == .05:
                row.update(score)
            else:
                row[f"at_{round(threshold * 100)}pct"] = score
        scores[name] = row
    return scores


def rates(trials):
    """Fraction whose sustained error has already begun by each horizon."""
    out = {}
    for name in MODELS:
        rows = [trial["scores"][name] for trial in trials]
        onsets = [r["seconds"] for r in rows if r["miss"] is not None]
        out[name] = [sum(t <= h + 1e-9 for t in onsets) / len(rows) for h in HORIZONS]
    return out


def benchmark(fresh):
    engine = sha(b"".join(Path(p).read_bytes() for p in
                          (__file__, Path(__file__).with_name("model.py"), "requirements.txt")))
    CACHE.mkdir(parents=True, exist_ok=True)

    def trial(seed, group):
        request, truth, info = experiment(seed, group)
        predictions, digest, lock = freeze(request, engine, CACHE, fresh)
        scores = measure(predictions, truth, sum(info["lengths_px"]))
        print(f"{seed} {group}   rigid {scores['rigid']['seconds']:.3f}s", flush=True)
        return dict(**info, input_sha256=digest, lock_sha256=lock, scores=scores)

    trials = [trial(seed, ("clear", "interior", "cutoff")[i % 3])
              for i, seed in enumerate(SEEDS)]
    result = dict(
        fps=60, cut=CUT, frames=len(TIMES), threshold=.05, hold_s=.10,
        engine_sha256=engine, horizons=HORIZONS, rates=rates(trials), trials=trials,
        counterexample=trial(CONTROL, "small_motion"),
    )
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", action="store_true", help="Ignore cached forecasts")
    parser.add_argument("--predict", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.predict:
        sys.stdout.buffer.write(encode(predict(json.load(sys.stdin))))
    else:
        benchmark(args.fresh)
