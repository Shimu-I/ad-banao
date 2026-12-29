"""Compare a drawn picture with its approved golden (UT-RND-004, UT-RND-005; P1-19)."""

import json
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[3]
GOLDENS = ROOT / "backend" / "tests" / "goldens" / "render"
CANDIDATES = ROOT / "reports" / "goldens"
LIMIT = 1.5  # mean absolute difference, 0..255 per channel
DIFF_GAIN = 8  # the diff picture is brightened so small changes are visible


def mean_difference(first: Image.Image, second: Image.Image) -> float:
    """Mean absolute difference over every pixel and channel (0 = identical, 255 = opposite).

    Args:
        first: One picture.
        second: The other, the same size.

    Returns:
        The mean difference.
    """
    stat = ImageStat.Stat(ImageChops.difference(first.convert("RGB"), second.convert("RGB")))
    return sum(stat.mean) / len(stat.mean)


def _keep_candidate(name: str, picture: Image.Image, golden: Image.Image | None, score: float | None) -> None:
    CANDIDATES.mkdir(parents=True, exist_ok=True)
    picture.save(CANDIDATES / f"{name}.png")
    if golden is not None and golden.size == picture.size:
        diff = ImageChops.difference(golden.convert("RGB"), picture.convert("RGB"))
        diff.point(lambda value: min(255, value * DIFF_GAIN)).save(CANDIDATES / f"{name}-diff.png")
    (CANDIDATES / f"{name}.json").write_text(json.dumps({"name": name, "score": score}), encoding="utf-8")


def assert_matches_golden(name: str, picture: Image.Image) -> None:
    """Fail when the picture is new or differs from its golden, and keep it as a candidate for the review.

    Args:
        name: The golden's file name without its ending.
        picture: What was drawn now.
    """
    picture = picture.convert("RGB")
    golden_path = GOLDENS / f"{name}.png"
    if not golden_path.is_file():
        _keep_candidate(name, picture, None, None)
        pytest.fail(f"no golden for {name}: review reports/goldens/ (make goldens-review), then make goldens-approve")
    golden = Image.open(golden_path).convert("RGB")

    score = mean_difference(golden, picture) if golden.size == picture.size else float("inf")

    if score >= LIMIT:
        _keep_candidate(name, picture, golden, score)
    assert golden.size == picture.size, f"{name}: {picture.size} drawn, golden is {golden.size}"
    assert score < LIMIT, f"{name}: differs from its golden by {score:.2f} (limit {LIMIT}); see reports/goldens/"
