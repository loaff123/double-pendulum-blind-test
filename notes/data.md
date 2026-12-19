# Source and observation window

The [ComPADRE record](https://www.compadre.org/Portal/items/detail.cfm?ID=15023) lists Andrzej Morawa and Karol Strama as rights holders under GNU GPLv3. See the [notice](../NOTICE.md) for changes and reuse. The standalone MP4 matches the video embedded in the supplied Tracker archive. The unmodified original is included for exact reproduction. To check a fresh download without replacing it, use the following.

```sh
mkdir -p work
curl -fLsS 'https://www.compadre.org/osp/document/ServeFile.cfm?ID=15023&DocID=5691&TrackerSet=1&type=.mp4' -o work/check.mp4
sha256sum work/check.mp4 data/original.mp4
```

The source is a 1,402-frame 1280 × 720 H.264 recording lasting 11.695 s. No audio, rotation correction or horizontal flip is needed. The camera faces the plane of the boards. The fixed screw is near the top, the short upper board points right on release and the longer lower board drops from the dark elbow. Dark round caps mark the elbow and free tip. A releasing hand, shadows, edge curvature and fast motion complicate the measurements. Raw x increases right, y down. The camera is fixed for the model, with a fitted roll, vertical scale, shear and radial term. There is no independent lens calibration.

The first four seconds give a view of the release and several substantial swings without searching across cut points for a favorable score. A thumbnail contact sheet used for source inspection included the boundary pose. The separate visual reviewer inspected held-out frames for scoring. The computational fit and calibration receive no images at or beyond 2 s. This is a process-level test of information flow, without a claim that the public source was inaccessible to a reviewer.

| Field | Recorded value |
|---|---|
| Selected interval | [0, 4) s, 480 decoded frames |
| Fit and calibration | [0, 2) s, frames 0–239 |
| Blind forecast | [2, 4) s, frames 240–479 |
| Presentation clock | 90,000 ticks/s, successive timestamp deltas of 750 or 751 ticks |
| First withheld and last included PTS | 2.002000 s and 3.995656 s |
| Exact repeated decoded images in the selected clip | 0, by SHA-256 of full BGR frames against all previous frames |
| Inferred cadence | About 120 fps, with actual PTS used for elapsed time |

The video clock is internally consistent. Hardware capture timing was not verified independently. Exact hashing does not rule out near-duplicates. The decoder rejects a non-monotonic timeline or a large nominal rate discrepancy. The score provides elapsed frames alongside seconds. The 2 ms wait between the nominal cut and first withheld sample is excluded from all four horizons.

[run.py](../run.py) starts separate decoder, forecaster and scorer processes. The prediction worker's directory contains just a memory-mapped BGR prefix and a JSON manifest of PTS ticks, clock units, cut index, first-frame clicks and seed. Its inputs do not include the Tracker data, annotations, suffix hash or the original movie. The worker imports project code from the same checkout. This is an explicit data interface, with no OS sandbox. Tracking runs forward. Estimation, smoothing choices, initialization and accepted perturbations depend only on prefix measurements.

Each prediction worker writes its own forecast, fitted parameters, inputs and code digests, followed by a checksum. In the second decode every hidden image is zeroed at full resolution after decompression and before splitting. The prefix and clock are unchanged. The run rejects a difference between the complete serialized predictions and also checks that the hidden images changed. The scorer opens the real references only after this check. [verify_result.py](../scripts/verify_result.py) independently hashes 240 black frames and recounts the two result tables with integer ticks.

The static site uses 40 local WebP sheets of 12 frames each at 960 × 540 for exact indexing. It does not re-estimate pixel coordinates from those images. The display uses original pixel units. Client-side concealment is for the replay only. All results and both halves are public.
