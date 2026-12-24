# Documentation

Thirteen documents describe AdBanao as it is now and the agreed target. Read them in order if you are new.
Decisions and their reasons are in [adr/](adr/README.md); earlier documents are kept, unchanged, in [archive/](archive/README.md).

| File | What it answers |
| --- | --- |
| [01-product.md](01-product.md) | What AdBanao is, who it is for, what it does today, its promises, limits and risks |
| [02-architecture.md](02-architecture.md) | How it is built: system, technology, main flow, code layout today and target, layer rules |
| [03-data-model.md](03-data-model.md) | Tables, the ad scene, schema rules, working with and changing the database |
| [04-api.md](04-api.md) | API conventions (prefix, sign-in, request id, errors), endpoints, rules for new routes |
| [05-ai-engine.md](05-ai-engine.md) | Where AI is used and never used, grounded generation, fallbacks, free services |
| [06-frontend.md](06-frontend.md) | The web app today, page rules, design system, code rules, target screens |
| [07-operations.md](07-operations.md) | Run it locally, admin console, deploy, backups, costs |
| [08-testing.md](08-testing.md) | Test suites, how to run them, gates, evidence for evaluators |
| [09-contributing.md](09-contributing.md) | Roles, task tracking, branches and commits, code standards, dependencies, secrets |
| [10-security-and-privacy.md](10-security-and-privacy.md) | Security controls, admin access, privacy, legal wording, open items |
| [11-technologies.md](11-technologies.md) | Every tool, library and outside service, what it is for here, and the decision behind it (including why Pillow stays) |
| [glossary.md](glossary.md) | Domain words used in code and docs |

Also in this folder:

- Kept for the faculty review on 17 December 2026 and moved to `archive/` afterwards (P1-24):
  [20-test-on-your-pc.md](archive/20-test-on-your-pc.md), [21-faculty-demo.md](archive/21-faculty-demo.md),
  [23-team-roles.md](archive/23-team-roles.md), [31-testing.md](archive/31-testing.md),
  [35-demo-accounts.md](archive/35-demo-accounts.md).
- [features/](features/README.md): one file per feature with its stack, how it works end to end and its design
  decisions. Starts with [email verification at sign-up](features/email-verification.md).
- [team-work-log.md](team-work-log.md): who pushed or merged what and when, what each piece added, what conflicted
  with main, and whether it still works. Add a row for every bigger push or merge.
- [36-testing-demo-guide.md](36-testing-demo-guide.md): how to run the tests and the demo, locally and on GitHub.
- `agent/` (task ledger, phases, standards) and `testing/` (the test catalogue) are working folders for the team and
  the coding agent; they are not part of the published repository.

## Where the old documents went

Each new file merges the documents listed beside it. The old files are in [archive/](archive/README.md) with their
original names.

| New file | Merged from |
| --- | --- |
| 01-product.md | 01-project-overview, 02-features-and-requirements, 13-corner-cases, 14-limitations-and-evaluation, 15-risks, FACULTY_SUGGESTIONS |
| 02-architecture.md | 03-tech-stack, 04-architecture, 06-folder-structure, 32-tech-stack |
| 03-data-model.md | 05-system-design (data model, scene), 19-database, 24-database-story |
| 04-api.md | 05-system-design (API rules), 28-api-conventions, 22-admin (API) |
| 05-ai-engine.md | 05-system-design (grounded generation), 25-ai-and-ad-engine-plan, 33-ad-tools |
| 06-frontend.md | 08-ui-and-home-page, 18-pages-and-user-flow |
| 07-operations.md | 12-deployment-and-costs, 16-linux-setup, 22-admin (console), 26-run-adbanao, 27-production-plan, 29-deploying-the-api, 30-first-deployment, 36-run-locally-and-check-the-database |
| 08-testing.md | 10-testing-strategy, 31-testing |
| 09-contributing.md | CONTRIBUTING, 09-development-process, 23-team-roles |
| 10-security-and-privacy.md | 11-security-and-legal, 22-admin (safety details) |
| glossary.md | 17-glossary |
| (task ledger, `docs/agent/TASKS.md`) | 07-roadmap, TRACKER, PROGRESS, progress-report, jira-import.csv: the only tracker now |
| README.md | the previous index, kept as [archive/old-docs-index.md](archive/old-docs-index.md) |
