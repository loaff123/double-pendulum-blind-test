# Tracking the two wooden arms

The detector in [tracking.py](../pendulum/tracking.py) targets this camera and its two glossy, dark fasteners. Coordinates are in the original 1280 × 720 image with x increasing rightward and y downward. Mark the fixed bolt, the centre of the round front cap at the elbow, and the centre of the round front cap at the free end, in that order. Avoid the narrow highlights and the shadows cast by the fasteners.

The registered first frame uses (610, 98), (808, 136) and (790, 540) px. Later frames follow these steps.

1. Use a constant-velocity search centre for each moving cap, updated from accepted observations only. Increase the search radius after a gap. This step uses displacement per frame and assumes the original cadence. The decoder checks the frame clock separately.
2. Correlate a zero-mean disk, rim and glint template with local luminance. The radius is one tenth of the shorter clicked link. Keep up to four peaks for each cap, suppress adjacent duplicates, and require a bright reflection inside each dark disk.
3. Score pairs jointly by image contrast, distance from the predicted centres and departure from the two fixed link lengths. Reject any pair outside 80–120% of either clicked length. This tolerance allows for perspective and the curved edges visible in the wide-angle image. Preserve detected pixel locations for reprojection and scoring.
4. If no pair qualifies, flag the whole frame as missing and return NaNs. Never fill gaps. A later observation can recover the track. Neither tracking nor the initial calibration uses future frames.

On frames 0–239 all 240 poses were accepted, including the initial clicks. Measured link lengths ranged from 184.7 to 211.7 px and 346.6 to 425.5 px, with medians of 199.5 and 397.8 px. These are projected lengths. Lens distortion, blur and changing shadows limit physical interpretation. The detector assumes a stable camera, visible glints and brief gaps. A long occlusion or different lighting can prevent reacquisition. Treat automated detections as proxies.

## Reproduce the stress test

Run `python -m pytest -q tests/test_tracking.py` from the project root in the project environment.

An early detector mistook edges of artificial occluders for caps and lost the track. The current detector checks the reflection and narrows the motion gate. The regression test covers the tip for two frames every 30 frames, with a clipped 80 × 80 px patch at four luminances. All 16 masked samples are rejected and the 224 remaining poses match the unmasked run within 2 px. This checks recovery against the detector's own baseline. It does not establish accuracy against an independent observer.

Rendered fixtures additionally cover overlapping rods, a tip passing across the upper arm's line through the angle wrap at ±π, and recovery after a short occlusion. A separate adversarial assignment gives swapped identities much higher feature scores and tests that the rigid-length gate rejects them.
