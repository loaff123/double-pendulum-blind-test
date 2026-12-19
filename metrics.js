// Cached results only. No exploratory state enters this panel.
function renderMetrics(container, D, zh, revealed) {
  container.classList.add("metrics");
  const t = (en, cn) => zh ? cn : en;
  const seconds = t("s", "秒");
  const limit = .05 * D.length;
  const method = t(
    "Only the first two seconds set the model’s starting motion, damping and camera projection. The next two seconds play out without corrections. Replacing the hidden frames with black produced an identical forecast.",
    "仅用前两秒的画面估计初始运动、阻尼和相机投影。随后两秒不再修正。把隐藏画面换成黑帧后，预测结果完全相同。"
  );
  const rule = t(
    `A miss starts when the tip stays more than ${limit.toFixed(1)} px from the Tracker reference for 0.10 s. That limit is 5% of the two arms’ combined length in the image. A tracking gap breaks the count.`,
    `当末端与 Tracker 参考位置的偏差持续 0.10 秒超过 ${limit.toFixed(1)} 像素时，从偏差首次超限的那一帧开始计为失准。阈值为两臂在画面中总长的 5%。观测缺失时重新计时。`
  );
  if (!revealed) {
    container.innerHTML = `<div class="m-pair"><p>${method}</p><p>${rule}</p></div>
      <p class="m-hint">${t("Reveal the footage to compare all four models and inspect their errors.",
                              "揭晓画面后可比较四种模型并查看误差。")}</p>`;
    return;
  }

  const models = {
    rigid: t("Damped rigid arms", "阻尼刚体"),
    ideal: t("Ideal point masses", "理想质点"),
    velocity: t("Constant angular velocity", "恒定角速度"),
    frozen: t("Frozen pose", "静止姿态")
  };
  const displayTime = s => s.seconds == null ? "—" :
    `${s.miss == null ? "≥" : ""}${s.seconds.toFixed(2)}`;
  const rows = Object.keys(models).map(model =>
    `<tr><th scope="row">${models[model]}</th>${[2, 5, 10].map(p =>
      `<td>${displayTime(D.scores[model][p])}</td>`).join("")}</tr>`).join("");

  // HTML axis labels keep the text legible when the SVG scales on narrow screens.
  const legend = (kind, label) =>
    `<span><i class="m-${kind}" aria-hidden="true"></i>${label}</span>`;
  function plot(title, legends, ticks, max, series, caption, extra = () => "", marker = "") {
    const x = time => 480 * time / ticks.at(-1);
    const y = value => 160 * (1 - value / max);
    const point = ([time, value]) => `${x(time).toFixed(2)},${y(value).toFixed(2)}`;
    const curves = series.map(([key, data]) => {
      let drawing = false;
      const path = data.map(pair => {
        if (!Number.isFinite(pair[1])) { drawing = false; return ""; }
        const command = drawing ? "L" : "M";
        drawing = true;
        return command + point(pair);
      }).join("");
      return `<path class="m-${key}" d="${path}"/>`;
    }).join("");
    return `<figure>
      <figcaption>${title}</figcaption>
      <div class="m-key">${legends}</div>
      <div class="m-plot">
        ${[0, .5, 1].map(f => `<span class="m-y" style="bottom:${100*f}%">${max*f}</span>`).join("")}
        <svg role="img" aria-label="${title}" viewBox="0 0 480 160" preserveAspectRatio="none">
          ${extra(x, y, point)}${curves}${marker}
        </svg>
        ${ticks.map(v => `<span class="m-x" style="left:${100*v/ticks.at(-1)}%">${v}${seconds}</span>`).join("")}
      </div>
      <p>${caption}</p>
    </figure>`;
  }

  const elapsed = D.times.slice(D.cut).map(v => v - D.times[D.cut]);
  const actual = elapsed.map((v, j) => [v, D.tip_px[D.cut+j]]);
  const range = elapsed.map((v, j) => {
    const i = D.cut + j, ref = D.reference[i]?.[2];
    if (!ref) return null;
    const offsets = D.samples.map(sample =>
      Math.hypot(sample[i][2][0] - ref[0], sample[i][2][1] - ref[1]));
    return [v, Math.min(...offsets), Math.max(...offsets)];
  });
  const miss = D.scores.rigid[5];
  const axis = [0, .5, 1, 1.5, 2];
  const tipMax = Math.ceil(Math.max(limit, ...actual.map(p => p[1]),
    ...range.map(p => p?.[2] || 0)) / 20) * 20;
  const tip = plot(t("Tip error · px", "末端误差 · 像素"),
    legend("rigid", t("Forecast", "预测")) + legend("band", t("Sensitivity", "敏感性范围"))
      + legend("limit", t("5% limit", "5% 阈值")) + legend("dot", t("First miss", "首次失准")),
    axis, tipMax, [["rigid", actual]],
    t(`The band spans ${D.samples.length} fits with slightly different starting states and parameters. It shows sensitivity, without assigning probabilities.`,
      `色带表示 ${D.samples.length} 组略有不同的初始状态和参数带来的误差范围，只反映敏感性，不代表概率。`),
    (x, y, point) => {
      // Split the envelope at unscored gaps, just like the line.
      const spans = [];
      for (const row of range) {
        if (!row) { spans.push([]); continue; }
        if (!spans.length) spans.push([]);
        spans.at(-1).push(row);
      }
      const bands = spans.filter(s => s.length).map(s => {
        const bounds = [...s.map(([v, lo]) => [v, lo]), ...s.reverse().map(([v,, hi]) => [v, hi])];
        return `<polygon class="m-band" points="${bounds.map(point).join(" ")}"/>`;
      }).join("");
      return `${bands}<path class="m-limit" d="M0 ${y(limit)}H480"/>`;
    }, miss.miss == null ? "" :
      `<circle cx="${480*miss.seconds/axis.at(-1)}" cy="${160*(1-D.tip_px[miss.miss]/tipMax)}" r="6"/>`);

  const angles = [0, 1].map(k => elapsed.map((v,j) => [v, D.angles_deg[D.cut+j]?.[k]]));
  const angleMax = Math.max(10, Math.ceil(Math.max(...angles.flat().map(p => p[1] || 0)) / 10) * 10);
  const angle = plot(t("Angle error · degrees", "角度误差 · 度"),
    legend("rigid", t("Upper arm", "上臂")) + legend("ideal", t("Lower arm", "下臂")),
    axis, angleMax, [["rigid", angles[0]], ["ideal", angles[1]]],
    t("Both arms use the shortest turn between forecast and reference. For example, 179° and −179° differ by 2°.",
      "两臂均按预测角度与参考角度之间的最小夹角计分。例如，179° 和 −179° 只差 2°。"));

  const ok = D.flags.filter(f => f === "ok").length;
  const coverage = [...D.flags.map(f => f === "ok" ? "1" : "0").join("").matchAll(/1+/g)]
    .map(run => `<rect x="${run.index}" width="${run[0].length}" height="12"/>`).join("");
  const clear = D.validation.clear, masked = D.validation.occluded_artificial;
  const scoreText = t(`${ok} of ${D.flags.length} frames tracked`, `成功跟踪 ${ok}/${D.flags.length} 帧`);
  const syn = D.synthetic;
  const rates = Object.keys(models).map(model => [model,
    syn.horizons.map((v, i) => [v, 100*syn.rates[model][i]])]);
  const failures = Math.round(syn.rates.rigid.at(-1)*syn.trials.length);
  const rateChart = plot(t("Runs that missed by each horizon · %", "各时刻前已失准的比例 · %"),
    Object.entries(models).map(([model, name]) => legend(model, name)).join(""),
    [0, .6, 1.2, 1.8], 100, rates,
    t(`By ${syn.horizons.at(-1)} s, the damped model had a sustained 5% miss in ${failures} of ${syn.trials.length} trials. Overlapping lines indicate equal rates.`,
      `切分后 ${syn.horizons.at(-1)} 秒内，阻尼模型在 ${syn.trials.length} 次试验中有 ${failures} 次持续超出 5% 阈值。曲线重合代表失准比例相同。`));

  container.innerHTML = `<div class="m-pair">
      <div><h3>${t("Real footage · one held-out segment", "实拍视频 · 一段留出画面")}</h3>
        <p>${method}</p><p>${rule}</p></div>
      <div><h3>${t("Time to first miss · seconds", "首次失准时间 · 秒")}</h3>
        <table><thead><tr><th scope="col">${t("Model", "模型")}</th><th>2%</th><th>5%</th><th>10%</th></tr></thead>
          <tbody>${rows}</tbody></table>
        <p>${t("≥ marks a lower bound. The footage ended before a sustained miss.",
                 "≥ 表示下限。视频结束时仍未确认持续失准。")}</p></div>
    </div>
    <div class="m-pair"><div><h3>${t("After the cut", "切分后的误差")}</h3>${tip}</div>
      <div><h3>${t("Arm by arm", "分臂比较")}</h3>${angle}</div></div>
    <div class="m-pair"><div><h3>${scoreText}</h3>
        <svg class="m-strip" viewBox="0 0 ${D.flags.length} 12" preserveAspectRatio="none"
          role="img" aria-label="${scoreText}">${coverage}<path d="M${D.cut} 0v12"/></svg>
        <div class="m-labels"><span>0${seconds}</span><span>${t("Cut", "切分")} · 2${seconds}</span><span>4${seconds}</span></div>
      </div>
      <p>${t(`The image tracker found the tip in ${clear.observed}/${clear.total} clear checks and ${masked.observed}/${masked.total} checks with added obstructions. The original Tracker coordinates serve as a separate scoring reference. Both checks are approximate.`,
             `图像跟踪器在 ${clear.observed}/${clear.total} 张清晰画面和 ${masked.observed}/${masked.total} 张人工遮挡画面中找到了末端。评分另用原始 Tracker 坐标作参考。两种检验都有测量误差。`)}</p></div>
    <div class="m-pair"><div><h3>${t(`Synthetic trials · ${syn.trials.length} runs`, `独立模拟 · ${syn.trials.length} 次`)}</h3>
      <p>${t("The simulations vary arm lengths, starting motion, damping, noise and missing observations. They use the same physics as the fitted model, so their success rates cannot predict accuracy on new videos.",
             "模拟改变臂长、初始运动、阻尼、噪声和观测缺失情况。模拟使用与拟合模型相同的物理规律，成功率不能用来推断新视频的准确度。")}</p>
      <p>${t("In a separate near-stationary test, even the frozen pose avoided a miss at 2%. A long forecast time can simply mean the swing was small.",
             "在另一次接近静止的测试中，即使保持初始姿态不动，也没有持续超出 2% 阈值。预测时间长可能只是因为摆幅很小。")}</p>
    </div>${rateChart}</div>`;
}
