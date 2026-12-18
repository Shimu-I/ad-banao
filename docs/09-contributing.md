# Contributing

How work is planned, branched, committed, reviewed and merged, the standards code must meet, and the dependency policy.

## Roles

| Role | Who | Responsibility |
| --- | --- | --- |
| Product owner | The project owner | Priorities, approves plans and decisions, tests what was built, records faculty suggestions |
| Team members | Students on the team | Own their areas, review pull requests, write the test catalogue |
| Developer (pair) | Claude | Proposes the plan, writes code and tests, updates docs, reports plainly what was and was not tested |
| Reviewer | A team member, with CI | Reads the pull request, checks CI is green, merges |

### Team roles (five people)

Not everyone touches code or GitHub. Each person has the same shape of work: a main deliverable, a review of someone
else's work and a demo slot, and must be able to explain and run their own part. Only D and E push code; A, B and C
read GitHub.

| Role | Main deliverable | Reviews | Works in |
| --- | --- | --- | --- |
| A. Project manager | Board, sprint plan, sprint report | B's traceability table | Jira, docs |
| B. Planner and requirements analyst | User stories, traceability table, acceptance results, test catalogue rows | A's sprint scope | Docs |
| C. UI and UX designer | Style guide, design review of built pages, wireframes | E's page fixes | Figma or docs, browser |
| D. Database lead and backend developer | Schema and migrations (no schema change without D), API | E's CI results | GitHub, terminal |
| E. Frontend, testing and CI developer | Pages, test reports, CI | D's database runs | GitHub, terminal, browser |

The code, tests and documents are produced by the project owner working with an AI assistant (Claude); say that
plainly when presenting. The first-update version of this plan, with hours and a demo order, is
[23-team-roles.md](archive/23-team-roles.md).

## Where work is tracked

The task ledger (`docs/agent/TASKS.md`) is the only tracker: one row per task with id (`P1-07`), status, dependencies
and done-when. Each phase file (`docs/agent/phases/P<n>.md`) gives a task's acceptance criteria. The old trackers
(roadmap, TRACKER, PROGRESS, Jira import, progress report) are in [archive/](archive/).

A task is **ready** when it has one clear purpose, checkable acceptance criteria and catalogue test cases, and its
dependencies are done. It is **done** when the acceptance criteria are met, its catalogue cases pass, the gates are
green, docs and docstrings are updated (plus an ADR when a decision was made), a schema change has a migration with a
tested downgrade, and anything not tested is written down.

## Branches, commits and pull requests

- Work happens on a branch per task: `feat/<task-id>-short-name`, or `fix/`, `docs/`, `chore/`.
- Pull requests go into `step-01-repo-setup` until P8-02 renames it to `main`. That branch deploys (Render waits for
  CI), so until go-live (P8) work stays local.
