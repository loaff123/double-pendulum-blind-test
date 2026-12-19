# Credits and changes

This project is distributed under the [GNU General Public License version 3](LICENSE), without warranty.

[Andrzej Morawa and Karol Strama, *Double Pendulum Tracker Experiment*, version 1.0, ComPADRE, 2019](https://www.compadre.org/Portal/items/detail.cfm?ID=15023) is listed under GPLv3, including the supplemental video. The authors are the rights holders. No endorsement is implied.

* [Original MP4](data/original.mp4) is the unmodified [video download](https://www.compadre.org/osp/document/ServeFile.cfm?ID=15023&DocID=5691&TrackerSet=1&type=.mp4), SHA-256 `1c0b5b6a40d881411e09c50d3019c1860c74db7c955676b0f0f8efbb8f4a3cc9`.
* [Tracker export](data/tracker.csv) adapts the published TRZ. See [extraction, hashes and validation](notes/validation.md).
* Changes made for this project in 2026 include trimming and resampling the video for a frame-addressable web replay, exporting image coordinates, adding visual proxy annotations, independent tracking, a rigid-body model, sensitivity trials, forecasts, scoring, tests and an interactive interface. Source timestamps and original pixels remain available.
* The site uses a local Latin subset of Inter, from `@fontsource-variable/inter` 5.2.5, under the [SIL Open Font License 1.1](site/fonts/OFL.txt).
