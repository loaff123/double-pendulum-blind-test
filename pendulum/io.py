import hashlib
import json
from pathlib import Path

import numpy as np


def sha(path):
    with open(path, "rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def write(path, data):
    def encode(value):
        if isinstance(value, np.ndarray):
            return value.tolist()
        if isinstance(value, np.generic):
            return value.item()
        raise TypeError(type(value))

    dst = Path(path)
    tmp = dst.with_suffix(dst.suffix + ".part")
    tmp.write_text(json.dumps(data, default=encode, allow_nan=False, ensure_ascii=False,
                              sort_keys=True, separators=(",", ":"))+"\n", encoding="utf8")
    tmp.replace(dst)
