import pytest

from pendulum.io import sha
from run import match


def test_tamper(tmp_path):
    a,b = tmp_path/"a", tmp_path/"b"
    for d in a,b:
        d.mkdir()
        (d/"lock.json").write_text("{}")
        (d/"lock.sha256").write_text(sha(d/"lock.json"))
    match(a,b)
    (b/"lock.json").write_text("{ }")
    with pytest.raises(ValueError):
        match(a,b)
