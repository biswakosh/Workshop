(function () {
  "use strict";

  var cfg = window.__DEMO_CONFIG__ || {};
  var activeFilter = "all";
  var currentSearch = "";
  var allRecords = [];

  function buildUrl(relPath, extraParams) {
    var base = cfg.basePath || "./";
    if (!base.endsWith("/")) base += "/";
    var cleanRel = String(relPath || "").replace(/^\/+/, "");
    var url = new URL(base + cleanRel, window.location.origin);

    var curParams = new URLSearchParams(window.location.search);
    ["ws_pub_host", "ws_domain"].forEach(function (k) {
      if (curParams.has(k)) {
        url.searchParams.set(k, curParams.get(k));
      }
    });
    if (extraParams) {
      Object.keys(extraParams).forEach(function (k) {
        if (extraParams[k] !== undefined && extraParams[k] !== null && extraParams[k] !== "") {
          url.searchParams.set(k, extraParams[k]);
        }
      });
    }
    return url.pathname + url.search;
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showFormNotice(msg, isErr) {
    var box = document.getElementById("task-notice");
    if (!box) return;
    box.className = "notice-bar " + (isErr ? "notice-err" : "notice-ok");
    box.textContent = msg;
    box.hidden = false;
  }

  function renderRecords() {
    var tbody = document.getElementById("records-tbody");
    var emptyBox = document.getElementById("records-empty");
    var countEl = document.getElementById("kpi-records");
    if (!tbody) return;

    var q = currentSearch.trim().toLowerCase();
    var filtered = allRecords.filter(function (row) {
      if (activeFilter !== "all" && row.status !== activeFilter) return false;
      if (!q) return true;
      return (
        String(row.title || "").toLowerCase().includes(q) ||
        String(row.category || "").toLowerCase().includes(q) ||
        String(row.owner || "").toLowerCase().includes(q) ||
        String(row.notes || "").toLowerCase().includes(q)
      );
    });

    if (countEl) {
      countEl.textContent = String(allRecords.length);
    }

    if (filtered.length === 0) {
      tbody.innerHTML = "";
      if (emptyBox) emptyBox.hidden = false;
      return;
    }

    if (emptyBox) emptyBox.hidden = true;

    tbody.innerHTML = filtered
      .map(function (row) {
        var isDone = row.status === "completed";
        var stateCls = isDone ? "state-ok" : "state-warn";
        var stateTxt = isDone ? "Completed" : "Active";
        return (
          "<tr>" +
          '<td class="mono num-col" style="text-align:left;width:54px;">#' + esc(row.id) + "</td>" +
          "<td><strong>" + esc(row.title) + "</strong>" +
          (row.notes ? '<div style="font-size:12px;color:#64748b;margin-top:2px;">' + esc(row.notes) + "</div>" : "") +
          "</td>" +
          "<td>" + esc(row.category) + "</td>" +
          "<td>" + esc(row.owner) + "</td>" +
          '<td><span class="' + stateCls + '">' + stateTxt + "</span></td>" +
          '<td class="mono" style="font-size:12px;color:#64748b;white-space:nowrap;">' + esc(row.created_at) + "</td>" +
          '<td style="text-align:right;white-space:nowrap;">' +
          '<button type="button" class="btn btn-sm" data-action="toggle" data-id="' + esc(row.id) + '">' +
          (isDone ? "Reopen" : "Complete") +
          "</button> " +
          '<button type="button" class="btn btn-sm btn-danger" data-action="delete" data-id="' + esc(row.id) + '">Delete</button>' +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  async function loadRecords() {
    var tbody = document.getElementById("records-tbody");
    if (tbody && allRecords.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" style="color:#64748b;padding:20px;">Loading records from SQLite database...</td></tr>';
    }
    try {
      var res = await fetch(buildUrl("api/tasks"), { headers: { Accept: "application/json" } });
      var data = await res.json();
      if (data && data.ok && Array.isArray(data.records)) {
        allRecords = data.records;
        renderRecords();
      } else {
        showFormNotice("Could not load records from SQLite endpoint.", true);
      }
    } catch (err) {
      showFormNotice("Failed to reach public_html backend: " + err.message, true);
    }
  }

  async function handleCreateRecord(ev) {
    ev.preventDefault();
    var form = ev.target;
    var title = form.elements.title.value.trim();
    if (!title) {
      showFormNotice("Please enter a record title.", true);
      return;
    }
    var params = new URLSearchParams();
    params.set("title", title);
    params.set("category", form.elements.category.value);
    params.set("owner", form.elements.owner.value.trim() || "Operator");
    params.set("notes", form.elements.notes.value.trim());

    try {
      var res = await fetch(buildUrl("api/tasks"), {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
        body: params.toString(),
      });
      var data = await res.json();
      if (res.ok && data.ok) {
        form.reset();
        showFormNotice("Saved record #" + data.record.id + " directly to SQLite storage inside public_html.", false);
        await loadRecords();
      } else {
        showFormNotice(data.error || "Unable to save record.", true);
      }
    } catch (err) {
      showFormNotice("Request error: " + err.message, true);
    }
  }

  async function handleRowAction(ev) {
    var btn = ev.target.closest("button[data-action]");
    if (!btn) return;
    var action = btn.getAttribute("data-action");
    var id = btn.getAttribute("data-id");
    var endpoint = action === "toggle" ? "api/tasks/toggle" : "api/tasks/delete";

    var params = new URLSearchParams();
    params.set("id", id);

    try {
      var res = await fetch(buildUrl(endpoint), {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
        body: params.toString(),
      });
      var data = await res.json();
      if (res.ok && data.ok) {
        showFormNotice(
          action === "toggle" ? "Updated status in SQLite for record #" + id + "." : "Deleted record #" + id + " from SQLite.",
          false
        );
        await loadRecords();
      } else {
        showFormNotice(data.error || "Action failed.", true);
      }
    } catch (err) {
      showFormNotice("Action failed: " + err.message, true);
    }
  }

  async function runVerificationSuite() {
    var tbody = document.getElementById("checks-tbody");
    var statusSummary = document.getElementById("kpi-checks-passed");
    var triggerBtn = document.getElementById("run-checks-btn");
    if (!tbody) return;

    if (triggerBtn) triggerBtn.disabled = true;

    var checks = [
      {
        name: "01. Python Backend & SQLite Storage",
        target: "api/health",
        run: async function () {
          var t0 = performance.now();
          var r = await fetch(buildUrl("api/health"), { headers: { Accept: "application/json" } });
          var ms = Math.round(performance.now() - t0);
          var d = await r.json();
          if (!r.ok || !d.ok) throw new Error("HTTP " + r.status);
          return {
            ok: true,
            status: "HTTP " + r.status + " · Verified",
            detail: "Python " + d.python_version + " · SQLite " + d.sqlite_version + " · " + d.record_count + " stored rows",
            ms: ms + " ms",
          };
        },
      },
      {
        name: "02. Node.js Native Runtime Probe",
        target: "node-probe.api.js?run=1",
        run: async function () {
          var t0 = performance.now();
          var r = await fetch(buildUrl("node-probe.api.js", { run: "1" }), { headers: { Accept: "application/json" } });
          var ms = Math.round(performance.now() - t0);
          var d = await r.json();
          if (!r.ok || !d.ok) throw new Error("HTTP " + r.status);
          return {
            ok: true,
            status: "HTTP " + r.status + " · Verified",
            detail: "Node " + d.node_version + " (" + d.platform + ") · PID " + d.pid + " · Digest " + d.sha256_sample,
            ms: ms + " ms",
          };
        },
      },
      {
        name: "03. PHP Bridge Execution",
        target: "probe.php",
        run: async function () {
          var t0 = performance.now();
          var r = await fetch(buildUrl("probe.php"));
          var ms = Math.round(performance.now() - t0);
          var txt = await r.text();
          var ok = r.ok && txt.indexOf("php-public-html-ok") !== -1;
          var parsed = null;
          var m = txt.match(/<script[^>]+id="php-probe-data"[^>]*>([\s\S]*?)<\/script>/i);
          if (m) {
            try { parsed = JSON.parse(m[1]); } catch (_) {}
          }
          if (!ok) throw new Error("Marker missing (HTTP " + r.status + ")");
          return {
            ok: true,
            status: "HTTP " + r.status + " · Verified",
            detail: (parsed ? parsed.status + " · " + parsed.server_time : "PHP response verified"),
            ms: ms + " ms",
          };
        },
      },
      {
        name: "04. Static Stylesheet & Asset Serving",
        target: "styles.css",
        run: async function () {
          var t0 = performance.now();
          var r = await fetch(buildUrl("styles.css"));
          var ms = Math.round(performance.now() - t0);
          var body = await r.text();
          if (!r.ok || body.indexOf("--accent") === -1) throw new Error("HTTP " + r.status);
          return {
            ok: true,
            status: "HTTP " + r.status + " · Verified",
            detail: (r.headers.get("content-type") || "text/css") + " · " + body.length + " bytes",
            ms: ms + " ms",
          };
        },
      },
      {
        name: "05. Private .env & SQLite File Isolation",
        target: ".env",
        run: async function () {
          var t0 = performance.now();
          var r = await fetch(buildUrl(".env"));
          var ms = Math.round(performance.now() - t0);
          var blocked = r.status === 403 || r.status === 404;
          return {
            ok: blocked,
            status: "HTTP " + r.status + (blocked ? " · Protected" : " · Exposed"),
            detail: blocked ? "Direct browser access to .env denied cleanly" : "Warning: .env accessible",
            ms: ms + " ms",
          };
        },
      },
    ];

    tbody.innerHTML = checks
      .map(function (c) {
        return (
          "<tr>" +
          "<td><strong>" + esc(c.name) + "</strong></td>" +
          '<td class="mono">' + esc(c.target) + "</td>" +
          '<td class="state-muted">Running...</td>' +
          '<td style="color:#64748b;">Waiting for live response</td>' +
          '<td class="num-col mono">—</td>' +
          "</tr>"
        );
      })
      .join("");

    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr"));
    var passed = 0;

    for (var i = 0; i < checks.length; i++) {
      var tr = rows[i];
      try {
        var res = await checks[i].run();
        if (res.ok) passed += 1;
        tr.children[2].className = res.ok ? "state-ok" : "state-err";
        tr.children[2].textContent = res.status;
        tr.children[3].textContent = res.detail;
        tr.children[4].textContent = res.ms;
      } catch (err) {
        tr.children[2].className = "state-err";
        tr.children[2].textContent = "Failed";
        tr.children[3].textContent = err.message;
        tr.children[4].textContent = "—";
      }
    }

    if (statusSummary) {
      statusSummary.textContent = passed + " / " + checks.length + " Passed";
    }
    if (triggerBtn) triggerBtn.disabled = false;
  }

  async function handleEchoSubmit(ev) {
    ev.preventDefault();
    var input = document.getElementById("echo-message");
    var outBox = document.getElementById("echo-output");
    if (!input || !outBox) return;

    var params = new URLSearchParams();
    params.set("message", input.value.trim() || "Workshop public_html live echo test");

    outBox.textContent = "Sending POST request to public_html backend...";
    try {
      var res = await fetch(buildUrl("api/echo"), {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
        body: params.toString(),
      });
      var data = await res.json();
      outBox.textContent = JSON.stringify(data, null, 2);
    } catch (err) {
      outBox.textContent = "Echo request failed: " + err.message;
    }
  }

  function init() {
    var runBtn = document.getElementById("run-checks-btn");
    if (runBtn) runBtn.addEventListener("click", runVerificationSuite);

    var createForm = document.getElementById("create-record-form");
    if (createForm) createForm.addEventListener("submit", handleCreateRecord);

    var tbody = document.getElementById("records-tbody");
    if (tbody) tbody.addEventListener("click", handleRowAction);

    var searchInput = document.getElementById("record-search");
    if (searchInput) {
      searchInput.addEventListener("input", function (e) {
        currentSearch = e.target.value;
        renderRecords();
      });
    }

    var filterGroup = document.getElementById("status-filter");
    if (filterGroup) {
      filterGroup.addEventListener("click", function (e) {
        var b = e.target.closest("button[data-filter]");
        if (!b) return;
        activeFilter = b.getAttribute("data-filter");
        filterGroup.querySelectorAll("button").forEach(function (el) {
          el.classList.toggle("active", el === b);
        });
        renderRecords();
      });
    }

    var focusFirstBtn = document.getElementById("focus-create-btn");
    if (focusFirstBtn) {
      focusFirstBtn.addEventListener("click", function () {
        var titleEl = document.getElementById("rec-title");
        if (titleEl) titleEl.focus();
      });
    }

    var echoForm = document.getElementById("echo-form");
    if (echoForm) echoForm.addEventListener("submit", handleEchoSubmit);

    loadRecords();
    runVerificationSuite();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
