"""scripts/check_commit_msg.py: Conventional Commits with a task id in the subject (P1-01)."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("check_commit_msg", ROOT / "scripts" / "check_commit_msg.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.mark.tc("LINT-ALL-024")
@pytest.mark.parametrize(
    "subject",
    [
        "fix(ai): default Groq model to gpt-oss-120b (P0-01)",
        "feat: add the PR template (P1-01)",
        "refactor(api/v1)!: split the ads router (P2-03)",
        "chore(deps): pin ruff (P1-02, P1-08)",
        "ci: check commit messages (P1-01) (#140)",
        "test(ads): cover 409 on export (P10-12)",
    ],
)
def test_valid_subjects_pass(subject):
    assert checker.check_subject(subject) == []


@pytest.mark.tc("LINT-ALL-024")
@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        ("Block rude words in names (#139)", "must start with 'type: '"),
        ("fix(ai): default Groq model", "task id in brackets"),
        ("fix(ai): default Groq model (#139)", "task id in brackets"),
        ("feature(ai): default Groq model (P0-01)", "'feature' is not a commit type"),
        ("fix(AI): default Groq model (P0-01)", "scope may use only"),
        ("fix: Default Groq model (P0-01)", "lower-case letter"),
        ("fix: default Groq model. (P0-01)", "full stop"),
        ("fix:default Groq model (P0-01)", "must start with 'type: '"),
        ("fix: default Groq model (p0-01)", "task id in brackets"),
        ("fix: " + "x" * 100 + " (P0-01)", "the limit is 100"),
    ],
)
def test_invalid_subjects_are_rejected_with_a_reason(subject, expected):
    problems = checker.check_subject(subject)
    assert any(expected in problem for problem in problems), problems


@pytest.mark.tc("LINT-ALL-024")
@pytest.mark.parametrize(
    "subject",
    ['Merge branch "main" into feature', 'Revert "fix: x (P0-01)"', "fixup! fix: x (P0-01)", "squash! feat: y (P1-01)"],
)
def test_subjects_git_writes_itself_are_accepted(subject):
    assert checker.check_subject(subject) == []


@pytest.mark.tc("LINT-ALL-024")
def test_comments_and_verbose_diff_are_ignored():
    message = "# Please enter the commit message\n\nfeat: add x (P1-01)\n\nWhy it matters.\n# comment\n"
    message += "# ------------------------ >8 ------------------------\ndiff --git a/x b/x\n"
    assert checker.check_message(message) == []


@pytest.mark.tc("LINT-ALL-024")
def test_body_needs_a_blank_line_after_the_subject():
    assert checker.check_message("feat: add x (P1-01)\nno blank line") == [
        "leave one blank line between the subject and the body"
    ]


@pytest.mark.tc("LINT-ALL-024")
def test_empty_message_is_rejected():
    assert checker.check_message("# only a comment\n\n") == ["the commit message is empty"]


@pytest.mark.tc("LINT-ALL-024")
def test_hook_mode_exit_codes(tmp_path, capsys):
    good = tmp_path / "good"
    good.write_text("docs: add the PR template (P1-01)\n", encoding="utf-8")
    bad = tmp_path / "bad"
    bad.write_text("updated stuff\n", encoding="utf-8")
    assert checker.main([str(good)]) == 0
    assert checker.main([str(bad)]) == 1
    assert "Example: fix(ai): default Groq model" in capsys.readouterr().err


@pytest.mark.tc("LINT-ALL-024")
def test_text_mode_checks_a_pull_request_title():
    assert checker.main(["--text", "ci: check commit messages (P1-01)"]) == 0
    assert checker.main(["--text", "Check commit messages"]) == 1


@pytest.mark.tc("LINT-ALL-024")
def test_range_mode_checks_each_non_merge_commit(monkeypatch, capsys):
    log = "a1\x00chore: start (P1-01)\n\x1e\nb2\x00feat: good one (P1-01)\n\nbody\n\x1e\nc3\x00bad one\n\x1e\n"
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout=log, stderr="")

    monkeypatch.setattr(checker.subprocess, "run", fake_run)
    assert checker.main(["--range", "base..head"]) == 1
    assert calls[0][:3] == ["git", "log", "--no-merges"]
    assert calls[0][-1] == "base..head"
    error = capsys.readouterr().err
    assert "commit c3 'bad one'" in error
    assert "good one" not in error
    assert "a1" not in error
