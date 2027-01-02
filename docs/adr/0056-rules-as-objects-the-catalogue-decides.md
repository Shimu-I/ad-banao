# ADR 0056: Each check is a rule object, and the catalogue decides what it means

Status: proposed (2027-01-01, agent, task P6-01). Becomes accepted when the owner merges the pull request.

## Context
All checks were in one function, and each part of the ad could have one rule only. P6 adds about ten rules, some that only advise, and the pages have to say
results in Bangla, which an English sentence does not allow.

## Decision
- **A rule is an object** in `app/verification/rules` with `code`, `tier`, `applies(ctx)` and `check(ctx)`; one that can repair the ad also has `fix(ctx)` (P6-04). It is pure and
  gets everything in a `RuleContext`. `REGISTRY` lists the built rules in the order of their findings.
- **The table `check_rules` decides** the part of the ad, the usual severity and whether a problem blocks. A rule may give a finding a severity of its own.
- **Only blocking rules decide the outcome of a run,** so advice never stops an approval. A run without a finding of a blocking rule is `cannot_verify`.
- **Code and table must fit:** a built rule without a row stops the check, because the ad would be called verified without it. A row the code does not know gets a warning,
  because a deploy adds rows before the old version stops.
- **A finding has a message code and its values** (`message_code`, `message_values`, migration 0062) next to the English sentence. They are not in `evidence`, which is part of
  the recorded decisions of a ruleset version.
- The four rules decide what they decided before, so `RULESET_VERSION` stays 4.

## Alternatives
- Severity and blocking in the code only: then the table says nothing that is used, and the two can disagree.
- Deriving the message code from the sentence: breaks with every change of wording.
- An on/off switch per rule in the table: nobody asked for it, and a rule switched off by mistake would make ads look verified.

## Consequences
- A new rule needs three things: its class, its row in `app/domain/check_rules.py` with a migration, and a higher `RULESET_VERSION`. Tests fail when one is missing.
- Findings from before have no code; pages show their English sentence.
- Each check reads the catalogue, one small query more.