- Commit messages and pull request titles are Conventional Commits ending with the task id:
  `fix(ai): default Groq model to gpt-oss-120b (P0-01)`. Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`,
  `test`, `build`, `ci`, `chore`, `revert`. `pre-commit install` adds a commit-msg hook (`scripts/check_commit_msg.py`)
  and a pre-commit hook that runs `make verify-fast`, the same checks as after each edit; CI checks the title and the
  commits of every pull request (`make commit-messages`) and runs the same make targets as you do (docs/08-testing.md).
  On Windows the hook needs GNU make on PATH (for example from Git for Windows' SDK, MSYS2 or `choco install make`).
- One task per pull request, small enough to review in 15 minutes. Fill in the template: what changed, what was
  tested, and plainly what was not.
- Merge after CI is green; pull before starting the next task. Versions follow Semantic Versioning with a
  `CHANGELOG.md` entry per release.

Branch protection (P8-02): pull request required, status checks `test` and `end-to-end` required, no force pushes or
deletion; bypass left on so the owner can fix a broken pipeline.

## Code standards

The full rules are in `docs/agent/STANDARDS.md`; the tools enforce what they can.

- Python 3.12, full type hints, mypy strict, Ruff (format and lint, Google docstrings on public code).
- Layers: routers only translate HTTP, services own use cases and transactions, domain is pure, SQL only in
  repositories, network only in providers ([02-architecture.md](02-architecture.md#layer-rules-checked-by-tools)).
- Errors are domain exceptions; never `except Exception: pass`.
- Money is `Decimal`; times are UTC.
- User text is data, never instructions to an AI. Every external call has a timeout, a clear error and a fallback.
- Comments explain why, not what; no commented-out code. A TODO names its task: `TODO(P2-11): reason`.
- Names come from the [glossary](glossary.md).
- TypeScript strict, no `any`, no `innerHTML`; all text through i18n ([06-frontend.md](06-frontend.md#code-rules)).
- Web code is formatted by Prettier (`cd web && npm run format`); on Linux with a Windows `node_modules`, run
  `sh scripts/web_linux.sh format` (formats the Linux copy and writes `web/src` back).

## Tests

Tests are specified by people in the test catalogue (`docs/testing/`) before code is written, then implemented with
their IDs. See [08-testing.md](08-testing.md) for suites, commands and gates.

## Dependencies

Policy from P1-06. Renovate is configured in `.github/renovate.json`; the GitHub app is turned on in P8-03.

**Pinning.** Every install is reproducible from a committed lock file.

| Ecosystem | Ranges (edit these) | Pins (generated, committed) | Install |
| --- | --- | --- | --- |
| Python (backend) | `backend/requirements.in`, `requirements-dev.in` | `backend/requirements*.txt`: exact versions with hashes | `pip install --require-hashes -r ...` |
| Web | `web/package.json` (caret ranges) | `web/package-lock.json` | `npm ci` |
| Report tools | `tools/allure/package.json` (exact version; Allure 3 for the evidence site, P1-18) | `tools/allure/package-lock.json` | `make evidence-tools` |
| CI actions | workflow `uses:` | commit SHA with the version as a comment (Renovate pins them) | |
| Containers | `FROM` and compose `image:` tags | major tag; Python stays on 3.12 and PostgreSQL follows production | |

- To add or change a Python dependency: edit the `.in` file, run `make lock`, commit both files. Never edit a
  `requirements*.txt` by hand. `scripts/compile_locks.sh` holds the one compile command; it is written into each file's
  header, Renovate reruns it from there, and the CI `lock` job fails when a `.txt` is not the compiled form of its `.in`.
- A package the app imports belongs in `requirements.in`, even when it is only imported inside a function: the Docker
  image installs `requirements.txt` alone. `backend/tests/unit/test_runtime_lock.py` (REG-018) checks the lock, and
  `scripts/check_image.py` (in `make verify-security`) sends a request from the built image to a fake provider.
- To add a web dependency: `npm install <name>` in `web/`, commit `package.json` and `package-lock.json`.
- Before adding any dependency: permissive licence only (MIT, BSD, Apache-2.0, ISC, MPL-2.0, PSF), and ask the owner
  first if it (or what it pulls in) is over 1 MB or the licence is anything else. Free tiers only: nothing that needs a
  paid plan or a card.

**Updates (Renovate).**
- Weekly, Monday before 06:00 Dhaka time, at most 5 open pull requests: one grouped pull request each for Python,
  web, CI tooling (actions and pre-commit hooks) and container images (minor and patch), plus a weekly lock file
  refresh. A new release waits 3 days before Renovate proposes it.
- Security fixes open at once, any day, without the 3-day wait, labelled `security`. Review and merge them first.
- Major versions open only after someone ticks them on the dependency dashboard issue; each needs its own review and,
  if it changes how we build or run, an ADR. Python past 3.12 and PostgreSQL majors are never proposed.
- Renovate titles look like `chore(deps): update python dependencies (P1-06)`, so they pass the commit-message check.
  Nothing merges automatically: a person reviews, waits for green CI, and merges.
- Check the config after editing it: `make renovate-check` (Renovate's own validator, run with npx; needs Node 24.22+).

## Secrets

Never commit API keys, passwords or `.env`. `.env.example` documents every setting without values. Keys go into the
host's settings (Render) or your own `.env`. If a key leaks, revoke it at the provider first, then remove it from the
history.

## Setting up a repository (once)

1. Protect the default branch (see above) and require the CI checks.
2. Turn on secret scanning and Dependabot alerts.
3. Install the Renovate app (P8-03).

The earlier process document (life cycle, release milestones, diagrams) is in the archive:
[09-development-process.md](archive/09-development-process.md).
