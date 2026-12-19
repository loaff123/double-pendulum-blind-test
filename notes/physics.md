# How the forecast works

The simulator uses [model.py](../pendulum/model.py). It receives measured pixel coordinates and flags through the last visible frame. The future presentation timestamps say when to render. They supply no future positions. Every trajectory runs open loop.

## A rod and a concentrated load on each link

Let each link have total mass `mᵢ`, length `Lᵢ` and fraction `fᵢ` of that mass concentrated at its far end. The remainder is a uniform slender rod. Its combined centre of mass lies `cᵢ = Lᵢ(1+fᵢ)/2` from the hinge. Its hinge inertia is `Jᵢ = mᵢ Lᵢ²(1+2fᵢ)/3` and its centre-of-mass inertia is `Jᵢ − mᵢ cᵢ²`. Gravity points down. Angles `a,b` are **absolute** radians from down toward screen right. Rates `u,v` are radians per second.

Divide the equations by the coupling `C = m₂ L₁ c₂`. This gives the six coefficients stored in the forecast.

| Symbol | Definition |
|---|---|
| A | (J₁ + m₂ L₁²) / C |
| B | J₂ / C |
| G | g (m₁ c₁ + m₂ L₁) / C |
| H | g / L₁ |
| D | upper viscous coefficient / C |
| E | elbow viscous coefficient / C |

With `c = cos(a−b)` and `s = sin(a−b)`, solve this two-by-two system at each Runge–Kutta stage.

```text
[ A  c ] [ du/dt ]   [ −s v² − G sin(a) − D u − E (u−v) ]
[ c  B ] [ dv/dt ] = [  s u² − H sin(b)       + E (u−v) ]
```

The elbow damper acts on relative rotation. The normalized energy is `½Au² + ½Bv² + c uv + G(1−cos a) + H(1−cos b)`. Its derivative is `−Du² − E(u−v)²`.

## What the pixels constrain

Set the upper physical length and lower mass to one in model units. Fit the length ratio and effective rate `g/L₁` in inverse seconds squared. In a fixed pinhole view without distortion the two pixel lengths would share a scale. Here, rotate each direction by a common roll, sum the pixel vectors to each joint, apply horizontal shear and vertical scaling, then apply a radial factor `1 + k r²`. Distance `r` is in total link lengths from a point 0.45 total lengths below the pivot. A translation keeps the observed pivot fixed. This assumed projection absorbs some distortion seen in the prefix. Residual perspective, rolling shutter and marker offsets can still bias angles and timing.

The time series mainly constrains **ratios of moments and torques**. Multiplying masses, inertias and damping by the same constant leaves the motion unchanged. Physical metres would require an external scale or a gravitational and camera model one trusts. The data alone cannot separate gravity from physical length, recover absolute masses or assign the observed losses uniquely to specific hardware. The rod masses and end fractions are a bounded parameterization of those moments. On the locked fit, the first end fraction reaches its 0.90 bound and the radial term approaches its −0.45 bound. Those are warnings against interpreting them as measurements of the wood or lens.

A concrete ambiguity from [the tests](../tests/test_model.py) uses `g/L₁ = 55` and `D = E = 0.1`.

| Case | Pixel lengths | m₁/m₂ | f₁ | f₂ |
|---|---|---|---|---|
| A | 180, 360 | 0.8 | 0.25 | 0.60 |
| B | 180, 371.25 | 379/512 | 82/379 | 0.50 |

Both give `(A,B,G,H) = (0.875, 11/6, 51.5625, 55)`. With a shared starting state their angles agree. Under an undistorted projection their tips remain 11.25 px apart, only 2.08% of the first span. A 5% success criterion would accept both throughout. Precise independent length measurements could distinguish them.

## Prefix fit and baselines

Only valid prefix detections enter the fit. The pivot is the median of those pins. The first pose and a local quadratic slope initialize the state. SciPy bounded least squares minimizes soft-L1 losses on elbow and tip x/y residuals with weak parameter penalties. The final transition scale is 0.9% of the sum of median projected lengths, at least 1 pixel. The starts use rates 40, 63 and 88, distinct mass ratios and end fractions. Each first fits a shorter arc, then the whole prefix. Select the lowest full-prefix objective. All three costs are in [the lock](../results/lock.json).

- **Frozen pose** repeats the final valid pose.
- **Constant angular velocity** unwraps both angles separately, fits slopes over the last 50 ms with at least three observations, and holds the final projected lengths.
- **Ideal point masses** set both end fractions to one and both dampers to zero. This baseline shares the fitted scale, projection, mass ratio and state at the last valid observation. It tests a change in dynamics without a separate optimization.
- **Damped rods** continue the single fitted initial-value solution.

Each baseline forecasts the same hidden timestamps. Gaps before the cut are omitted from fitting. For display the baseline arrays fill invalid **prefix** rows with the fitted path. The flags remain authoritative for coverage.

For sensitivity, draw 16 seeded joint perturbations of the initial state, physical combinations and camera parameters, scaled along the fitted Jacobian's singular directions. Clip to fit bounds and halve the perturbation until its prefix coordinate RMS is at most 1.2 times the fitted RMS plus 0.75 px. Discard any that fail after 14 tries. Each accepted sample runs freely from the start. This tests local sensitivity. Neither the noise scale nor the ensemble is probabilistically calibrated. Forecast divergence alone cannot establish chaos.

## Numerical checks

The integrator takes equal RK4 substeps between actual presentation timestamps, each at most 1/480 s in the final solution. The following values come from `diagnostics` in the default lock. A changed input produces new diagnostics.

| Check | Result |
|---|---:|
| Prefix RMS per moving-joint coordinate | 7.03 px |
| Undamped energy span / initial energy | 1.07 × 10⁻⁷ |
| Damped normalized energy drop | 69.93 s⁻² |
| Largest single damped energy change | −0.000167 s⁻² |
| Maximum tip displacement after halving the step cap | 0.000019 px |

Run `OPENBLAS_NUM_THREADS=1 python -m pytest -q tests/test_model.py` in the project environment. The suite also compares dimensional point-mass dynamics integrated with SciPy DOP853, checks dissipated work at each pivot, tests crossing the angle branch cut, and verifies outlier recovery and exact same-seed replay with altered invalid rows.
