"""Check the external scoring proxy independently of tracking and fitting."""

import json

import numpy as np
import pytest

from pendulum import validate as v


def test_tracker_angles_and_frame_alignment():
    ref = v.tracker_reference()
    assert ref.shape == (480, 3, 2)
    np.testing.assert_allclose(np.rad2deg(v._angles(ref)[[0, 40]]),
                               [[80.42, -3.26], [-60.64, 21.21]], atol=0.01)
    labels = json.loads((v.DATA / "annotations.json").read_text())
    clear = {row["frame"]: row for row in labels if row["condition"] == "clear"}
    occluded = [row for row in labels if row["condition"] == "occluded"]
    assert len(clear) == 18 and len(occluded) == 6
    assert all(row["joints"] == clear[row["frame"]]["joints"] for row in occluded)
    # Catch frame shifts and axis swaps at widely separated poses.
    errors = v._visual(clear.values(), ref, np.ones(480, bool))
    assert max(errors["max_px"]) < 15


@pytest.mark.parametrize("alter", [
    lambda x: x[:, [0, 2, 1]],  # swapped cap identities
    lambda x: x[..., ::-1],     # swapped pixel axes
    lambda x: x[:-1],
])
def test_reject_unmatched_reference(alter):
    with pytest.raises(ValueError):
        v._check_convention(alter(v.tracker_reference()))


def test_only_observed_positions_count_and_angles_wrap():
    # Tiny left/right deviations from straight up straddle the branch cut.
    observed = np.array([[[0, 0], [0.01, -1], [0.02, -2]]] * 3, dtype=float)
    reference = observed * [-1, 1]
    observed[1] = np.nan
    observed[2] += 999
    summary = v._summary(observed, reference, [True, True, False])
    assert summary["observed"] == 1 and summary["total"] == 3
    assert summary["median_px"] == [0, .02, .04]
    assert summary["median_angle_deg"] == [1.146, 1.146]
    empty = v._summary(observed, reference, [False] * 3)
    assert empty["observed"] == 0
    assert empty["median_px"] is None
    json.dumps(empty, allow_nan=False)


def test_wrong_archive_rejected(tmp_path):
    bad = tmp_path / "wrong.trz"
    bad.write_text("An HTML download page")
    with pytest.raises(ValueError, match="Unexpected TRZ"):
        v.extract(bad)
