"""Build a static, file:// compatible Pages site from the locked experiment."""
import argparse
import json
import re
from pathlib import Path
import shutil

import av
import cv2
import numpy as np

from pendulum.io import read, sha


def sheets(dest, times):
    # 4 cols × 3 rows per sheet. A native MP4 seek can land on a nearby frame.
    pix = np.zeros((3*540,4*960,3), dtype=np.uint8)
    folder = dest/"frames"
    folder.mkdir(exist_ok=True)
    with av.open("data/original.mp4") as video:
        for i, (t, frame) in enumerate(zip(times,video.decode(video=0))):
            if abs(frame.time-t) > 1e-7:
                raise ValueError("Changed frame timing")
            x, y = (i%4)*960, (i%12//4)*540
            pix[y:y+540,x:x+960] = cv2.resize(frame.to_ndarray(format="bgr24"),
                                              (960,540),interpolation=cv2.INTER_AREA)
            if i%12==11:
                if not cv2.imwrite(str(folder/f"{i//12}.webp"),pix,[cv2.IMWRITE_WEBP_QUALITY,81]):
                    raise RuntimeError("Failed to write frame sheet")
    assert i+1 == len(times) and len(times)%12 == 0


def build(dest, skip_frames=False):
    lock = read("results/lock.json")
    s = read("results/score.json")
    audit = read("results/audit.json")
    if sha("results/lock.json") != s["lock_sha256"] or s["lock_sha256"] != audit["replay_sha256"]:
        raise ValueError("Score must refer to the replayed forecast")
    if sha("data/original.mp4") != audit["original"]["source"]:
        raise ValueError("Wrong source MP4")
    dest.mkdir(parents=True,exist_ok=True)
    for item in Path("site").glob("*"):
        if item.is_file() and item.suffix in {".css",".svg"}:
            shutil.copyfile(item,dest/item.name)
    shutil.copytree("site/fonts",dest/"fonts",dirs_exist_ok=True)
    shutil.copyfile("LICENSE",dest/"GPL-3.txt")
    (dest/".nojekyll").write_text("")
    if not skip_frames:
        sheets(dest,lock["times"])
    data = {k:lock[k] for k in ("times","parameters","rigid","length","diagnostics")}
    data.update({k:s[k] for k in ("scores","validation","tip_px","angles_deg","flags","reference")})
    data.update(cut=lock["manifest"]["cut"],lockHash=s["lock_sha256"],
                synthetic=read("results/synthetic.json"),samples=np.round(lock["samples"],3).tolist())
    # Deliver the small runtime and its recorded inputs atomically. A transient
    # failure on any one of four separate script requests could strand the UI.
    markup = Path("site/index.html").read_text(encoding="utf8")
    tags = re.compile(r'  <script defer src="\./([a-z]+\.js)"></script>\n')
    scripts = []
    for name in tags.findall(markup):
        if name == "data.js":
            src = "window.EXPERIMENT="+json.dumps(data, separators=(",",":"))+";"
        else:
            src = (Path("site")/name).read_text(encoding="utf8")
        scripts.append("<script>\n"+src.replace("</", "<\\/")+"\n</script>")
    if len(scripts) != 4:
        raise ValueError("Expected data, physics, charts and application scripts")
    html = tags.sub("",markup).replace("</body>", "\n".join(scripts)+"\n</body>")
    (dest/"index.html").write_text(html,encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-frames",action="store_true",help="Keep existing WebP sheets")
    parser.add_argument("--dest",type=Path,default=Path("docs"))
    opts = parser.parse_args()
    build(opts.dest,opts.skip_frames)
