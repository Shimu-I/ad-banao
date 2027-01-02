# ADR 0061: The scorecard has three colours, and Fix makes a new version

Status: proposed (2027-01-01, agent, task P6-07). Becomes accepted when the owner merges the pull request.

## Context
An ad now gets up to 14 results. In one list with one warning colour nobody sees which of them stop the approval, and a problem the server can repair
(`POST /ads/{id}/fix`, ADR 0059) had no button.

## Decision
- **Red, amber, green:** a problem of a rule that blocks is red, any other problem is advice in amber, the rest is green. Each also has its own icon and word, because colour alone is not
  enough. A result the page does not know is never green.
- **By category:** price, claims, brand, photo, readability, words in the picture. The category with the worst result comes first.
- **The server says what is what:** each result has `blocking` and `fixable`. The page has no list of rules of its own.
- **Fix and Fix all** repair the named rules. The answer is a new version with its check, so nothing is checked twice. Approve, Download and Share are closed meanwhile.
- **Approving stays a separate step** (invariant 2). Next to the buttons it says that a new version is made, and that an approved ad has to be approved again.
- **Approve is open when only advice is left,** and the page then says so instead of "All checks passed".
- **The editor** shows the same colours and leads to the ad's page for the repair.

## Alternatives
- `POST /ad-versions/{id}/fixes/{rule}` as the plan names it: one address with a list of rules repairs several problems in one version.
- Fix buttons in the editor: it keeps unsaved edits and a list for undo, which a change made by the server would break.

## Consequences
- `fixable` means that the server can try. When nothing helps, no version is made and the page says to change the ad by hand.
- A repair with an AI that writes slowly keeps the button busy; it is no background job yet.
