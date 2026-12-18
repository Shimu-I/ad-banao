# Documentation

Read in this order if you are new. Each file covers one topic.

## Understand the project

| File | What it answers |
| --- | --- |
| [01-project-overview.md](01-project-overview.md) | What is AdBanao, what problem does it solve, who is it for, how is it different? |
| [02-features-and-requirements.md](02-features-and-requirements.md) | What does it do, and how well must it do it? |
| [14-limitations-and-evaluation.md](14-limitations-and-evaluation.md) | What can it not do, what can we safely claim, how will we measure it? |
| [13-corner-cases.md](13-corner-cases.md) | What can go wrong, and how do we handle it? |

## Design

| File | What it answers |
| --- | --- |
| [03-tech-stack.md](03-tech-stack.md) | Which tools, and why? |
| [32-tech-stack.md](32-tech-stack.md) | Exact versions in use today (React 19, TypeScript 7, Vite 8, PostgreSQL 19) |
| [33-ad-tools.md](33-ad-tools.md) | Free tools for background removal, editing, fonts, stock photos and AI. Licence of each checked, what is safe for a free public product, where it plugs in |
| [04-architecture.md](04-architecture.md) | How do the pieces fit together? (diagrams) |
| [05-system-design.md](05-system-design.md) | Data model, ad layer format, text generation, API rules |
| [06-folder-structure.md](06-folder-structure.md) | Where does everything live? |
| [08-ui-and-home-page.md](08-ui-and-home-page.md) | Screens and the home page plan |
| [18-pages-and-user-flow.md](18-pages-and-user-flow.md) | Every page, what it does, and how users move between them (with sketches) |
| [19-database.md](19-database.md) | Tables, columns, relationships, how the schema is built and changed |
| [11-security-and-legal.md](11-security-and-legal.md) | Security, privacy and legal controls |
| [adr/](adr/) | Why each big technical decision was made |

## Build and ship

| File | What it answers |
| --- | --- |
| [07-roadmap.md](07-roadmap.md) | What are the 37 small goals, in what order? |
| [09-development-process.md](09-development-process.md) | How do we work: life cycle, git, standards, CI? |
| [10-testing-strategy.md](10-testing-strategy.md) | How is it tested? |
| [12-deployment-and-costs.md](12-deployment-and-costs.md) | How is it deployed, and what do free and paid resources cost? |
| [16-linux-setup.md](16-linux-setup.md) | How do I set up my Linux machine? |
| [26-run-adbanao.md](26-run-adbanao.md) | **Start here to run it:** one command to start everything, links, logins and fixes for common mistakes |
| [36-run-locally-and-check-the-database.md](36-run-locally-and-check-the-database.md) | Windows: start and stop locally, see the data (Adminer, psql, ready-made queries), migration commands, reset |
| [20-test-on-your-pc.md](20-test-on-your-pc.md) | How do I run every check on my own computer and send the result? |
| [22-admin.md](22-admin.md) | How do admin roles, suspension, the activity log and the admin page work? |
| [24-database-story.md](24-database-story.md) | What does each table hold and how do they link, told as one user's story? |
| [23-team-roles.md](23-team-roles.md) | Who does what in the team of five, for the first update, and who presents what? |
| [21-faculty-demo.md](21-faculty-demo.md) | How do I show the pages talking to the database with three demo users? |
| [15-risks.md](15-risks.md) | What are the risks and open decisions? |

## Living documents (change with every pull request)

| File | What it holds |
| --- | --- |
| [TRACKER.md](TRACKER.md) | One-page tracker: mission, scoreboard, what Claude can do alone, what needs a person |
| [25-ai-and-ad-engine-plan.md](25-ai-and-ad-engine-plan.md) | Proposal: how AI joins the API and the ad engine with free resources. Options, pros and cons, decisions for the owner |
| [27-production-plan.md](27-production-plan.md) | Proposal: React, PostgreSQL and automatic deployment. Options, order of work, decisions for the owner |
| [28-api-conventions.md](28-api-conventions.md) | Request ids, the one error format, logs, health checks and AI settings |
| [PROGRESS.md](PROGRESS.md) | How far we are, what is tested and by whom, approvals, decisions, history |
| [FACULTY_SUGGESTIONS.md](FACULTY_SUGGESTIONS.md) | Every faculty suggestion and what we decided |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branch, commit and pull request rules |
| [17-glossary.md](17-glossary.md) | Terms used |
