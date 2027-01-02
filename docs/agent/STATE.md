# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P6 (the user starts each task). P0-P4 have no open row; what they still need is in P8-14 (deploy branch), P8-15 (people) and P8-16 (the baseline)
active: none; P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P4-07, P4-08, P4-09, P4-10, P4-11, P4-12, P4-13, P4-14, P5-01, P5-02, P5-03, P5-04, P5-05, P5-06, P5-07, P5-08, P5-09, P5-10, P5-11, P5-12, P5-13, P5-14, P5-15, P5-16, P5-17, P5-18, P5-19, P6-01, P6-02, P6-03, P6-04, P6-05, P6-06, P6-07, P6-08, P6-09, P6-10, P6-11, P6-12, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges. Pushes are held: commit locally, push once per phase when the user says so
last_green: 2027-01-02 (P6) full gate PASS, PostgreSQL 18 suite in one process (3875 passed), verify-e2e PASS on local APIs (no AI, so not the opinion button). Security scanners PASS; Trivy, ZAP and the image check need Docker (CI)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P7-02 (the user starts it). Every task of P6 is done, committed on `agent/work` and pushed as `agent/p6-ad-checks` (the user's wish, 2027-01-02). The 80% of the exit gate of P6 is met (91.6%, docs/08). P5 is pushed on `agent/p5-creative-engine`, draft PR #205 into agent/work (the user's wish, 2027-01-01); look once at its checks (`zap` above all). Cloudflare's look at pictures waits for the user to accept Meta's licence (docs/05); Gemini looks until then. OpenRouter's key is set too (2027-01-02), but its free model answered 429 each time: try one text again. Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges, check the deploy branch (P8-14)

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2027-01-02 P6-12 done: on the seller's press an AI scores tone, focus, tidiness and buyers of a finished ad; advice only (ADR 0065, migration 0070, `RULESET_VERSION` 9). Also repaired: the image build, broken since P6-09.
- 2027-01-02 P6-06 done: the user's Cloudflare key is in `.env`; two paintings and one text made for real. An incomplete look at a painting is no answer, and the create page's prompt no longer names the product.
- 2027-01-02 P6-11 done: the app draws eight shapes over the background, the AI is asked for light and texture only, paintings with objects, people or flags are refused (ADR 0064, migration 0069). `RENDERER_VERSION` 4.
- 2027-01-02 P6-10 done: `make evaluate` checks and repairs the ads of the 50 briefs and ads with errors put in: 0 of 150 stopped, 461 of 461 errors found, 91.6% of the problems repaired after two more repairs were added (new photo, new drawing); blind rating sheets.
- 2027-01-02 P6-09 done: every sentence of the API has a code and values (`words`), and the web app says it in English and Bangla (ADR 0063, migration 0068, `make messages`).
