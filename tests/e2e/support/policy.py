"""What the browser refused because of the site's Content-Security-Policy, read from its log."""

from __future__ import annotations

from typing import Any


def refused_by_policy(driver: Any) -> list[str]:
    """The messages about refused styles, scripts, pictures and requests since the last call, from every page.

    Reading the log empties it. The browser needs `goog:loggingPrefs` with `browser`.
    """
    return [str(entry["message"]) for entry in driver.get_log("browser") if entry["source"] == "security"]
