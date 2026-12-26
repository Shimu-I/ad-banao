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


def app_csp(index_html: Path | None, image_origin: str = "") -> str:
    """The policy for the React app, the API and the health check.

    Args:
        index_html: The built React app's index.html, whose inline scripts are allowed by hash; None when the app is
            not built.
        image_origin: Where signed picture addresses point to (the bucket); empty when the app serves every picture.
    """
    hashes = inline_script_hashes(index_html.read_text(encoding="utf-8")) if index_html and index_html.is_file() else []
    images = " ".join(filter(None, ("img-src 'self' data: blob:", image_origin)))
    return "; ".join(("script-src " + " ".join(["'self'", *hashes]), images, *_COMMON))
