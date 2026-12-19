"""Planar compound double pendulum. Only prefix measurements enter this module."""

from math import ceil, cos, sin

import numpy as np
from numba import njit
from scipy.optimize import least_squares


def coefficients(lengths, rate=55., mass=.55, end1=.25, end2=.2, d1=.1, d2=.1):
    """Coupling-normalized [J1, J2, G1, G2, D1, D2] for rods with end loads.

    Length unit L1, mass unit m2, rate g/L1. For end fraction f and
    length l, COM=(1+f)l/2 and inertia about the hinge=(1+2f)m*l²/3.
    """
    ratio = lengths[1] / lengths[0]
    c1, c2 = (1 + end1) / 2, (1 + end2) * ratio / 2
    j1 = 1 + mass * (1 + 2 * end1) / 3
    j2 = (1 + 2 * end2) * ratio**2 / 3
    return np.array([j1 / c2, j2 / c2, rate * (1 + mass * c1) / c2, rate, d1, d2])


@njit(cache=True)
def _rhs(q, p):
    a, b, u, v = q
    A, B, G, H, D, E = p
    c, s = cos(a - b), sin(a - b)
    rhs1 = -s * v*v - G * sin(a) - D * u - E * (u - v)
    rhs2 = s * u*u - H * sin(b) + E * (u - v)
    det = A * B - c*c
    return u, v, (B * rhs1 - c * rhs2) / det, (A * rhs2 - c * rhs1) / det


@njit(cache=True)
def _advance(q, slope, h):
    return (q[0] + h*slope[0], q[1] + h*slope[1],
            q[2] + h*slope[2], q[3] + h*slope[3])


@njit(cache=True)
def _integrate(times, state, p, step):
    states = np.empty((len(times), 4))
    q = state[0], state[1], state[2], state[3]
    states[0] = q
    for i in range(1, len(times)):
        dt = times[i] - times[i - 1]
        count = max(1, ceil(dt / step))
        h = dt / count
        for _ in range(count):
            k1 = _rhs(q, p)
            k2 = _rhs(_advance(q, k1, h * .5), p)
            k3 = _rhs(_advance(q, k2, h * .5), p)
            k4 = _rhs(_advance(q, k3, h), p)
            q = _advance(_advance(_advance(_advance(q, k1, h/6), k2, h/3), k3, h/3), k4, h/6)
        states[i] = q
    return states


def simulate(times, state, coeff, step=1/480):
    """RK4 at actual timestamps. Angles are absolute, increasing toward screen right."""
    t = np.asarray(times, dtype=float)
    p = np.asarray(coeff, dtype=float)
    if not len(t) or step <= 0 or np.any(np.diff(t) <= 0) or not np.isfinite(t).all():
        raise ValueError("Need finite increasing times and positive step")
    if p[0] * p[1] <= 1 or min(p[:2]) <= 0:
        raise ValueError("The mass matrix must be positive definite")
    return _integrate(t, np.asarray(state, dtype=float), p, step)


def energy(states, coeff):
    """Mechanical energy in units of the inertial coupling m2 L1 c2."""
    a, b, u, v = np.asarray(states).T
    A, B, G, H, _, _ = coeff
    return (.5 * A * u**2 + .5 * B * v**2 + np.cos(a - b) * u * v
            + G * (1 - np.cos(a)) + H * (1 - np.cos(b)))


def angles(xy):
    """Unwrap the two observed link angles independently, in chronological order."""
    d = np.diff(np.asarray(xy), axis=1)
    return np.unwrap(np.arctan2(d[..., 0], d[..., 1]), axis=0)


def project(states, lengths, pivot, projection=(0., 1., 0., 0.)):
    """Fixed pin, weak affine foreshortening, and a first-order radial lens term."""
    roll, aspect, shear, k = projection
    theta = np.asarray(states)[:, :2] + roll
    radius = np.sum(lengths)
    xy = np.empty((len(theta), 3, 2))
    xy[:, 0] = pivot
    x = np.cumsum(np.sin(theta) * lengths, axis=1)
    y = np.cumsum(np.cos(theta) * lengths, axis=1)
    X, Y = x + shear * y, aspect * y - .45 * radius
    f = 1 + k * (X**2 + Y**2) / radius**2
    xy[:, 1:, 0] = pivot[0] + f * X
    xy[:, 1:, 1] = pivot[1] + f * Y + (.45 + k * .45**3) * radius
    return xy


def _solution(times, x, pivot, step=1/480):
    coeff = coefficients(x[4:6], *x[6:12])
    states = _integrate(times, x[:4], coeff, step)
    return project(states, x[4:6], pivot, x[12:]), states, coeff


