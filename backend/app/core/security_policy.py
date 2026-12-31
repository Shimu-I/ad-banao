"""The Content-Security-Policy strings the security headers middleware sends (P2-12, SEC-HDR-001)."""

import base64
import hashlib
import re
from pathlib import Path

# Everything comes from this site, the fonts too. Styles allow 'unsafe-inline' because the pages use style attributes
# and index.html has a <style> block; inline scripts stay blocked except the ones hashed below.
_COMMON = (
    "default-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self' data:",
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
    built = index_html is not None and index_html.is_file()
    allowed = inline_script_hashes(index_html.read_text(encoding="utf-8")) if index_html and built else []
    if index_html and any(index_html.parent.glob("assets/*.wasm")):
        # Compiling WebAssembly, for removing a photo's background (P5-16). It does not allow eval() of scripts.
        allowed.append("'wasm-unsafe-eval'")
    images = " ".join(filter(None, ("img-src 'self' data: blob:", image_origin)))
    return "; ".join(("script-src " + " ".join(["'self'", *allowed]), images, *_COMMON))
