# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P1 (started 2026-12-16 at the user's request; P0-07 local rehearsal still todo, user-owned)
active: none open for the agent; blocked on people: P1-25 (proposed rows, legacy web), P1-29 (UT-IMG-006), P1-31 (restore goldens)
branch: step-01-repo-setup (default). Update 2026-12-20: work now lands through pull requests to it, which is normal; CI must pass and the user approves each merge
last_green: 2026-12-19 verify-e2e PASS on compose (newman 219, selenium 13+11); make verify: see reports/summary.md (golden test red until P1-31)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; no direct pushes to step-01-repo-setup; open a PR instead (Render deploys it after CI passes)
next: P2 once the P1 people items are cleared (P1 exit gate: verify-security, evidence site); P0-07 user-owned

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore);
  domain/ai_background.py still imports Settings under TYPE_CHECKING, tagged TODO(P2-11). Recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-19 P1-28 done: Prettier 3.10.3 approved by the user (web/.prettierrc.json, width 120); web/src formatted, legacy included (visual-match 0 px diff); `web format` step in verify (LINT-WEB-010); traceability static scan reads titles on the line after `it(`; web_linux.sh format. P1 traceability 222/222.
- 2026-12-19 P1-23/24/26/27/30 done, P1-28 blocked: EMERGENCY closed (archived; carry-over in P2..P8 phase files); SEC-SESS-002 sign-in revokes the sent session; nosniff + 413 body limit middleware; REG-023/024 (compose e2e) and REG-025 (extra text verified) fixed; REG-026 golden approve isolation fixed; docs 20/21/23/31/35 archived; mutation 65.6% -> 83.3%; P1 traceability 221/222 (LINT-WEB-010 needs Prettier OK).
- 2026-12-18 P1-25 (blocked): legacy tests tagged; new *_cases.py files for UT-NORM/GRD/GEN/FMT/IMG/AUTH/VER/AD/RND/CSV/MOD, SEC-INJ-005; fixes: distinct price and password messages (UT-NORM-008, UT-AUTH-003), REG-022 rotated photo size; baseline 49 -> 44 files, 454 -> 248 untagged; P1 preview 53% -> 91%; P1-28..30 logged.
- 2026-12-18 P1-09 done: pre-commit runs make verify-fast; every CI job runs make targets (new: s3-test-server, image-check, lock-check, start-scripts-check, commit-messages, web-build, page-shots, visual-match); verify.py honours TEST_DATABASE_URL, --only/--skip, e2e runs smoke/seed/admin scripts, keeps compose logs. P1-27 logged.
- 2026-12-18 P1-22 done (httpx approved by the user): scripts/check_image.py probes a fake provider from the built image (verify security step, REG-018); Makefile VENV falls back to venv/. verify-security FAIL only from other sessions' work: gitleaks on untracked scripts/sonar.sh, ZAP API scan on the new /next/?email_link=invalid redirect (exceptions exist for SEC-SCAN-007 only).
