import json

import numpy as np
import pytest

from pendulum import synthetic as bench


def test_missing_outcomes_do_not_count_as_failures():
    trials = [
        {"scores": {m: {"seconds": elapsed, "miss": miss} for m in bench.MODELS}}
        for elapsed, miss in [(.2, 132), (1., None), (.0, 120), (.5, 150)]
    ]
    for rates in bench.rates(trials).values():
        assert rates[:3] == [.25, .25, .5]
        assert rates[5] == rates[-1] == .75


def test_cached_forecast_is_hashed_and_checked(tmp_path, monkeypatch):
    calls = []

    def dummy(request):
        calls.append(1)
        return {"rigid": [request["seed"]]}

    monkeypatch.setattr(bench, "run_worker", dummy)
    request = {"seed": 17}
    prediction = bench.freeze(request, "v1", tmp_path)
    assert prediction == bench.freeze(request, "v1", tmp_path)
    assert len(calls) == 1
    path, = tmp_path.glob("*.json")
    data = json.loads(path.read_text())
    data["lock"]["predictions"]["rigid"][0] = 999
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="checkpoint"):
        bench.freeze(request, "v1", tmp_path)
    assert prediction == bench.freeze(request, "v1", tmp_path, fresh=True)
    assert bench.freeze(request, "v2", tmp_path)[2] != prediction[2]


@pytest.mark.parametrize("group", ["clear", "interior", "cutoff"])
def test_synthetic_prefix_has_no_truth_or_suffix(group):
    seed = 111
    assert seed not in bench.SEEDS
    request, truth, info = bench.experiment(seed, group)
    assert truth.shape == (240, 3, 2)
    assert np.isfinite(truth).all()
    assert set(request) == {"times", "seed", "observations"}
    assert len(request["observations"]) == bench.CUT == len(request["times"]) // 2
    assert request["seed"] != seed
    rows = request["observations"]
    assert (rows[-1] is None) == (group == "cutoff")
    assert rows.count(None) == sum(b - a for a, b in info["missing"])
    assert not np.array_equal(rows[0], truth[0])
    assert bench.encode(request) == bench.encode(bench.experiment(seed, group)[0])


def test_low_motion_can_hide_a_trivial_forecast():
    _, truth, info = bench.experiment(133, "small_motion")
    static = np.repeat(truth[bench.CUT-1:bench.CUT], len(truth), axis=0)
    assert np.max(np.linalg.norm(truth[bench.CUT:, 2] - static[bench.CUT:, 2], axis=1)) > .1
    result = bench.measure({m: static for m in bench.MODELS}, truth, sum(info["lengths_px"]))
    assert result["frozen"]["miss"] is None
    assert result["frozen"]["tip_rmse_px"] > 0


def test_replay_one_published_gap_trial():
    """Recompute from its seed and check each onset with an independent window."""
    report = json.loads(bench.OUTPUT.read_text())
    trial = next(row for row in report["trials"] if row["condition"] == "cutoff")
    request, truth, meta = bench.experiment(trial["seed"], trial["condition"])
    predictions = bench.run_worker(request)
    tip = truth[120:, 2]
    for name, xy in predictions.items():
        error = np.linalg.norm(np.asarray(xy)[120:, 2] - tip, axis=1)
        scores = trial["scores"][name]
        for threshold, score in [(.02, scores["at_2pct"]), (.05, scores), (.10, scores["at_10pct"])]:
            over = error > threshold * sum(meta["lengths_px"])
            # At 60 Hz, six intervals need seven consecutive sample points.
            windows = np.lib.stride_tricks.sliding_window_view(over, 7)
            starts = np.flatnonzero(windows.all(axis=1))
            assert score["miss"] == (120 + starts[0] if len(starts) else None)