def _fit(t, xy, pivot):
    # Initial velocities are extrapolated only from a short span of the prefix.
    q = angles(xy)
    take = min(len(t), max(5, np.searchsorted(t, t[0] + .083)))
    speed = np.polyfit(t[:take] - t[0], q[:take], deg=2)[1]
    lengths = np.median(np.linalg.norm(np.diff(xy, axis=1), axis=2), axis=0)
    if lengths.min() < 1:
        raise ValueError("Degenerate measured link")
    init = np.r_[q[0], np.clip(speed, -14, 14), lengths, 55, .6, .2, .2, .1, .05, 0, 1, 0, 0]
    low = np.r_[q[0]-.6, -24, -24, lengths*.78, 12, .10, 0, 0, 0, 0, -.18, .75, -.15, -.45]
    high = np.r_[q[0]+.6, 24, 24, lengths*1.28, 145, 3., .90, .90, 2., 2., .18, 1.25, .15, .3]
    scales = np.r_[.08, .08, 1, 1, lengths*.045, 12, .4, .25, .25, .2, .2, .03, .05, .03, .1]
    sigma = max(1., lengths.sum() * .009)
    # Soft priors limit ill-conditioned fits, especially near equilibrium.
    def residual(x, n, step):
        pred = _solution(t[:n], x, pivot, step)[0]
        data = (pred[:, 1:] - xy[:n, 1:]).ravel()
        return np.r_[data, sigma * (x - init) / scales]

    # Start on a short arc before optimizing the whole prefix to reduce phase aliases.
    warmup = max(10, int(len(t) * .38))
    fits = []
    for rate, mass, load in [(40, .5, .1), (63, .8, .38), (88, 1.2, .55)]:
        x = init.copy()
        x[6:10] = rate, mass, load, load
        for n, iterations, loss_scale, step in [(warmup, 32, 4*sigma, 1/240),
                                                 (len(t), 65, sigma, 1/480)]:
            result = least_squares(residual, x, args=(n, step), bounds=(low, high),
                                   x_scale=scales, loss="soft_l1", f_scale=loss_scale,
                                   max_nfev=iterations, ftol=1e-7)
            x = result.x
        fits.append(result)
    return min(fits, key=lambda r: r.cost), fits, low, high, sigma


def _sensitivity(t, t_fit, xy, pivot, fit, low, high, sigma, seed):
    """Sample nearby state/parameter changes and keep only comparable prefix fits."""
    rng = np.random.default_rng(seed)
    _, s, vt = np.linalg.svd(fit.jac, full_matrices=False)
    rms = np.sqrt(np.mean(fit.fun[:-len(fit.x)]**2))
    runs = []
    for _ in range(16):
        delta = vt.T @ (rng.standard_normal(len(s)) * 2 * max(sigma, rms) / np.maximum(s, 1e-7))
        for _ in range(14):
            alt = np.clip(fit.x + delta, low, high)
            pred = _solution(t_fit, alt, pivot)[0]
            if np.sqrt(np.mean((pred[:, 1:] - xy[:, 1:])**2)) <= 1.20 * rms + .75:
                runs.append(_solution(t, alt, pivot)[0].tolist())
                break
            delta *= .5
    return runs


def fit_predict(times, xy, valid, seed=9):
    """Fit only to supplied prefix rows and predict without further observations."""
    t = np.asarray(times, dtype=float)
    xy = np.asarray(xy, dtype=float)
    n = len(xy)
    if n >= len(t) or np.any(np.diff(t) <= 0) or not np.isfinite(t).all():
        raise ValueError("Expected increasing timestamps and a nonempty horizon")
    mask = np.asarray(valid, dtype=bool) & np.isfinite(xy).all(axis=(1, 2))
    if mask.sum() < 12:
        raise ValueError("Need at least 12 valid prefix frames")
    obs, t_obs = xy[mask], t[:n][mask]
    pivot = np.median(obs[:, 0], axis=0)
    fit, fits, low, high, sigma = _fit(t_obs, obs, pivot)
    x = fit.x
    first, last = np.flatnonzero(mask)[[0, -1]]
    if first:
        raise ValueError("Initial pivot, elbow and tip clicks required")
    rigid, states, coeff = _solution(t, x, pivot)
    samples = _sensitivity(t, t_obs, obs, pivot, fit, low, high, sigma, seed)
    ideal, frozen, velocity = [np.where(mask[:, None, None], xy, rigid[:n]) for _ in range(3)]
    point = coefficients(x[4:6], x[6], x[7], 1., 1., 0., 0.)
    ideal_run = simulate(t[last:], states[last], point)
    ideal = np.concatenate([ideal, project(ideal_run[n-last:], x[4:6], pivot, x[12:])])
    frozen = np.concatenate([frozen, np.repeat(xy[last:last+1], len(t)-n, axis=0)])
    q = angles(obs)
    tail = max(0, min(len(q)-3, np.searchsorted(t_obs, t_obs[-1]-.05)))
    slope = np.polyfit(t_obs[tail:] - t_obs[-1], q[tail:], deg=1)[0]
    future = q[-1] + (t[n:, None] - t_obs[-1]) * slope
    final_lengths = np.linalg.norm(np.diff(xy[last], axis=0), axis=1)
    velocity = np.concatenate([velocity, project(future, final_lengths, pivot)])
    half = _solution(t, x, pivot, step=1/960)[0]
    free = coeff.copy()
    free[4:] = 0
    free_energy = energy(simulate(t, x[:4], free), free)
    damped_energy = energy(states, coeff)
    return {
        "rigid": rigid.tolist(), "ideal": ideal.tolist(), "frozen": frozen.tolist(),
        "velocity": velocity.tolist(), "samples": samples,
        "parameters": {
            "coefficients": coeff.tolist(), "lengths": x[4:6].tolist(),
            "pivot": pivot.tolist(), "cut_state": states[n].tolist(), "cut_index": n,
            "initial_state": x[:4].tolist(), "projection": x[12:].tolist(),
            "rate": x[6].item(), "mass_ratio": x[7].item(), "end_fractions": x[8:10].tolist(),
            "ideal_coefficients": point.tolist(), "angular_velocity": slope.tolist(),
        },
        "diagnostics": {
            "prefix_rms_coordinate_px": float(np.sqrt(np.mean((rigid[:n][mask, 1:] - obs[:, 1:])**2))),
            "start_costs": [float(r.cost) for r in fits],
            "converged": bool(fit.success),
            "undamped_relative_energy_span": float(np.ptp(free_energy) / max(1e-12, free_energy[0])),
            "damped_max_energy_step": float(np.max(np.diff(damped_energy))),
            "damped_energy_drop": float(damped_energy[0] - damped_energy[-1]),
            "half_step_max_tip_px": float(np.max(np.linalg.norm(half[:, 2] - rigid[:, 2], axis=1))),
        },
    }
