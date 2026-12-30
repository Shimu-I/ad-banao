"""scripts/verify.py: stages, JUnit per step, reports/summary.md and the exit code (LINT-ALL-019; P1-12)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "verify.py"
spec = importlib.util.spec_from_file_location("verify", SCRIPT)
verify = importlib.util.module_from_spec(spec)
sys.modules["verify"] = verify  # dataclasses look the module up by name
spec.loader.exec_module(verify)

CASE = "LINT-ALL-019"
PYTEST_JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="3" failures="1" errors="1" skipped="0" time="1.5">
<testcase classname="backend.tests.unit.test_x" name="test_ok" time="0.1"/>
<testcase classname="backend.tests.unit.test_x" name="test_bad" time="0.1">
  <properties><property name="tc" value="UT-NORM-004,REG-004"/></properties>
  <failure message="AssertionError: assert 1 == 2">def test_bad():
&gt;       assert 1 == 2
E       assert 1 == 2

backend/tests/unit/test_x.py:12: AssertionError
/venv/lib/python3.12/site-packages/selenium/webdriver/support/wait.py:121: TimeoutException</failure></testcase>
<testcase classname="backend.tests.unit.test_x" name="test_broken" time="0.1">
  <error message="failed on setup with &quot;RuntimeError: no db&quot;">
backend/tests/conftest.py:40: RuntimeError</error>
</testcase>
</testsuite></testsuites>"""
VITEST_JUNIT = """<?xml version="1.0" encoding="UTF-8" ?>
<testsuites name="vitest tests" tests="2" failures="1" errors="0" time="0.4">
<testsuite name="src/locales/locales.test.ts" tests="2" failures="1" errors="0" skipped="0" time="0.2">
<testcase classname="src/locales/locales.test.ts" name="locales &gt; [UT-WEB-003] same keys" time="0.01">
  <failure message="expected [ 'a' ] to deeply equal [ 'b' ]" type="AssertionError">AssertionError: expected
 ❯ src/locales/locales.test.ts:9:22</failure>
</testcase>
<testcase classname="src/locales/locales.test.ts" name="locales &gt; no text is empty" time="0.01"><skipped/></testcase>
</testsuite></testsuites>"""


def _step(name, code, **extra):
    return verify.Step(name=name, command=[sys.executable, "-c", code], **extra)


@pytest.mark.tc(CASE)
@pytest.mark.parametrize(
    ("output", "location", "reason"),
    [
        ("backend/app/x.py:3:5: F401 [*] `os` imported but unused", "backend/app/x.py:3", "F401 [*] `os` imported"),
        (
            "backend/app/x.py:7: error: Missing return statement  [return]",
            "backend/app/x.py:7",
            "error: Missing return",
        ),
        ("src/a.ts(12,5): error TS2322: Type 'string' is not assignable", "src/a.ts:12", "error TS2322"),
        (
            "src/b.tsx:4:1: Unexpected console statement [Warning/eslint(no-console)]",
            "src/b.tsx:4",
            "Unexpected console",
        ),
        (
            "src/app/c.tsx:9:3: Unexpected any. [Error/@typescript-eslint/no-explicit-any]",
            "src/app/c.tsx:9",
            "Unexpected any",
        ),
        ("Would reformat: scripts/verify.py", "scripts/verify.py", "would reformat"),
        (
            "Checking formatting...\n[warn] src/api/client.ts\n"
            "[warn] Code style issues found in the above file. Run Prettier with --write to fix.",
            "src/api/client.ts",
            "would reformat",
        ),
        (
            "unformatted: File would be reformatted\n   --> scripts/verify.py:47:32",
            "scripts/verify.py:47",
            "unformatted",
        ),
        ("UT-NORM-001 | docs/testing/unit.md:9 | due (P1) but no test names it", "docs/testing/unit.md:9", "due (P1)"),
    ],
)
def test_tool_output_lines_become_failures_with_location_and_reason(output, location, reason):
    failures = verify.findings_from_output("LINT-PY-002", f"some banner\n{output}\nFound 1 error.\n")

    assert len(failures) == 1
    assert failures[0].location == location
    assert failures[0].reason.lower().startswith(reason.lower())
    expected_id = "UT-NORM-001" if output.startswith("UT-NORM-001") else "LINT-PY-002"
    assert failures[0].case == expected_id


@pytest.mark.tc(CASE)
def test_pytest_junit_failures_carry_case_ids_and_the_failing_line(tmp_path):
    path = tmp_path / "unit.xml"
    path.write_text(PYTEST_JUNIT, encoding="utf-8")

    counts, failures = verify.read_junit(path)

    assert (counts.passed, counts.failed, counts.skipped) == (1, 2, 0)
    assert failures[0] == verify.Failure(
        "UT-NORM-004,REG-004", "backend/tests/unit/test_x.py:12", "AssertionError: assert 1 == 2"
    )
    assert failures[1].case == "-"
    assert failures[1].location == "backend/tests/conftest.py:40"
    assert "no db" in failures[1].reason


