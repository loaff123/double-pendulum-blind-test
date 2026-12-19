# Double pendulum

**[Try the live blind forecast](https://loaff123.github.io/double-pendulum-blind-test/)** · [简体中文](#简体中文) · [45-second storyboard and scenarios](notes/replay.md)

How far ahead can you predict the swing? On one recording of two wooden arms, **1.28 seconds** elapsed before the damped model's first sustained miss. The ideal point-mass baseline lasted **0.22 seconds** under the same rule.

Select **Reveal footage** to jump to the first miss. The orange line overlays the locked prediction on the recording. The white ring marks the reference tip. Scrub or slow down to 0.25×, then change the starting angle. The dashed path is a separate simulation. The recorded score stays fixed.

[![Real wooden arms and a locked physics prediction at one second](screenshots/desktop.png)](https://loaff123.github.io/double-pendulum-blind-test/)

[Reveal on desktop](screenshots/reveal.png) · [Mobile](screenshots/mobile.png) · [中文模拟](screenshots/mobile-zh.png)

## What counts as a miss?

The [protocol](data/protocol.json) fixes the first four seconds of the MP4 and cuts at 2.00 s. The forecaster sees 240 frames. It predicts the next 240 without updates. A miss begins at the **first** sample of a continuous 0.10 s interval above 5% of the two projected link lengths combined. Each length is the median from valid training frames. A missing sample or a timestamp gap breaks the run. The same rule also applies at 2% and 10%.

| Time from first withheld frame | 2% | **5%** | 10% |
|---|---:|---:|---:|
| Damped rigid arms | 0.184 s | **1.285 s** | ≥1.993 s¹ |
| Ideal point masses | 0.150 s | 0.217 s | 0.292 s |
| Constant angular velocity | 0.025 s | 0.042 s | 0.067 s |
| Frozen pose | 0.000 s | 0.017 s | 0.033 s |

¹ No sustained 10% miss before the last sample. The observed duration is 1.993656 s, rounded down for the lower bound. All rows use the same cutoff, projected length and [external Tracker coordinates](data/tracker.csv). Tracker supplies a scoring proxy. The ideal model uses the fitted cutoff motion, scale, mass ratio and projection with point loads and zero damping. It has no separate fit.

**Trace the headline.** The limit is 0.05 × 597.303639 = 29.865182 px. The first isolated crossing at frame 274 subsides. Frame 393 has 22.20 px of error. Every sample from 394 through 406 exceeds the limit, spanning 0.1001 s. From the first hidden frame 240 to frame 394, the video clock advances from 180180 to 295795 ticks. The difference is 154 frames, or 115615 / 90000 = **1.284611… s**. The demo rounds directly to two decimals. [Recount all 24 scores](scripts/verify_result.py) from integer timestamps, locked paths, reference CSV and image observations using only the Python standard library.

## How the blind test works

1. **Measure.** A decoder uses presentation timestamps. A forward-only image tracker follows the two dark caps with template matching, motion continuity and rigid-length gates. The pivot comes from the first frame. All 480 native frames yielded observations. The clip has no exact duplicate frames. [Source audit](notes/data.md) · [Tracking](notes/tracking.md)
2. **Fit and lock.** A separate process receives the prefix and a small manifest. Three robust least-squares starts fit initial motion, inertia and torque combinations, damping and a simple lens projection. It writes [predictions, timestamps, configuration and hashes](results/lock.json) before scoring. Replacing all future pixels with black and rerunning with seed 9 produced a [byte-identical lock](results/audit.json). This tests the data path. The public files are accessible to reviewers.
3. **Score.** A third process reads the original experiment's Tracker coordinates after checking its moving reference frame and angle convention. Using our own image detections as the reference moved the 5% onset one frame earlier, to 393. An independent AI visual check covered 18 clear frames. Only three of six artificially obstructed tips were detected. Human ground truth and natural occlusion validation are missing. [Validation](notes/validation.md) · [Results](results/score.json)
4. **Stress-test.** The site plots circular angle errors, tip error, coverage and cumulative failures. Sixteen nearby fits show sensitivity. The envelope has no probability calibration. With damping disabled the relative energy span was 1.07 × 10⁻⁷. With damping the energy decreased at every sample. Halving the integration step changed the tip by at most 0.000019 px. [Equations and identifiability](notes/physics.md)

**Interpretation.** This is one held-out segment of one real recording. Other cuts of it are correlated. We assume planar motion, a fixed pivot, unit upper length and unit lower mass in model coordinates. Absolute masses, physical scale and individual material properties remain uncertain. Two fit parameters approach or reach their bounds. Several physical descriptions can give similar motion. Drift alone cannot establish chaos.

**Synthetic results are separate.** Across 12 held-out seeds, the rigid model had zero sustained 5% misses through 1.983 s. Geometry, start state, damping, observation noise and missing measurements varied. The generator shares the model's equations and uses joint coordinates. These runs cannot establish accuracy on new videos. In an extra near-stationary case even a frozen pose survived at 2%. [Trial design](notes/synthetic.md) · [All outcomes](results/synthetic.json)

## Reproduce and test

The static demo needs no installation. For research runs, use Python 3.12 with the pinned dependencies. The commands below start in the repository root. Allow about 1.4 GB for untracked frame arrays in addition to the environment. The included data permit an offline fit after installation.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
python scripts/verify_result.py --check-work
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pendulum.synthetic --fresh
python -m pytest -q
python build.py
```

To verify the shipped files without refitting, run `python scripts/verify_result.py`. To resume from matching checkpoints, use `python run.py --resume` and `python -m pendulum.synthetic`. Floating-point optimizers may differ across platforms. The replay compares two runs on the same installation.

For browser tests the script uses system Chromium if present. Otherwise run `python -m playwright install chromium` once. Local checks serve a temporary project subpath. The live checks require internet access.

```sh
python scripts/check_demo.py
python scripts/check_demo.py --live --links
python -m http.server 3000 --directory docs
```

The last command serves the demo at [localhost](http://localhost:3000/). Edit [site/](site/) and run `python build.py` to regenerate [docs/](docs/). The [Pages branch](https://github.com/loaff123/double-pendulum-blind-test/tree/gh-pages) contains just that directory's contents, with relative assets and no server code. [Build log and checks](PROGRESS.md)

### Change a real input

Open **Method & results → Mark the first frame**, mark the pivot, elbow and free tip, then save `clicks.json` to the repository root. Run `python run.py --clicks clicks.json`. To reproduce the mobile click check exactly, use the example below.

```sh
mkdir -p work
printf '%s\n' '[[609,96],[805,135],[789,540]]' > work/mobile.json
python run.py --clicks work/mobile.json --seed 22
```

This writes `work/custom/` and refreshes temporary worker files. It leaves `results/` and the site untouched. Our test changed the tip path by up to 1.85 px and kept the same 5% onset. The browser angle slider independently integrates the equations in JavaScript from the original release. Space plays or pauses, ←/→ step, F reveals or hides and R resets. The language switch preserves the current experiment.

## Data and reuse

Andrzej Morawa and Karol Strama, [Double Pendulum Tracker Experiment](https://www.compadre.org/Portal/items/detail.cfm?ID=15023), ComPADRE, version 1.0 (2019), GPLv3. This project adds image tracking, physics fitting, the blind evaluation, sensitivity checks, plots and a bilingual replay. It includes the original MP4, a compact Tracker export and resized WebP frame sheets. [Credits and changes](NOTICE.md) · [GPLv3](LICENSE) · [Inter font license](site/fonts/OFL.txt)

## 简体中文

**[打开双摆盲测](https://loaff123.github.io/double-pendulum-blind-test/)**，在右上角切换为中文。模型只看前两秒的实拍画面。点击“揭晓录像”，就能看到锁定预测与真实木臂的叠加画面，并跳到首次持续失准的位置。可逐帧查看、减速或改变上臂初始角度。虚线表示单独运行的模拟，原始成绩保持不变。

**实拍结果。** 在这段四秒录像中，阻尼刚体模型维持了 **1.28 秒**，理想质点模型约 0.22 秒，恒定角速度约 0.04 秒，静止姿态约 0.02 秒。失准指末端误差连续 0.10 秒超过两臂投影长度之和的 5%，从超限区间的第一帧计时。第 240 帧开始留出，第 394 帧开始超限，第 406 帧确认，共相隔 154 帧。按视频时间戳计算为 1.284611 秒。采用 2% 阈值时为 0.184 秒，10% 阈值下直到片段结束仍未持续失准，至少为 1.99 秒。缺失帧不计分，并中断连续计时。

**独立核验。** 解码、预测和评分分进程完成。拟合只接收前半段像素、时间戳和少量预设信息。将后半段换成黑帧再运行，两份预测文件逐字节一致。评分使用核对过坐标约定的 Tracker 数据。改用本项目的图像跟踪结果，首次失准仅提前一帧。独立的 AI 目测标注覆盖 18 张清晰画面，另加的 6 张人工遮挡画面中只检测到 3 个末端。尚无独立人工真值和自然遮挡验证。

**适用范围。** 只有一段实拍留出数据，同一录像的多个切分彼此相关。12 次合成试验改变了几何、初态、阻尼、噪声及观测缺失情况。合成数据与拟合模型使用同一类方程，不能据此推断新录像的成绩。16 组邻近拟合给出敏感性范围，没有校准为概率区间。单段录像不能唯一确定绝对质量和物理尺度，预测偏离也不能证明混沌。

**复现与修改。** 按上方 [Reproduce and test](#reproduce-and-test) 安装 Python 3.12 环境并执行相同命令。仅复核结果可运行 `python scripts/verify_result.py`。在“方法与结果”里点击“标记第一帧”，依次选择固定支点、中间关节和自由末端。下载后运行 `python run.py --clicks clicks.json`，自定义结果保存在 `work/custom/`。空格播放或暂停，左右键逐帧查看，F 揭晓或隐藏，R 重置。

**来源与许可。** 视频及 Tracker 数据来自 Andrzej Morawa 和 Karol Strama 的 [ComPADRE 双摆实验](https://www.compadre.org/Portal/items/detail.cfm?ID=15023)，采用 [GPLv3](LICENSE)。本项目保留原视频，导出坐标并制作缩放帧图，新增跟踪、物理拟合、盲测评分、图表和双语交互界面。详见[修改说明](NOTICE.md)以及[演示分镜和三种复现场景](notes/replay.md)。
