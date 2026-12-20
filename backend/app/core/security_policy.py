"""The Content-Security-Policy strings the security headers middleware sends (P2-12, SEC-HDR-001)."""

import base64
import hashlib
import re
from pathlib import Path

# The pages load their fonts from Google Fonts; everything else comes from this site. Styles allow 'unsafe-inline'
# because the React pages, the sign-in frame and the old page copies use inline <style> blocks and style attributes;
# inline scripts stay blocked except the ones hashed below.
_COMMON = (
    "default-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com data:",
    "img-src 'self' data: blob:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
)

_INLINE_SCRIPT = re.compile(
    r"<script(?![^>]*\bsrc=)(?![^>]*\btype=\"(?!module|text/javascript)[^\"]*\")[^>]*>(.*?)</script>", re.S
)


def inline_script_hashes(html: str) -> list[str]:
    """CSP source expressions ('sha256-...') for the inline scripts a page runs, such as the theme script.

    Scripts with a src, and blocks of another type such as text/plain templates, are left out: they are not run as
    inline scripts.
    """
    return [
        "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"
        for body in _INLINE_SCRIPT.findall(html)
    ]


def app_csp(index_html: Path | None) -> str:
    """The policy for the React app, the API and the health check.

    Args:
        index_html: The built React app's index.html, whose inline scripts are allowed by hash; None when the app is
            not built.
    """
    hashes = inline_script_hashes(index_html.read_text(encoding="utf-8")) if index_html and index_html.is_file() else []
    return "; ".join(("script-src " + " ".join(["'self'", *hashes]), *_COMMON))


def legacy_csp() -> str:
    """The looser policy for the old pages in frontend/: they still run inline scripts and handlers.

    TODO(P4-12): drop it with frontend/ once the last old page is deleted.
    """
    return "; ".join(("script-src 'self' 'unsafe-inline'", *_COMMON))


# Paths served by the app itself; every other path is an old page from frontend/.
_APP_PREFIXES = ("/api/", "/next", "/health", "/docs", "/redoc", "/openapi.json", "/test")
# The old page copies kept under /next for the parity checks run inline scripts, also inside the sign-in frame's
# srcdoc, which inherits the page's policy.
_LEGACY_COPIES = "/next/legacy/"


def is_legacy_page(path: str) -> bool:
    """Whether a path is served an old page, which still runs inline scripts and so gets `legacy_csp`.

    TODO(P4-12): remove with frontend/ and the /next/legacy copies.
    """
    return path.startswith(_LEGACY_COPIES) or not path.startswith(_APP_PREFIXES)
