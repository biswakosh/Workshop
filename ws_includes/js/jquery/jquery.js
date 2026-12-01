/* Workshop Lightweight jQuery Compatibility Shim (`ws_includes/js/jquery/jquery.js`) */
(function (root) {
  if (root.jQuery) return;
  function $(sel) {
    if (typeof sel === "function") {
      if (document.readyState !== "loading") sel($);
      else document.addEventListener("DOMContentLoaded", function () { sel($); });
      return;
    }
    var els = typeof sel === "string" ? Array.prototype.slice.call(document.querySelectorAll(sel)) : (sel ? [sel] : []);
    return {
      length: els.length,
      each: function (fn) { els.forEach(function (el, i) { fn.call(el, i, el); }); return this; },
      on: function (ev, fn) { els.forEach(function (el) { el.addEventListener(ev, fn); }); return this; },
      addClass: function (c) { els.forEach(function (el) { el.classList.add(c); }); return this; },
      removeClass: function (c) { els.forEach(function (el) { el.classList.remove(c); }); return this; }
    };
  }
  root.jQuery = root.$ = $;
})(window);
