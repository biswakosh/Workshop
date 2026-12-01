/* Workshop Core Blocks Runtime (`ws_includes/js/dist/blocks.js`) */
(function (w) {
  w.ws = w.ws || {};
  w.ws.blocks = w.ws.blocks || {
    version: "1.0.0",
    registered: {},
    registerBlockType: function (name, settings) {
      this.registered[name] = settings;
      return settings;
    }
  };
  w.wp = w.wp || {};
  w.wp.blocks = w.ws.blocks;
})(window);