@pytest.mark.tc(CASE)
def test_vitest_junit_failures_take_the_bracketed_id(tmp_path):
    path = tmp_path / "web.xml"
    path.write_text(VITEST_JUNIT, encoding="utf-8")

    counts, failures = verify.read_junit(path)

    assert (counts.passed, counts.failed, counts.skipped) == (0, 1, 1)
    assert failures == [
        verify.Failure("UT-WEB-003", "src/locales/locales.test.ts:9", "expected [ 'a' ] to deeply equal [ 'b' ]")
    ]


@pytest.mark.tc(CASE)
def test_steps_write_junit_and_the_summary_and_a_failure_sets_the_exit_code(tmp_path):
    steps = [
        _step("ok tool", "print('all good')", case="LINT-PY-001"),
        _step("bad tool", "import sys; print('backend/app/a.py:3: error: bad thing'); sys.exit(1)", case="LINT-PY-003"),
        _step("later tool", "raise SystemExit(1)", task="P9-99"),
    ]

    results = verify.run_steps(steps, tmp_path, tasks={"P9-99": "todo"})
    summary = verify.render_summary("fast", results, ["warning: demo"], tmp_path)

    assert [result.state for result in results] == ["passed", "failed", "pending"]
    assert verify.exit_code(results) == 1
    for name in ("ok-tool", "bad-tool"):
        assert "<testcase" in (tmp_path / "junit" / f"{name}.xml").read_text(encoding="utf-8")
    assert not (tmp_path / "junit" / "later-tool.xml").exists()
    assert (tmp_path / "logs" / "bad-tool.log").read_text(encoding="utf-8").startswith("backend/app/a.py:3")
    lines = summary.splitlines()
    assert len(lines) <= 40
    assert "FAIL" in lines[0]
    assert "warning: demo" in summary
    assert "LINT-PY-003 | backend/app/a.py:3 | error: bad thing" in summary
    assert "later tool (P9-99)" in summary


@pytest.mark.tc(CASE)
def test_pending_step_runs_once_its_task_is_done_and_a_missing_tool_fails(tmp_path):
    step = verify.Step(name="scanner", command=["definitely-not-a-tool-xyz", "--scan"], task="P9-99")

    [result] = verify.run_steps([step], tmp_path, tasks={"P9-99": "done"})

    assert result.state == "failed"
    assert "not installed" in result.failures[0].reason


@pytest.mark.tc(CASE)
def test_all_passing_exits_zero_and_says_pass(tmp_path):
    results = verify.run_steps([_step("ok", "pass")], tmp_path, tasks={})

    assert verify.exit_code(results) == 0
    assert "PASS" in verify.render_summary("fast", results, [], tmp_path).splitlines()[0]


@pytest.mark.tc(CASE)
def test_summary_stays_under_40_lines_and_lists_the_first_10_failures(tmp_path):
    failures = [verify.Failure(f"UT-X-{n:03d}", f"a.py:{n}", "broken") for n in range(50)]
    results = [verify.Result(verify.Step(name=f"step {n}", command=["x"]), "failed", 1.0, failures if n == 0 else [])
               for n in range(25)]  # fmt: skip

    lines = verify.render_summary("full", results, ["warning: one", "warning: two"], tmp_path).splitlines()

    assert len(lines) <= 40
    assert any("UT-X-009 | a.py:9 | broken" in line for line in lines)
    assert not any("UT-X-010" in line for line in lines)


@pytest.mark.tc(CASE)
def test_summary_keeps_the_traceability_line(tmp_path):
    results = verify.run_steps(
        [_step("traceability", "print('traceability: PASS | 3 cases')", case="LINT-ALL-018")], tmp_path, tasks={}
    )

    assert "traceability: PASS | 3 cases" in verify.render_summary("full", results, [], tmp_path)


@pytest.mark.tc(CASE)
@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        ("fast", ["ruff format", "ruff check", "mypy", "import contracts", "todo tags", "web typecheck", "web lint",
                  "web format", "unit tests (affected)", "web tests (changed)"]),
        ("full", ["ruff format", "mypy", "backend tests", "backend coverage", "web tests", "schemathesis", "semgrep",
                  "pip-audit", "npm audit", "traceability"]),
        ("e2e", ["newman", "selenium", "selenium mobile"]),
        ("security", ["ruff security rules", "semgrep", "pip-audit", "npm audit", "osv-scanner", "gitleaks", "trivy",
                      "hadolint", "zap baseline", "zap api scan"]),
    ],
)  # fmt: skip
def test_stages_contain_the_steps_of_the_testing_readme(stage, expected):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), stage, "--list"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        check=False,
    )  # fmt: skip

    assert result.returncode == 0, result.stderr
    names = [line.split("\t", 1)[0] for line in result.stdout.splitlines()]
    for step in expected:
        assert step in names, f"{step} missing from {stage}: {names}"


@pytest.mark.tc(CASE)
def test_fast_stage_uses_testmon_and_vitest_changed():
    steps = {step.name: step for step in verify.stage_steps("fast", verify.Context(root=ROOT, web=ROOT / "web"))}

    assert "--testmon" in steps["unit tests (affected)"].command
    assert "--changed" in steps["web tests (changed)"].command


