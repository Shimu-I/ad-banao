"""A cookie-keeping urllib opener for the check scripts that also does what the web app does for CSRF (P2-12).

The API sets a `csrf_token` cookie; a request that changes something while signed in must send it back in the
`X-CSRF-Token` header. The scripts keep a cookie jar like a browser, so they repeat the token the same way.
"""

import http.cookiejar
import urllib.request

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class CsrfHandler(urllib.request.BaseHandler):
    """Adds `X-CSRF-Token` from the cookie jar to every request that is not GET, HEAD or OPTIONS."""

    handler_order = 600  # after the cookie processor, which fills the jar from earlier answers

    def __init__(self, jar: http.cookiejar.CookieJar) -> None:
        """Read the token from `jar`."""
        self.jar = jar

    def http_request(self, request: urllib.request.Request) -> urllib.request.Request:
        """Add the header when the jar holds a token and the caller did not set one."""
        if request.get_method() not in SAFE_METHODS and not request.has_header("X-csrf-token"):
            for cookie in self.jar:
                if cookie.name == "csrf_token" and cookie.value:
                    request.add_header("X-CSRF-Token", cookie.value)
        return request

    https_request = http_request


def csrf_opener(
    jar: http.cookiejar.CookieJar | None = None, *extra: urllib.request.BaseHandler
) -> urllib.request.OpenerDirector:
    """An opener with its own cookie jar (or `jar`) that sends the CSRF token like the web app.

    Args:
        jar: The cookie jar to use; a new one when None.
        extra: More handlers, such as one that stops redirects.
    """
    jar = http.cookiejar.CookieJar() if jar is None else jar
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), CsrfHandler(jar), *extra)
