"""Rebuild the real forecast in separate processes and verify black replay."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

from pendulum.io import read, sha, write

ROOT = Path(__file__).resolve().parent


def worker(module,*args,cwd=ROOT):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONPATH=str(ROOT))
    subprocess.run([sys.executable,"-m","pendulum."+module,*args],
                   cwd=cwd,check=True,env=env)


def match(a,b):
    if sha(a/"lock.json") != sha(b/"lock.json"):
        raise ValueError("Black replay changed the forecast")
    for directory in (a,b):
        if (directory/"lock.sha256").read_text().split()[0] != sha(directory/"lock.json"):
            raise ValueError("Stored hash mismatch")


def run():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clicks",type=Path,help="JSON array of three [x,y] coordinates")
    parser.add_argument("--seed",type=int)
    parser.add_argument("--resume",action="store_true",help="Reuse locks if code and inputs match")
    args = parser.parse_args()
    cfg = read("data/protocol.json")
    out = Path("results")
    if args.clicks or args.seed is not None:
        out = Path("work/custom")
        if args.clicks:
            cfg["clicks"] = read(args.clicks)
        if args.seed is not None:
            cfg["seed"] = args.seed
    out.mkdir(parents=True,exist_ok=True)
    write(out/"protocol.json",cfg)
    reports = []
    dirs = []
    for mode in ("real","black"):
        base = ROOT/"work"/mode
        prefix = base/"prefix"
        worker("decode",base,out/"protocol.json",*(["--black"] if mode=="black" else []))
        reports.append(read(base/"decode.json"))
        dirs.append(prefix)
        saved = read(prefix/"lock.json") if args.resume and (prefix/"lock.json").exists() else {}
        if not (saved and all(sha(prefix/k)==v for k,v in saved["input_hashes"].items())
                and all(sha(ROOT/"pendulum"/k)==v for k,v in saved["code_hashes"].items())):
            # Start fresh. No previous predictions or validation reports enter this worker.
            for file in ("lock.json","lock.sha256"):
                (prefix/file).unlink(missing_ok=True)
            worker("forecast",cwd=prefix)
    match(*dirs)
    assert reports[0]["withheld_sha256"] != reports[1]["withheld_sha256"]
    shutil.copyfile(dirs[0]/"lock.json",out/"lock.json")
    write(out/"audit.json",dict(original=reports[0],black=reports[1],identical=True,
                                 lock_sha256=sha(out/"lock.json"), replay_sha256=sha(dirs[1]/"lock.json")))
    print("Black replay identical.",flush=True)
    worker("judge",out)


if __name__ == "__main__":
    run()
