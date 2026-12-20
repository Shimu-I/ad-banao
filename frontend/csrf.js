// CSRF double-submit for the old pages (P2-12): send the csrf_token cookie back as X-CSRF-Token on every request to
// /api/ that changes something. The React app does the same in web/src/lib/csrf.ts. Removed with frontend/ in P4.
(function () {
  var original = window.fetch;
  window.fetch = function (input, init) {
    var url = new URL(typeof input === "string" ? input : input.url, window.location.href);
    var method = ((init && init.method) || (input && input.method) || "GET").toUpperCase();
    var match = /(?:^|;\s*)csrf_token=([^;]*)/.exec(document.cookie);
    if (method === "GET" || method === "HEAD" || method === "OPTIONS" || !match || url.pathname.indexOf("/api/") !== 0 || url.hostname !== window.location.hostname) {
      return original.call(window, input, init);
    }
    var headers = new Headers((init && init.headers) || (input && input.headers) || undefined);
    if (!headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", decodeURIComponent(match[1]));
    return original.call(window, input, Object.assign({}, init, { headers: headers }));
  };
})();
