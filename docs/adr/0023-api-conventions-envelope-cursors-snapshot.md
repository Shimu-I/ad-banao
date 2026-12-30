# ADR 0023: One error envelope, cursor pages and a reviewed API contract

Status: proposed (2026-12-25, agent, task P2-14). Becomes accepted when the owner merges the pull request.

## Context
Errors put their fields at the top level of the body, sometimes inside `detail` and sometimes beside it. Lists were bare arrays
read with `offset`, so a row added or archived between two requests was shown twice or missed. The web client will be generated
from the OpenAPI document (P4-02), whose operation names came from function names and paths and changed with them.

## Decision
- Every error is `{"error": {"code", "message", "details", "request_id"}}`, also from the framework, the middleware and bugs.
- Lists take `cursor` and `limit` and answer `{"items", "next_cursor"}`. The cursor is the encoded id of the last row shown.
  It is not signed: it grants nothing, because every list is filtered by its owner first. Unknown parameters answer 422, so an
  old `offset` cannot be ignored in silence.
- **Exception, chosen by the owner:** the admin Users and Activity pages keep `page`, `per_page` and `total`. They show numbered
  pages, and users can be sorted by any column, which an id cursor cannot follow.
- Every route names its `operation_id`. `tests/contract/openapi.json` holds the reviewed document; a test compares them
  (LINT-API-014), and `make openapi` updates the file.

## Alternatives
- Supporting the old and the new shape side by side: the web app is served by the same deploy and there are no other clients.
- Cursors for the admin tables too: they would lose page numbers and the total.

## Consequences
- Breaking for anyone who calls the API directly: error bodies and list bodies changed under `/api/v1`.
- A page that is open during the deploy runs the old script and shows general error texts and empty lists until it is reloaded.
- A list can only be ordered by id. Another order needs a cursor that also holds the sorted value.
- Each intended API change shows up in the pull request as a diff of the contract file.
