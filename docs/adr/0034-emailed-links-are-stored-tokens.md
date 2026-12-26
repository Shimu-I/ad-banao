# ADR 0034: Emailed links carry a random token that is stored as a digest, not a signature

Status: proposed (2026-12-26, agent, task P3-14). Becomes accepted when the owner merges the pull request.

## Context
The plan for P3-14 asked for links signed with itsdangerous, single use, 30 minutes. The links were built in December 2026
with random tokens instead, and P3-02 left the choice open (`one_time_codes.token_hash` "until P3-14").

## Decision
- A link carries 256 random bits. `one_time_codes` stores only their SHA-256, with the purpose, the times and `consumed_at`.
- itsdangerous is not added.
- Online, links begin with `FRONTEND_ORIGIN`. Elsewhere they begin with the address the request came to.

## Alternatives
- Signed links: single use needs a row in the database all the same, so the signature adds nothing that the row does not
  already prove. It would add a secret to create, keep and rotate, and whoever gets that secret can make a link for any account.
- Refusing unknown hosts for the whole app: also stops the forged links, but breaks health checks and local starts that
  use other names, and the links would still depend on the request.

## Consequences
- `token_hash` stays for good; P3-11 does not drop it.
- A wrong `FRONTEND_ORIGIN` online gives links that do not work.
