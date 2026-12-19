"""Independent checks of dynamics, geometry, blindness and the baseline conventions."""
import json

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from pendulum.model import angles, coefficients, energy, fit_predict, project, simulate


LENGTHS = [180., 360.]
INITIAL = [1.27, -.48, -.5, .1]
PIVOT = [365., 75.]
T = np.arange(240) / 60


def test_conservative_energy_and_step_halving():
    p = coefficients(LENGTHS, d1=0., d2=0.)
    states = simulate(T, INITIAL, p)
    e = energy(states, p)
    assert np.ptp(e) / e[0] < 1e-5
    fine = simulate(T, INITIAL, p, step=1/960)
    diff = project(fine, LENGTHS, PIVOT) - project(states, LENGTHS, PIVOT)
    assert np.linalg.norm(diff, axis=-1).max() < .01


def test_each_damper_dissipates_the_expected_work():
    t = np.arange(1921) / 480
    for pivot, elbow in [(.3, 0.), (0., .15), (.2, .12)]:
        p = coefficients(LENGTHS, d1=pivot, d2=elbow)
        states = simulate(t, INITIAL, p)
        e = energy(states, p)
        u, v = states.T[2:]
        work = np.trapezoid(pivot * u**2 + elbow * (u-v)**2, t)
        assert work > 0 and np.max(np.diff(e)) < 1e-7
        assert e[0] - e[-1] == pytest.approx(work, rel=1e-4)


def test_ideal_against_unscaled_point_bob_equations():
    # Directly solve the dimensional Lagrange equations independently of _rhs/RK4.
    l1, l2, m1, m2, g = .17, .34, .33, .6, 9.81

    def rhs(_, q):
        a, b, u, v = q
        coupling = m2*l1*l2*np.cos(a-b)
        inertia = [[(m1+m2)*l1**2, coupling], [coupling, m2*l2**2]]
        force1 = -(m1+m2)*g*l1*np.sin(a) - m2*l1*l2*np.sin(a-b)*v**2
        force2 = -m2*g*l2*np.sin(b) + m2*l1*l2*np.sin(a-b)*u**2
        return [u, v, *np.linalg.solve(inertia, [force1, force2])]

    t = T[:90]
    reference = solve_ivp(rhs, [0., t[-1]], INITIAL, t_eval=t,
                          method="DOP853", atol=1e-12, rtol=1e-12)
    p = coefficients([l1, l2], g/l1, m1/m2, 1., 1., 0., 0.)
    np.testing.assert_allclose(simulate(t, INITIAL, p), reference.y.T, atol=1e-5)


def test_different_parameters_identical_angles_and_similar_pixels():
    # Two distinct physical combinations yield exactly the same normalized moments.
    other = [180., 371.25]
    p = coefficients(LENGTHS, 55., .8, .25, .6)
    q = coefficients(other, 55., 379/512, 82/379, .5)
    np.testing.assert_allclose(p, q, rtol=1e-13)
    a = simulate(T, INITIAL, p)
    b = simulate(T, INITIAL, q)
    np.testing.assert_allclose(a, b, atol=1e-9)
    diff = project(a, LENGTHS, PIVOT) - project(b, other, PIVOT)
    np.testing.assert_allclose(np.linalg.norm(diff[:, 2], axis=1), 11.25)


def test_angle_wrap_both_directions_and_distortion():
    q = np.array([[3., -3.], [3.2, -3.3], [3.5, -3.6]])
    np.testing.assert_allclose(angles(project(q, LENGTHS, PIVOT)), q)
    x = project(q, LENGTHS, PIVOT, (.08, .9, -.01, -.3))
    np.testing.assert_allclose(x[:, 0], np.tile(PIVOT, (3, 1)))
    assert not np.allclose(x[:, 2], project(q, LENGTHS, PIVOT)[:, 2])


def test_prefix_gaps_outlier_recovery_and_seed_replay():
    coeff = coefficients(LENGTHS, 51., .75, .15, .33, .2, .19)
    truth = project(simulate(T, INITIAL, coeff, step=1/1920), LENGTHS, PIVOT)
    xy = truth[:120].copy()
    good = np.ones(len(xy), dtype=bool)
    good[38:45] = good[-5:] = False
    xy[~good] = np.nan
    xy[51, 2] += [60., -50.]  # a gross misdetection that escaped filtering
    out = fit_predict(T, xy, good, seed=13)
    xy[~good] = 1e7
    assert fit_predict(T, xy, good, seed=13) == out
    json.dumps(out, allow_nan=False)
    assert len(out["diagnostics"]["start_costs"]) == 3
    assert len(out["samples"]) == 16
    assert np.std(np.asarray(out["samples"])[:, -1, 2, 0]) > .01
    assert np.linalg.norm(np.asarray(out["rigid"])[120:, 2] - truth[120:, 2], axis=1).max() < 6.
    assert np.all(np.asarray(out["frozen"])[120:] == xy[114])
    assert out["parameters"]["cut_index"] == 120
    assert not np.allclose(out["ideal"][120:], out["rigid"][120:])


def test_invalid_clock_measurement_and_mass_matrix():
    with pytest.raises(ValueError, match="increasing"):
        simulate([0., .1, .1], INITIAL, coefficients(LENGTHS))
    with pytest.raises(ValueError, match="positive definite"):
        simulate(T, INITIAL, [.5, 2., 0., 0., 0., 0.])
    with pytest.raises(ValueError, match="12 valid"):
        fit_predict(T, np.zeros((20, 3, 2)), np.zeros(20, dtype=bool))