@pytest.mark.tc(CASE)
def test_full_stage_uses_postgres_with_docker_and_warns_on_sqlite():
    with_docker = verify.database_for_full(docker_ready=True)
    without = verify.database_for_full(docker_ready=False)

    assert with_docker.url.startswith("postgresql://")
    assert with_docker.warning is None
    assert without.url == ""
    assert "SQLite" in without.warning


@pytest.mark.tc(CASE)
def test_a_tool_that_promised_junit_and_wrote_none_fails(tmp_path):
    step = _step("reporter", "print('all fine')", junit=tmp_path / "never-written.xml")

    [result] = verify.run_steps([step], tmp_path, tasks={})

    assert result.state == "failed"
    assert "wrote no JUnit XML" in result.failures[0].reason
    assert (tmp_path / "junit" / "reporter.xml").exists()


@pytest.mark.tc("REG-020", CASE)
def test_full_stage_uses_the_database_port_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("DB_PORT", raising=False)
    (tmp_path / ".env").write_text("APP_ENV=development\nDB_PORT=5433\n", encoding="utf-8")

    database = verify.database_for_full(docker_ready=True, root=tmp_path)

    assert database.url == "postgresql://adbanao:adbanao@localhost:5433/adbanao_test"


@pytest.mark.tc("REG-019", CASE)
def test_test_stack_has_its_own_compose_project_name():
    first_line = next(
        line for line in (ROOT / "compose.test.yml").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )  # fmt: skip

    assert first_line == "name: adbanao-test"


@pytest.mark.tc("REG-023", CASE)
def test_newman_and_selenium_apis_have_separate_databases():
    services = yaml.safe_load((ROOT / "compose.test.yml").read_text(encoding="utf-8"))["services"]

    urls = {name: services[name]["environment"]["DATABASE_URL"] for name in ("api", "api-mail")}

    assert urls["api"] != urls["api-mail"], urls
    assert services["api-mail"]["environment"].get("RUN_MIGRATIONS", "true") != "false"  # it migrates its own database


@pytest.mark.tc("REG-024", CASE)
def test_only_one_service_builds_the_test_image():
    services = yaml.safe_load((ROOT / "compose.test.yml").read_text(encoding="utf-8"))["services"]

    builders = [name for name, service in services.items() if "build" in service]

    assert builders == ["api"]
    assert services["api-mail"]["image"] == services["api"]["image"]
    assert services["api-mail"]["pull_policy"] == "never"  # the image api built, never one from a registry


def _listed(*arguments):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), *arguments, "--list"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    return [line.split("\t", 1)[0] for line in result.stdout.splitlines()]


@pytest.mark.tc(CASE)
def test_full_stage_takes_the_database_from_test_database_url():
    environment = {"TEST_DATABASE_URL": "postgresql://ci:ci@localhost:5432/ci_test"}

    database = verify.database_for_full(docker_ready=False, environment=environment)

    assert database.url == "postgresql://ci:ci@localhost:5432/ci_test"
    assert database.warning is None
    assert database.from_environment


@pytest.mark.tc(CASE)
def test_an_empty_test_database_url_means_sqlite_even_with_docker():
    database = verify.database_for_full(docker_ready=True, environment={"TEST_DATABASE_URL": ""})

    assert database.url == ""
    assert "SQLite" in database.warning
    assert "TEST_DATABASE_URL" in database.warning


@pytest.mark.tc(CASE)
def test_without_test_database_url_the_choice_follows_docker():
    database = verify.database_for_full(docker_ready=True, environment={"PATH": "/usr/bin"})

    assert database.url.startswith("postgresql://")
    assert not database.from_environment


@pytest.mark.tc(CASE)
def test_skip_and_only_choose_steps_by_name_prefix():
    without_zap = _listed("security", "--skip", "zap")
    only_zap = _listed("security", "--only", "zap")

    assert "semgrep" in without_zap
    assert not [name for name in without_zap if name.startswith("zap")]
    assert only_zap == ["zap baseline", "zap api scan"]


@pytest.mark.tc(CASE)
def test_e2e_stage_also_runs_the_api_scripts_ci_used_to_run_inline():
    names = _listed("e2e")

    assert names[:3] == ["newman", "selenium", "selenium mobile"]
    for step in ("smoke test", "demo users", "demo users again", "admin checks"):
        assert step in names


@pytest.mark.tc(CASE)
def test_the_newman_stack_lets_the_demo_admin_in_on_compose_and_local_stacks():
    import demo_tests  # scripts/ is on sys.path once verify.py is loaded

    compose = (ROOT / "compose.test.yml").read_text(encoding="utf-8")

    assert "admin@demo.adbanao.test=banao-demo-secret" in compose
    assert "admin@demo.adbanao.test=banao-demo-secret" in demo_tests.STACK_ADMIN_EMAILS
    assert demo_tests.E2E_ADMIN_EMAILS in demo_tests.STACK_ADMIN_EMAILS
