"""REG-026: patching the script's folders must isolate it; no default may be bound to the real goldens."""

import importlib.util
import inspect
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("approve_goldens_isolation", ROOT / "scripts" / "approve_goldens.py")
assert spec is not None
assert spec.loader is not None
goldens_script = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = goldens_script
spec.loader.exec_module(goldens_script)


@pytest.mark.tc("REG-026", "UT-RND-004")
@pytest.mark.parametrize("function", ["candidates", "review_page", "approve"])
def test_no_default_points_at_the_real_folders(function):
    real = {goldens_script.CANDIDATES, goldens_script.GOLDENS, goldens_script.APPROVALS}
    defaults = {p.default for p in inspect.signature(getattr(goldens_script, function)).parameters.values()}

    assert not defaults & real  # a default bound at import time ignores a test's monkeypatch


@pytest.mark.tc("REG-026", "UT-RND-004")
def test_patching_the_module_folders_keeps_an_approval_in_them(tmp_path, monkeypatch):
    real = {goldens_script.CANDIDATES, goldens_script.GOLDENS}
    for function in (goldens_script.candidates, goldens_script.approve):
        if {p.default for p in inspect.signature(function).parameters.values()} & real:
            pytest.fail("defaults still point at the real folders; not running main() against them")
    folder, goldens, approvals = tmp_path / "candidates", tmp_path / "goldens", tmp_path / "APPROVALS.md"
    folder.mkdir()
    Image.new("RGB", (4, 4)).save(folder / "fb-forest.png")
    (folder / "fb-forest.json").write_text(json.dumps({"name": "fb-forest", "score": 3.0}), encoding="utf-8")
    for name, value in (("CANDIDATES", folder), ("GOLDENS", goldens), ("APPROVALS", approvals)):
        monkeypatch.setattr(goldens_script, name, value)
    monkeypatch.setattr(goldens_script, "ROOT", tmp_path)

    assert goldens_script.main(["--approve", "--reason", "isolation check", "--by", "test"]) == 0
    assert (goldens / "fb-forest.png").is_file()
    assert "isolation check" in approvals.read_text(encoding="utf-8")
