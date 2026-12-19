"""Recount both real score tables with integer PTS ticks and the standard library.

Run with --check-work immediately after a default run.py to also verify both
large, untracked prefix arrays and the two original copies of the prediction.
"""
import argparse
from bisect import bisect_left
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]


def require(condition, label):
    if not condition:
        raise ValueError(f"Verification failed: {label}")


def digest(path):
    with (ROOT / path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def recount(ticks, cut, clock, sustain, distances, limit):
    """For every possible onset, find the first eligible confirmation by PTS."""
    gap = 1.5 * median(b-a for a, b in zip(ticks, ticks[1:cut]))
    valid = [i for i in range(cut, len(ticks)) if distances[i] is not None]
    bound = valid[-1] if valid else None
    start = end = None
    for i in valid:
        j = bisect_left(ticks, ticks[i] + sustain / clock)
        stop = min(j + 1, len(ticks))
        if all(d is not None and d > limit for d in distances[i:stop]) and all(
                ticks[k] - ticks[k-1] <= gap for k in range(i+1, stop)):
            bound = i
            if j < len(ticks):
                start, end = i, j
            break
    elapsed = None if bound is None else (ticks[bound]-ticks[cut])*clock
    return dict(miss=start, confirmed=end, frames=None if bound is None else bound-cut,
                seconds=elapsed, valid=len(valid), total=len(ticks)-cut)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-work", action="store_true")
    args = parser.parse_args()
    cfg, frozen, audit, score = [json.loads((ROOT / f"results/{name}.json").read_text())
                                 for name in ("protocol", "lock", "audit", "score")]
    require(cfg == json.loads((ROOT / "data/protocol.json").read_text()), "protocol")
    require(digest("data/original.mp4") == cfg["source"] == audit["original"]["source"]
            == audit["black"]["source"], "source MP4")
    lock_sha = digest("results/lock.json")
    require(audit["identical"] and score["lock_sha256"] == audit["lock_sha256"]
            == audit["replay_sha256"] == lock_sha, "forecast lock and black replay")
    for file, expected in frozen["code_hashes"].items():
        require(digest("pendulum/" + file) == expected, file)
    manifest = frozen["manifest"]
    encoded = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(hashlib.sha256(encoded).hexdigest() == frozen["input_hashes"]["manifest.json"],
            "manifest hash")
    if args.check_work:
        for mode in ("real", "black"):
            for file, expected in {**frozen["input_hashes"], "lock.json": lock_sha}.items():
                path = f"work/{mode}/prefix/{file}"
                require(digest(path) == expected, path)

    ticks = manifest["ticks"]
    numerator, denominator = manifest["time_base"]
    clock = numerator / denominator
    cut = bisect_left(ticks, cfg["seconds"]*cfg["fraction"]/clock)
    require(cut == manifest["cut"] == frozen["parameters"]["cut_index"], "time cut")
    require(manifest["clicks"] == cfg["clicks"] and manifest["seed"] == cfg["seed"], "inputs")
    require(all(b > a for a, b in zip(ticks, ticks[1:])) and ticks[0] == 0
            and ticks[-1]*clock < cfg["seconds"], "presentation order")
    require([t*clock for t in ticks] == frozen["times"], "time conversion")
    black = hashlib.sha256()
    blank = bytes(math.prod(audit["black"]["frame_shape"]))
    for _ in ticks[cut:]:
        black.update(blank)
    require(audit["black"]["withheld_sha256"] == black.hexdigest()
            != audit["original"]["withheld_sha256"], "black frame audit")

    require(digest("data/tracker.csv") == score["tracker_sha256"], "Tracker input")
    with (ROOT / "data/tracker.csv").open(newline="") as file:
        rows = list(csv.reader(file))[1:]
    require([int(r[0]) for r in rows] == list(range(len(ticks))), "Tracker alignment")
    tracker = [[list(map(float, row[j:j+2])) for j in (1, 3, 5)] for row in rows]
    require(tracker == score["reference"], "saved Tracker positions")
    observed = score["observations"]
    require(score["flags"][:cut] == frozen["flags"], "prefix flags")
    prefix = [row for i, row in enumerate(observed[:cut]) if frozen["flags"][i] == "ok"]
    length = sum(median(math.dist(row[j], row[j+1]) for row in prefix) for j in (0, 1))
    require(math.isclose(length, frozen["length"], abs_tol=1e-9), "projected length")

    for table, reference in (("scores", tracker), ("image_tracker_scores", observed)):
        for model in ("rigid", "ideal", "velocity", "frozen"):
            errors = [math.dist(p[2], r[2]) if r else None
                      for p, r in zip(frozen[model], reference, strict=True)]
            for fraction in cfg["thresholds"]:
                got = recount(ticks, cut, clock, cfg["sustain"], errors, fraction*length)
                expected = score[table][model][str(round(fraction*100))]
                for key, value in got.items():
                    same = (math.isclose(value, expected[key], abs_tol=1e-10)
                            if key == "seconds" and value is not None else value == expected[key])
                    require(same, f"{table}/{model}/{fraction}/{key}")
                if table == "scores" and model == "rigid" and fraction == cfg["primary"]:
                    a, b = got["miss"], got["confirmed"]
                    print(f"Limit {fraction:.0%} × {length:.6f} px = {fraction*length:.6f} px")
                    print(f"Cut {cut}, onset {a}, confirmation {b}, elapsed {got['frames']} frames")
                    if a is not None:
                        print(f"({ticks[a]} − {ticks[cut]}) × {numerator}/{denominator}"
                              f" = {got['seconds']:.6f} s → {got['seconds']:.2f} s")
    print("Verified 24 real scores including censored bounds.")


if __name__ == "__main__":
    main()
