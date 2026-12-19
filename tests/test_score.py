import numpy as np
import pytest
from pendulum.score import angular_error, evaluate


def run(x, missing=(), t=None):
    p = np.zeros((len(x)+2,3,2))
    r = p.copy()
    r[2:,2,0] = x
    ok = np.ones(len(p), bool)
    ok[list(missing)] = False
    return evaluate(np.arange(len(p))*.05 if t is None else t, 2, p, r, ok, 100)


def test_strict_threshold_and_backdating():
    s = run([5,6,6,5,6,6,6,4])
    assert (s['miss'],s['confirmed'],s['frames']) == (6,8,4)
    assert s['seconds'] == pytest.approx(.20)


def test_gaps_do_not_confirm_a_miss():
    assert run([6]*5,[4])['miss'] is None
    assert run([6]*4,t=[0,.05,.1,.15,.40,.45])['miss'] is None
    assert run([6]*6,[4])['miss'] == 5
    assert run([6]*2,[2,3])['seconds'] is None


def test_censoring():
    assert run([2,3,4])['frames'] == 2
    assert run([1,1,7,7])['frames'] == 2
    assert run([6,6,6])['seconds'] == 0


def test_wrap():
    def xy(deg):
        a = np.radians(deg)
        return [np.array([[0,0],[np.sin(a),np.cos(a)],[0,0]])]
    assert np.allclose(angular_error(xy(179),xy(-179)), 2)
