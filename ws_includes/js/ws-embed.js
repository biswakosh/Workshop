/* Workshop Embed & Comment Reply Support (`ws_includes/js/ws-embed.js`) */
(function () {
  window.wsEmbed = window.wsEmbed || { version: "1.0.0", engine: "Workshop" };
  window.addComment = window.addComment || {
    moveForm: function (commId, parentId, respondId) {
      var respond = document.getElementById(respondId || "respond");
      var parentInput = document.getElementById("comment_parent");
      if (parentInput) parentInput.value = parentId || "0";
      if (respond) respond.scrollIntoView({ behavior: "smooth" });
      return false;
    }
  };
})();
