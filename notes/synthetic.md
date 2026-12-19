# Synthetic forecast check

Run from the project root in the pinned environment.

```sh
python -m pendulum.synthetic --fresh
python -m pytest -q tests/test_synthetic.py
```

The first command writes [the trial records](../results/synthetic.json). Omit
`--fresh` to resume interrupted work. Each worker receives only the timestamp
grid, a fixed fitting seed of 9, and pre-cut observations on standard input.
Each checkpoint in `work/synthetic/` contains these inputs, the predicted
coordinates from all four models and a digest. The scoring process reloads and
verifies the saved forecast before evaluating it. Cache keys include hashes of
the inputs, model source, benchmark source and dependency pins.

## Design

Twelve predetermined seeds, 615701 through 615712, rotate through three
conditions. Each trajectory lasts four seconds at 60 frames per second.
The training samples have indices 0–119. The first withheld sample has index
120 and time 2.00 s. Development tests use separate seeds.

| Condition | Gaussian localization noise per axis | Missing observations |
|---|---|---|
| Clear | 0.1–0.5 px | None |
| Interior gap | 0.7–1.8 px | 3–9 frames starting at index 24–79 |
| Gap at cutoff | 1.8–3 px | Indices 42–48 and the last 4–8 samples before cutoff |

Each seed draws an upper length of 160–220 px, a lower to upper length ratio of
1.5–2.25, a gravity to upper length ratio of 35–70 s⁻², an upper to lower
mass ratio of 0.4–0.8 and separate distal mass fractions and damping values.
The initial upper angle has magnitude 0.4–1.5 rad with either sign. The lower
angle lies in [−1, 1] rad and each angular speed in [−1.5, 1.5] rad/s.
The JSON file records the actual draws. See [model definitions](physics.md)
for the parameterization.

The ground truth comes from the same family of rigid links, integrated with
a maximum step of 1/1920 s. The simulation supplies exact projected joint
coordinates at every withheld time. The prefix adds noise at the elbow and
tip, keeps the pivot fixed and represents obstruction as missing joint
coordinates. This isolates the forecasting stage. Image detection, glare
and camera calibration need independent tests. Motion and sensor conditions
both differ between trials, so differences between groups cannot establish
a causal effect of obstruction. None of these trials increase the number
of independent real recordings.

## Reading a failure curve

All models use the same nominal cut, reference trajectories and 0.10 s
duration rule. The denominator is the true sum of projected link lengths.
The 5% curve at time *h* counts trials with confirmed miss **onsets** by *h*,
divided by 12. Confirmation may require later observations. The last plotted
horizon is 1.8 s, leaving at least 0.10 s to confirm a new miss before the last
sample. An absent miss contributes zero to this count. A lower bound does
not establish continued accuracy beyond the recording. The 2% and 10%
variants and held-out tip RMSE in pixels are available for every trial.
These empirical fractions describe this finite set of inputs.

## Counterexample

A separate thirteenth input, seed 904127, starts nearly vertical at angles
0.003 and −0.004 rad with zero angular velocities and no measurement noise.
It is excluded from every failure curve. A frozen pose can remain within
the tolerance when the motion itself is small. Check the nonzero tip RMSE
beside the elapsed time before interpreting the horizon as evidence for
the fitted physics.

## Recorded outcomes

| Forecast | 2% misses | 5% misses | 10% misses | Median tip RMSE |
|---|---:|---:|---:|---:|
| Damped rigid links | 0/12 | 0/12 | 0/12 | 0.60 px |
| Ideal point masses | 12/12 | 12/12 | 11/12 | 101.16 px |
| Constant angular velocity | 12/12 | 12/12 | 12/12 | 624.23 px |
| Frozen pose | 12/12 | 12/12 | 12/12 | 225.02 px |

The rigid model had no sustained 5% miss over the 119 elapsed frame
intervals (1.983 s) after the cut. It benefits from sharing the data
generator's dynamics. In the low-motion counterexample, the frozen pose
also survived all 119 intervals at all three thresholds while accumulating
0.156 px tip RMSE.

For an independent replay of a published case, run
`python -m pytest -q tests/test_synthetic.py -k replay`. This rebuilds
the first cutoff-gap trial from its seed. It checks each model at each
threshold by looking for seven consecutive exceedances. With a uniform
60 Hz clock, these span exactly six intervals or 0.10 s. This check
bypasses the timestamp-based scoring function.
