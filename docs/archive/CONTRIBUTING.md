# Contributing and workflow

This project is built one small goal at a time. Each goal is one branch and one pull request. The goals are listed in the [roadmap](07-roadmap.md). The full process, standards and CI are in [09-development-process.md](09-development-process.md).

## Roles

| Role | Who | Responsibility |
| --- | --- | --- |
| Product owner | You | Decides priorities, approves each plan, tests each goal, records faculty suggestions |
| Developer (pair) | Claude | Proposes the plan for each goal, writes code and tests, updates docs, reports what was and was not tested |
| Reviewer | You, with CI | Reads the pull request summary, checks CI is green, merges |

## Your routine

```bash
git checkout main
git pull                                  # always start from the latest main
git checkout -b feat/<goal-id>-name       # one branch per goal
# ...work, or receive files from Claude and copy them in...
git add -A
git commit -m "feat: short clear message"
git push -u origin feat/<goal-id>-name
# open the pull request on GitHub, wait for green checks, merge
git checkout main && git pull
```

## Branches and commits

**Feature branches (2026-12-05).** Each ad-generation goal has its own ready-made branch, `feature/<goal-id>-short-name` (for example `feature/a1-scene-schema`), so members can work in parallel. The list and the daily routine are in [FOR_TEAM_MEMBER.md](../FOR_TEAM_MEMBER.md). Pull requests go into `step-01-repo-setup`, the branch the team builds and deploys from. Older text below that says `main` means that branch.

- `main` always holds working code. No direct pushes: use a pull request.
- Branch names: `feat/<goal-id>-short-name`, or `fix/`, `docs/`, `chore/` for small work. Example: `feat/f6-run-for-real`.
- Commit messages and pull request titles: Conventional Commits ending with the task id, for example
  `fix(ai): default Groq model to gpt-oss-120b (P0-01)`. Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`,
  `test`, `build`, `ci`, `chore`, `revert`. `pre-commit install` adds a commit-msg hook that checks this
  (`scripts/check_commit_msg.py`); CI checks the title and commits of every pull request.

## Pull requests

1. One goal, one purpose. Fill in the pull request template.
2. State what was tested and, plainly, anything that was not.
3. Update [PROGRESS.md](PROGRESS.md) in the same pull request: status, tests run, and anything the owner tested.
4. Check [FACULTY_SUGGESTIONS.md](FACULTY_SUGGESTIONS.md) for anything that affects the goal.
5. Merge after CI is green, then pull `main` before the next goal.

## Setting up a new repository (one time)

1. Create an empty repository named `adbanao` on GitHub (no README, so there are no conflicts).
2. In **Settings, Branches**, protect `main`: require a pull request and require status checks once CI exists (after F5).
3. Turn on **secret scanning** and **Dependabot alerts**.
4. Add the repository to Claude's GitHub access so Claude can push branches and open pull requests, or keep it push and pull only on your side and copy in the files Claude sends. Both work with the routine above.

## Dependencies

Policy from P1-06. Renovate is configured in `.github/renovate.json`; the GitHub app is turned on in P8-03.

**Pinning.** Every install is reproducible from a committed lock file.

| Ecosystem | Ranges (edit these) | Pins (generated, committed) | Install |
| --- | --- | --- | --- |
| Python (backend) | `backend/requirements.in`, `requirements-dev.in` | `backend/requirements*.txt`: exact versions with hashes | `pip install --require-hashes -r ...` |
| Web | `web/package.json` (caret ranges) | `web/package-lock.json` | `npm ci` |
| CI actions | workflow `uses:` | commit SHA with the version as a comment (Renovate pins them) | |
| Containers | `FROM` and compose `image:` tags | major tag; Python stays on 3.12 and PostgreSQL follows production | |

- To add or change a Python dependency: edit the `.in` file, run `make lock`, commit both files. Never edit a
  `requirements*.txt` by hand. `scripts/compile_locks.sh` holds the one compile command; it is written into each file's
  header, Renovate reruns it from there, and the CI `lock` job fails when a `.txt` is not the compiled form of its `.in`.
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

Never commit API keys or `.env`. Use `.env.example` to document required variables.
