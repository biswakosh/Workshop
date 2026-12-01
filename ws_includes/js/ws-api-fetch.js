/* Workshop REST API Fetch Helper (`ws_includes/js/ws-api-fetch.js`) */
(function (root) {
  function apiFetch(options) {
    var path = (options && options.path) || "/";
    var method = (options && options.method) || "GET";
    var url = path.indexOf("/ws-json") === 0 || path.indexOf("/wp-json") === 0 ? path : "/ws-json/ws/v2" + (path.charAt(0) === "/" ? path : "/" + path);
    return fetch(url, {
      method: method,
      headers: Object.assign({ "Content-Type": "application/json" }, (options && options.headers) || {}),
      body: options && options.data ? JSON.stringify(options.data) : undefined,
      credentials: "same-origin"
    }).then(function (r) { return r.json(); });
  }
  root.ws = root.ws || {};
  root.ws.apiFetch = apiFetch;
  root.wp = root.wp || {};
  root.wp.apiFetch = apiFetch;
})(window);
