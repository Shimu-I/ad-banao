"""axe-core in every page a test visits (docs/testing/e2e-selenium.md, gate SEC-A11Y-001).

The script comes from the web app's devDependency (web/node_modules/axe-core/axe.min.js, MPL-2.0, used unmodified).
Each scan's violations are saved next to the step screenshots and summed up in reports/e2e/axe-summary.json. With
--a11y-gate, which make verify-e2e uses, a serious or critical one fails the test (SEC-A11Y-001).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BLOCKING = {"serious", "critical"}

# Cards that are still fading in would fail on their contrast, so the scan waits for the animations that end by
# themselves; two seconds at most, for the ones that are paused.
RUN = """
const done = arguments[arguments.length - 1];
const ending = document.getAnimations().filter(a => a.effect && a.effect.getComputedTiming().endTime < Infinity);
Promise.race([Promise.allSettled(ending.map(a => a.finished)), new Promise(later => setTimeout(later, 2000))])
  .then(() => axe.run(document, {resultTypes: ['violations']}))
  .then(result => done({violations: result.violations.map(v => ({
    id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length,
    targets: v.nodes.slice(0, 5).map(n => n.target.join(' '))}))}))
  .catch(error => done({error: String(error)}));
"""


def find_axe(explicit: str | None, root: Path) -> Path | None:
    """The axe-core script: the given path, else the web app's node_modules copy."""
    candidates = [Path(explicit)] if explicit else []
    candidates.append(root / "web" / "node_modules" / "axe-core" / "axe.min.js")
    return next((path for path in candidates if path.is_file()), None)


@dataclass
class AxeScanner:
    """Runs axe once per page (path and query) a test reaches, and keeps what it found."""

    source: str
    scans: list[dict[str, Any]] = field(default_factory=list)

    def scan(self, driver: Any, url: str) -> list[dict[str, Any]]:
        """Inject axe into the top document and return its violations."""
        if not driver.execute_script("return window.top === window"):
            return []  # inside an iframe (the sign-in form); the page around it is scanned on its own
        if not driver.execute_script("return typeof window.axe === 'object'"):
            driver.execute_script(self.source)
        result = driver.execute_async_script(RUN)
        if "error" in result:
            raise RuntimeError(f"axe-core failed on {url}: {result['error']}")
        violations = list(result["violations"])
        self.scans.append({"url": url, "violations": violations})
        return violations

    @staticmethod
    def blocking(violations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The serious and critical violations."""
        return [violation for violation in violations if violation.get("impact") in BLOCKING]


def write_summary(path: Path, scans: list[dict[str, Any]]) -> dict[str, int]:
    """Write every scan with a count per impact; return the counts."""
    counts: dict[str, int] = {}
    for scan in scans:
        for violation in scan["violations"]:
            impact = violation.get("impact") or "unknown"
            counts[impact] = counts.get(impact, 0) + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"counts": counts, "scans": scans}, indent=2), encoding="utf-8")
    return counts
