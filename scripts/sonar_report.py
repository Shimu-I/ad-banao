#!/usr/bin/env python3
"""Save the last SonarQube analysis to reports/sonar/summary.json and rebuild reports/index.html with it.

    python scripts/sonar_report.py       # run by scripts/sonar.sh (make sonar) after the scan

The report page is static (no scripts, no network), so it cannot ask the Sonar server itself; this snapshot is what it
shows, next to a link to the live dashboard. The token is read from SONAR_TOKEN (environment or .env) and only sent to
the Sonar server, never written to the snapshot or printed.
"""

import base64
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
sys.path.insert(0, str(ROOT / "scripts"))

import demo_tests  # noqa: E402  (a sibling script, not a package)

PROJECT = "adbanao"
METRICS = [
    "alert_status",
    "bugs",
    "vulnerabilities",
    "code_smells",
    "security_hotspots",
    "coverage",
    "duplicated_lines_density",
    "ncloc",
    "tests",
    "reliability_rating",
    "security_rating",
    "sqale_rating",
]


def env_value(name: str) -> str:
    """The value from the environment, else the last `name=` line of .env, else ''."""
    if os.environ.get(name):
        return os.environ[name]
    path = ROOT / ".env"
    if not path.is_file():
        return ""
    found = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{name}="):
            found = line.split("=", 1)[1].strip()
    return found


def fetch(host: str, token: str, path: str, **query: str) -> dict:
    """GET a Sonar Web API path with the token as the basic-auth user."""
    url = f"{host}{path}?{urllib.parse.urlencode(query)}"
    request = urllib.request.Request(url)
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{token}:".encode()).decode())
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def snapshot(host: str, token: str) -> dict:
    """Gate status, its conditions, the headline measures and the analysis date of the project."""
    measures = fetch(host, token, "/api/measures/component", component=PROJECT, metricKeys=",".join(METRICS))
    gate = fetch(host, token, "/api/qualitygates/project_status", projectKey=PROJECT)["projectStatus"]
    component = fetch(host, token, "/api/components/show", component=PROJECT)["component"]
    return {
        "project": PROJECT,
        "dashboard": f"{host}/dashboard?id={PROJECT}",
        "analysis_date": component.get("analysisDate", ""),
        "gate": gate.get("status", "NONE"),
        "conditions": [
            {
                "metric": c.get("metricKey", ""),
                "status": c.get("status", ""),
                "actual": c.get("actualValue", ""),
                "threshold": c.get("errorThreshold", ""),
                "comparator": c.get("comparator", ""),
            }
            for c in gate.get("conditions", [])
        ],
        "measures": {m["metric"]: m.get("value", "") for m in measures["component"].get("measures", [])},
    }


def main() -> int:
    """Fetch the SonarQube results and write the report; returns the exit code."""
    host = (env_value("SONAR_HOST_URL") or f"http://localhost:{env_value('SONAR_PORT') or 9000}").rstrip("/")
    token = env_value("SONAR_TOKEN")
    if not token:
        print("no SONAR_TOKEN: run sh scripts/sonar.sh token", file=sys.stderr)
        return 1
    try:
        data = snapshot(host, token)
    except OSError as error:  # urllib's URLError and HTTPError are OSErrors
        print(f"could not read the analysis from {host}: {error}", file=sys.stderr)
        return 1
    (REPORTS / "sonar").mkdir(parents=True, exist_ok=True)
    (REPORTS / "sonar" / "summary.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    commit, dirty = demo_tests.git_state()
    when = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    (REPORTS / "index.html").write_text(demo_tests.build_index(REPORTS, commit, dirty, when), encoding="utf-8")
    print(f"Quality Gate {data['gate']}; saved reports/sonar/summary.json and rebuilt reports/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
