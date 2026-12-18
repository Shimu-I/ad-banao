"""scripts/approve_goldens.py: goldens change only through a recorded approval with a reason (UT-RND-004; P1-19)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("approve_goldens", ROOT / "scripts" / "approve_goldens.py")
goldens_script = importlib.util.module_from_spec(spec)
sys.modules["approve_goldens"] = goldens_script  # dataclasses look the module up by name
spec.loader.exec_module(goldens_script)

CASE = "UT-RND-004"


def _candidate(folder: Path, name: str, score: float | None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (4, 4), (1, 2, 3)).save(folder / f"{name}.png")
    Image.new("RGB", (4, 4)).save(folder / f"{name}-diff.png")
    (folder / f"{name}.json").write_text(json.dumps({"name": name, "score": score}), encoding="utf-8")


@pytest.mark.tc(CASE)
def test_approval_copies_the_candidates_and_records_who_and_why(tmp_path):
    folder, goldens, log = tmp_path / "reports", tmp_path / "goldens", tmp_path / "APPROVALS.md"
    _candidate(folder, "fb-forest", 2.31)
    _candidate(folder, "ig-cream", None)
    found = goldens_script.candidates(folder)

    goldens_script.approve(found, "New | font\nweights", "Rina", folder=folder, goldens=goldens, approvals=log)

    assert sorted(p.name for p in goldens.iterdir()) == ["fb-forest.png", "ig-cream.png"]
    assert goldens_script.candidates(folder) == []  # approved candidates are gone
    row = log.read_text(encoding="utf-8").splitlines()[-1]
    assert "| Rina | fb-forest (2.31), ig-cream (new) | New / font weights |" in row


@pytest.mark.tc(CASE)
def test_approve_needs_candidates_and_a_reason(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "reports"
    monkeypatch.setattr(goldens_script, "CANDIDATES", folder)
    assert goldens_script.main(["--approve", "--reason", "x"]) == 1  # nothing to approve

    _candidate(folder, "fb-forest", 3.0)
    monkeypatch.setattr(goldens_script.candidates, "__defaults__", (folder,))
    assert goldens_script.main(["--approve"]) == 1  # no reason
    assert "Say why" in capsys.readouterr().out
    assert (folder / "fb-forest.png").is_file()  # nothing was approved


@pytest.mark.tc(CASE)
def test_review_page_shows_golden_candidate_and_diff(tmp_path):
    folder, goldens = tmp_path / "reports", tmp_path / "goldens"
    _candidate(folder, "fb-forest", 2.0)
    goldens.mkdir()
    Image.new("RGB", (4, 4)).save(goldens / "fb-forest.png")

    page = goldens_script.review_page(goldens_script.candidates(folder), folder, goldens)

    assert 'src="fb-forest.png"' in page
    assert 'src="fb-forest-diff.png"' in page
    assert (goldens / "fb-forest.png").as_uri() in page
    assert "2.00" in page
