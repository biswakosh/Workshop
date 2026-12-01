/* Workshop Comment Reply Handler (`ws_includes/js/comment-reply.js`) */
(function (w) {
  w.addComment = w.addComment || {
    moveForm: function (commId, parentId, respondId) {
      var respond = document.getElementById(respondId || "respond");
      var parent = document.getElementById("comment_parent");
      if (parent) parent.value = parentId || "0";
      if (respond) respond.scrollIntoView({ behavior: "smooth" });
      return false;
    }
  };
})(window);
