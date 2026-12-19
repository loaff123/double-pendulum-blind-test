# Checking the image positions

This clip comes with its own independent position series. Both that series and this project's visual spot checks are **proxies**. Perspective, the depth of each shaft and motion blur make the choice of pixel center ambiguous. There is no surveyed position or second camera.

## Which angle does Tracker mean?

The [ComPADRE record](https://www.compadre.org/Portal/items/detail.cfm?ID=15023) credits Andrzej Morawa and Karol Strama and lists GPLv3 for the experiment. The Tracker file uses a moving reference named `masa A` and rotated axes (−90°). Its plotted polar coordinate is easy to mistake for an angle at the hinge. We read the stored **image coordinates** instead. The fixed origin supplies the pivot. The two PointMass tracks `masa A` and `masa B` mark the elbow and tip.

The embedded MP4 has the same SHA-256 digest as the standalone source. The Tracker clip starts at frame 0 with stride 1. Both tracks list every frame from 0 to 479 as a key frame. The export keeps those frame numbers, rounds positions to six decimal places and discards the rest. It supplies no scale, mass, fitted parameter, timing correction or click to the forecast. The scoring code works in the original 1280 × 720 pixels with x to the right and y down.

Form the two vectors elbow − pivot and tip − elbow. For each vector compute `atan2(dx, dy)`, measured from vertical down toward image right. At release the short arm points almost right (+80.42°), while the long one points just left of down (−3.26°). At frame 40 the signs reverse (−60.64°, +21.21°). The extractor and tests check both poses. Subtraction of these two absolute orientations followed by circular wrapping would give a relative link rotation. Each reported angle error instead compares the corresponding absolute link angles, wrapped through the ±180° seam.

The small [CSV](../data/tracker.csv) is included. To regenerate it from the original archive, run these commands at the repository root in the project environment.

```sh
mkdir -p work
curl -fLsS 'https://www.compadre.org/osp/document/ServeFile.cfm?ID=15023&DocID=5060&TrackerSet=1' -o work/source.trz
python -m pendulum.validate work/source.trz
python -m pytest -q tests/test_validate.py
```

The extractor checks the TRZ digest `625fc0f3fc863b9ec0aa02dc8dfc629c3d5a72b0ed638bb99ab41427c40ae9c2` before parsing. The expected CSV digest is `565361d5b29943e6eae8b1b620e2fe6448e265a640671426497e8799eefa719f`.

## Independent visual spot checks

An AI reviewer separate from the tracking and model work read front-cap centers from gridded crops of 18 source frames. The [labels](../data/annotations.json) were recorded before reading either coordinate series. Comparison against Tracker exposed one crop-to-image arithmetic error in the frame 120 elbow. Rechecking the original crop gave x = 481 (380 px crop origin + 101 px offset), correcting the initial 451. There was no smoothing or shifting of the labels. These observations carry several pixels of uncertainty. The selected frames cover both directions of travel, turnarounds, low contrast and blur. This is a small convenience sample from a single experiment.

On those frames, median separations between the supplied Tracker series and the visual labels are 7.78 px for the pivot, 4.77 px for the elbow and 5.61 px for the tip. The largest tip separation is 10.25 px. A 2% tolerance for a roughly 600 px apparatus is only about 12 px, so small differences in which part of a cap is marked can affect a strict score.

## Controlled occlusion

No convincing fully hidden marker appeared in the reviewed source frames. In a separate replay of the MP4 a stationary gray strip 18 px wide by 64 px tall covers part of the tip for three frames at each of six selected poses. Each strip is centered once using the original visual label. Only the middle frame of each event has a label. The tracker receives the modified images and the same first-frame clicks, without the mask locations. The duplicate annotation rows marked `occluded` refer to these controlled tests. They are paired with their clear originals and do not add new independent observations. The altered pixels never enter the fit or the forecast score.

`validate` reports counts and median and maximum Euclidean distances in pivot, elbow, tip order. Angular medians follow upper, lower link order. Only finite observations marked `ok` contribute. A missing observation lowers coverage and an empty group has null errors.

### Results on the frozen run

| Comparison | Observed / labeled | Median tip distance | Maximum tip distance |
| --- | ---: | ---: | ---: |
| Image tracker vs visual checks on original frames | 18 / 18 | 2.24 px | 8.54 px |
| Image tracker vs visual checks with artificial occlusion | 3 / 6 | 11.18 px | 21.02 px |
| Image tracker vs supplied Tracker series | 480 / 480 | 4.19 px | 20.28 px |

The three partial masks missed by the detector are at frames 96, 256 and 368. This illustrates why a small error among surviving observations would give an incomplete picture on its own. Even some detections that pass the tracker’s checks are inaccurate under obstruction.

On the held-out interval, switching from the supplied Tracker series to the image tracker as reference puts the 5% miss at frame 393 instead of 394, one sample earlier. At 2% it moves from 262 to 259. Both references remain below the sustained-failure criterion at 10% through the last frame. These are correlated measurements of the same motion. See the [score file](../results/score.json) for the per-reference outcomes and validation counts.
