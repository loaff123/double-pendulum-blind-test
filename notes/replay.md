# Three ways to reproduce the experiment

[Open the demo](https://loaff123.github.io/double-pendulum-blind-test/). The initially paused frame is one second into the visible half. All frame indices start at zero. Playback follows video timestamps and can skip displayed frames at screen refresh speed. Pause and step to see individual samples.

| Scenario | Actions | Expected evidence |
|---|---|---|
| Normal | Select **Play** and watch the cut. Select **Reveal footage**. Step back one frame, then forward. | The future goes dark while the simulation continues. The first sustained miss is 394. The tip gap rises from 22.2 to 33.8 px across that step. The reference tip is the white ring. |
| Edge | Reveal, open **Method & results** and inspect 10%. Then set −5°, switch to 中文, and reset. | The rigid model has a lower bound of 1.99 s. The dashed simulation changes and survives switching language. The headline stays 1.28 s. Reset restores the original pose, playback speed and hidden result in the selected language. |
| Failure | Run `python -m pytest -q tests/test_tracking.py tests/test_validate.py` and inspect `validation.occluded_artificial` in [score.json](../results/score.json). | A partial obstruction hides enough of the tip to lose three of six labelled centers. Frames 96, 256 and 368 are flagged missing. The injected test is separate from the original score. |

**A counterexample.** In the same clip the first isolated 5% crossing is already at frame 274. Counting a single outlier as a failure would give only 0.28 s. The sustained rule waits for a full 0.10 s over threshold, then backdates to onset. The separate [near-stationary synthetic case](synthetic.md#counterexample) illustrates the opposite problem. A long score can reward a trivial stationary predictor.

## Silent demo storyboard · 45 seconds

| Time | Action | On-screen words |
|---|---|---|
| 00–05 | Start with the wooden arms and their matching model side by side. | How far ahead can you predict the swing? |
| 05–13 | Set 0.25×, press Play from 1.00 s and let the video disappear at the midpoint. | Two seconds observed. No further corrections. |
| 13–18 | Reveal. Hold on the separated tips at frame 394. | First sustained miss after 1.28 s |
| 18–25 | Step back to 393, forward to 394, then through 406. | 29.9 px limit · 0.10 s to confirm |
| 25–31 | Open the model comparison and point to the 5% column. | Damped arms 1.28 s · Ideal masses 0.22 s |
| 31–38 | Move the upper starting angle to −5°. Scrub. Follow the dashed path. | New simulation. Same locked score. |
| 38–45 | Toggle 中文, show the unchanged number, then reset. | One real clip · 12 separate simulations |

## CV bullet

- Built a reproducible double-pendulum forecasting pipeline and bilingual interactive replay, measuring 1.28 s to the first sustained 5% tip error on held-out footage versus 0.22 s for an ideal point-mass baseline, and verified identical predictions with all future frames blacked out.
