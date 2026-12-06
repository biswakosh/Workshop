"""
Workshop Codex-Style Offline AI Studio & Local Workspace Agent UI (`ws_admin/views_ai_studio.py`).

Faithfully mirrors the clean Codex desktop workbench:
- Desktop menu bar (< > File Edit View Help | — □ ✕) with real interactive actions
- Slim far-left icon rail (Agent, Files, Models, Diagnostics, Changes/Backups, User Avatar)
- Codex Sidebar (Codex ⌄, search toggle, New chat, Projects, Recents, Getting started progress card)
- Fresh dark canvas ("What should we build?" empty state + 2-tier floating prompt composer)
- Collapsible Codex Right-Side File & Diff Inspector ("Changes", "Files", "Checks")
  so users and the AI agent can browse, edit, diff, approve, save, and rollback localhost files
  right alongside the conversation.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ws_includes.ai_agent import (
    apply_workspace_edit,
    approve_agent_run,
    delete_agent_run,
    get_agent_run,
    list_agent_runs,
    list_recent_backups,
    list_workspace_files,
    list_workspace_projects,
    reject_agent_run,
    resolve_workspace_path,
    rollback_backup,
    run_agent_task,
    run_safe_project_build,
    run_workspace_diagnostics,
    stage_or_build_edit,
)
from ws_includes.ai_studio import (
    delete_gguf_model,
    detect_ai_engines,
    download_gguf_model,
    get_ai_settings,
    list_available_models,
    pull_ollama_model,
    save_ai_settings,
)
from ws_includes.formatting import esc_attr, esc_html
from bkcode_runtime.providers import provider_key_status
from bkcode_runtime.providers import cloud_catalog


def _render_diff_html(diff_text: str) -> str:
    rows: list[str] = []
    for line in (diff_text or "").splitlines():
        if line.startswith("+++") or line.startswith("---"):
            rows.append(f'<div class="cx-diff-meta">{esc_html(line)}</div>')
        elif line.startswith("+"):
            rows.append(f'<div class="cx-diff-add">{esc_html(line)}</div>')
        elif line.startswith("-"):
            rows.append(f'<div class="cx-diff-del">{esc_html(line)}</div>')
        elif line.startswith("@@"):
            rows.append(f'<div class="cx-diff-hunk">{esc_html(line)}</div>')
        else:
            rows.append(f'<div class="cx-diff-ctx">{esc_html(line)}</div>')
    return "\n".join(rows) if rows else '<div class="cx-muted">(No changes)</div>'


def _model_options(models: list[dict[str, Any]], selected: str) -> str:
    opts = []
    for m in models:
        mid = str(m["id"])
        short_lbl = str(m["name"]).replace("Workshop Offline Core (Built-in Python)", "Workshop Offline").replace(" Instruct", "")
        tag = "Ready" if m.get("runtime_ready") else "Catalog"
        sel = "selected" if mid == selected else ""
        opts.append(f'<option value="{esc_attr(mid)}" {sel}>{esc_html(short_lbl)} ({tag})</option>')
    return "".join(opts)


def _user_initials(user: dict[str, Any]) -> str:
    name = str(user.get("display_name") or user.get("user_login") or "WS").strip()
    parts = [p for p in name.replace("_", " ").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return (name[:2] or "WS").upper()


def handle_ai_studio_admin(
    method: str,
    user: dict[str, Any],
    query: dict[str, str],
    form: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    notice = str(query.get("notice", ""))
    error = str(query.get("error", ""))

    # Primary center view: agent (Codex workspace), models (Open-source hub), engines (API settings)
    raw_tab = str(form.get("tab") or query.get("tab") or "agent").strip().lower()
    active_tab = raw_tab if raw_tab in ("agent", "models", "engines") else "agent"

    # Right side Codex drawer state: auto / open / closed; sub-tab: changes / files / checks
    side_tab = str(form.get("side_tab") or query.get("side_tab") or "").strip().lower()
    side_param = str(form.get("side") or query.get("side") or "").strip().lower()
    if raw_tab == "files":
        active_tab = "agent"
        side_param = "open"
        side_tab = side_tab or "files"

    project_scope = str(form.get("project_scope") if "project_scope" in form else query.get("scope", "")).strip()
    approval_mode = str(form.get("approval_mode") or query.get("approval") or "ask").strip().lower()
    if approval_mode not in ("ask", "auto"):
        approval_mode = "ask"

    raw_run_id = str(form.get("run_id") or query.get("run") or "0").strip()
    active_run_id = int(raw_run_id) if raw_run_id.isdigit() else 0
    is_new_chat = query.get("new") == "1"

    selected_file = str(form.get("file_path") or query.get("file") or "").strip()
    if selected_file and not side_tab:
        side_tab = "files"
        side_param = "open"

    diag_report: dict[str, Any] | None = None

    if method == "POST":
        action = str(form.get("action", "")).strip()
        if action == "run_agent":
            active_tab = "agent"
            is_new_chat = False
            res = run_agent_task(
                prompt=str(form.get("prompt", "")),
                project_scope=project_scope,
                approval_mode=approval_mode,
                model_id=str(form.get("model_id", "")),
                backend=str(form.get("backend", "auto")),
                session_id=int(str(form.get("session_id", "0") or "0")) if str(form.get("session_id", "0") or "0").isdigit() else 0,
                user_id=int(user.get("ID", 0)),
            )
            if res.get("ok"):
                active_run_id = int(res["run_id"])
                active_run = get_agent_run(active_run_id)
                if res.get("pending_edits") or res.get("applied_edits"):
                    side_param = "open"
                    side_tab = "changes"
            else:
                error = str(res.get("error") or "Agent command failed.")
        elif action == "delete_recent_run":
            active_tab = "agent"
            raw_delete_id = str(form.get("delete_run_id", "0") or "0").strip()
            if raw_delete_id.isdigit() and int(raw_delete_id) > 0:
                ok_del, msg_del = delete_agent_run(int(raw_delete_id), int(user.get("ID", 0)))
                notice, error = (msg_del, "") if ok_del else ("", msg_del)
                if ok_del and int(raw_delete_id) == active_run_id:
                    active_run_id = 0
                    is_new_chat = True
            else:
                error = "Invalid recent chat ID."
        elif action == "approve_run":
            active_tab = "agent"
            side_param = "open"
            side_tab = "changes"
            ok_a, msg_a = approve_agent_run(active_run_id)
            notice, error = (msg_a, "") if ok_a else ("", msg_a)
        elif action == "reject_run":
            active_tab = "agent"
            side_param = "open"
            side_tab = "changes"
            ok_r, msg_r = reject_agent_run(active_run_id)
            notice, error = (msg_r, "") if ok_r else ("", msg_r)
        elif action == "rollback_backup":
            raw_bid = str(form.get("backup_id", "0") or "0").strip()
            if raw_bid.isdigit():
                ok_rb, msg_rb = rollback_backup(int(raw_bid))
                notice, error = (msg_rb, "") if ok_rb else ("", msg_rb)
            else:
                error = "Invalid backup ID."
            side_param = "open"
            side_tab = side_tab or "changes"
        elif action == "save_workspace_file":
            active_tab = "agent"
            side_param = "open"
            side_tab = "files"
            ok_e, e_obj, err_e = stage_or_build_edit(
                selected_file,
                new_content=str(form.get("file_content", "")),
                summary="Edited in Codex Side Editor",
            )
            if ok_e and e_obj:
                ok_a, msg_a = apply_workspace_edit(e_obj, run_id=active_run_id)
                notice, error = (msg_a, "") if ok_a else ("", msg_a)
            else:
                error = err_e
        elif action == "run_diagnostics":
            active_tab = "agent"
            side_param = "open"
            side_tab = "checks"
            diag_report = run_workspace_diagnostics(project_scope)
            if diag_report["ok"]:
                notice = "All syntax, JSON, SQLite, and build checks passed."
            else:
                error = f"Detected {len(diag_report['issues'])} diagnostic issue(s)."
        elif action == "run_project_build":
            active_tab = "agent"
            side_param = "open"
            side_tab = "checks"
            ok_b, msg_b = run_safe_project_build(project_scope)
            notice, error = (msg_b, "") if ok_b else ("", msg_b)
        elif action == "set_default_model":
            active_tab = "models"
            cur = get_ai_settings()
            cur["default_model"] = str(form.get("model_id", cur["default_model"]))
            if form.get("backend"):
                cur["default_backend"] = str(form.get("backend"))
            ok_m, msg_m = save_ai_settings(cur)
            notice, error = (msg_m, "") if ok_m else ("", msg_m)
        elif action == "pull_ollama":
            active_tab = "models"
            ok_p, msg_p = pull_ollama_model(str(form.get("ollama_tag", "")))
            notice, error = (msg_p, "") if ok_p else ("", msg_p)
        elif action == "refresh_cloud_catalog":
            active_tab = "models"
            cloud_models = cloud_catalog(force_refresh=True)
            notice = f"Refreshed cloud catalog: {len(cloud_models)} model entries found across configured providers."
        elif action == "download_gguf":
            active_tab = "models"
            ok_g, msg_g = download_gguf_model(str(form.get("gguf_url", "")), str(form.get("gguf_filename", "")))
            notice, error = (msg_g, "") if ok_g else ("", msg_g)
        elif action == "delete_gguf":
            active_tab = "models"
            ok_dg, msg_dg = delete_gguf_model(str(form.get("gguf_filename", "")))
            notice, error = (msg_dg, "") if ok_dg else ("", msg_dg)
        elif action == "save_ai_settings":
            active_tab = "engines"
            form_copy = dict(form)
            form_copy["offline_only_present"] = "1"
            form_copy["cloud_enabled_present"] = "1"
            ok_s, msg_s = save_ai_settings(form_copy)
            notice, error = (msg_s, "") if ok_s else ("", msg_s)

    cfg = get_ai_settings()
    engines = detect_ai_engines(probe_network=True)
    models = list_available_models(probe_network=True)
    projects = list_workspace_projects()
    recent_runs = list_agent_runs(limit=18)
    recent_backups = list_recent_backups(12)

    active_run: dict[str, Any] | None = None
    if active_tab == "agent" and not is_new_chat and active_run_id > 0:
        active_run = get_agent_run(active_run_id)

    # Determine if right inspector panel starts visible
    has_run_edits = bool(active_run and (active_run.get("pending_edits") or active_run.get("applied_edits")))
    if side_param == "closed":
        side_open = False
    elif side_param == "open" or selected_file or has_run_edits or diag_report is not None:
        side_open = True
    else:
        # Fresh & clean on initial landing ("What should we build?") just like screenshot
        side_open = False

    if side_tab not in ("changes", "files", "checks"):
        side_tab = "changes" if has_run_edits else "files"

    # Compute Getting Started progress (0..3 of 3) based on actual usage
    done_diag = any(s.get("type") == "check" for r in recent_runs for s in r.get("steps", [])) or (diag_report is not None)
    done_chat = len(recent_runs) > 0
    done_edit = len(recent_backups) > 0
    done_count = int(done_diag) + int(done_chat) + int(done_edit)
    done_pct = int((done_count / 3) * 100)

    # Sidebar: Getting Started or Active Execution Plan
    if active_run and active_run.get("steps"):
        plan_st = active_run["steps"]
        done_s = sum(1 for s in plan_st if str(s.get("status", "")).lower() in ("done", "completed"))
        tot_s = max(1, len(plan_st))
        pct_s = int((done_s / tot_s) * 100)
        sidebar_rows = ""
        for s in plan_st[:6]:
            s_stat = str(s.get("status", "done")).lower()
            is_d = s_stat in ("done", "completed")
            is_a = s_stat in ("in_progress", "active")
            col = "#34d399" if is_d else ("#60a5fa" if is_a else "#71717a")
            ico = "✓" if is_d else ("○" if is_a else "·")
            sidebar_rows += (
                f'<div class="cx-task-row" style="cursor:default;">'
                f'<span style="display:flex;align-items:center;gap:8px;min-width:0;">'
                f'<span class="cx-task-circle{" is-done" if is_d else ""}" style="border-color:{col};color:{col};font-weight:700;">{ico}</span>'
                f'<span class="cx-trunc" style="font-size:12px;">{esc_html(str(s.get("title", "")))}</span>'
                f'</span></div>'
            )
        start_card_html = f"""
        <div class="cx-start-card">
          <div class="cx-start-head">
            <span>Execution Plan</span>
            <span class="cx-muted mono" style="font-size:12px;">{done_s} of {tot_s}</span>
          </div>
          <div class="cx-prog-track"><div class="cx-prog-fill" style="width:{pct_s}%;"></div></div>
          {sidebar_rows}
        </div>
        """
    else:
        start_card_html = f"""
        <div class="cx-start-card">
          <div class="cx-start-head">
            <span>Getting started</span>
            <span class="cx-muted mono" style="font-size:12px;">{done_count} of 3</span>
          </div>
          <div class="cx-prog-track"><div class="cx-prog-fill" style="width:{done_pct}%;"></div></div>
          <button type="button" class="cx-task-row" onclick="cxSetPrompt('সব ফাইলে কোনো বাগ বা এরর আছে কিনা চেক করে রিপোর্ট দাও')">
            <span style="display:flex;align-items:center;gap:8px;">
              <span class="cx-task-circle{' is-done' if done_diag else ''}">{'✓' if done_diag else ''}</span>
              <span>Check workspace bugs</span>
            </span>
          </button>
          <button type="button" class="cx-task-row" onclick="cxSetPrompt('BiswaKosh প্রজেক্টে একটা নতুন HTML পেজ তৈরি করো')">
            <span style="display:flex;align-items:center;gap:8px;">
              <span class="cx-task-circle{' is-done' if done_chat else ''}">{'✓' if done_chat else ''}</span>
              <span>Build or edit via command</span>
            </span>
          </button>
          <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&scope={quote(project_scope)}" class="cx-task-row">
            <span style="display:flex;align-items:center;gap:8px;">
              <span class="cx-task-circle{' is-done' if done_edit else ''}">{'✓' if done_edit else ''}</span>
              <span>Edit files in side panel</span>
            </span>
          </a>
        </div>
        """

    # Top-right compact pill label (matches "+ Get Plus" visual weight without fake branding)
    if engines["ollama"]["online"]:
        pill_label = f"Ollama ({len(engines['ollama']['models'])})"
    elif engines["openai_local"]["online"]:
        pill_label = "Local LLM"
    else:
        pill_label = "Offline Models"

    # Sidebar: Projects (clean, quiet rows)
    proj_links = ""
    non_root_projects = [p for p in projects if p["key"]]
    if non_root_projects:
        for pr in non_root_projects:
            pk = pr["key"]
            is_sel = pk == project_scope
            proj_links += (
                f'<a href="/ws-admin/ai-studio?tab=agent&scope={quote(pk)}{f"&run={active_run_id}" if active_run_id else ""}" '
                f'class="cx-row{" is-active" if is_sel else ""}" data-search="{esc_attr(pr["label"].lower())}">'
                f'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" class="cx-row-ico"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/></svg>'
                f'<span class="cx-trunc">{esc_html(pr["label"])}</span></a>'
            )
    else:
        proj_links = '<div class="cx-empty-lbl">No projects</div>'

    # Sidebar: Recents (clean typography, no colored dots)
    recent_links = ""
    for rr in recent_runs[:12]:
        rid = int(rr["id"])
        is_cur = active_run is not None and int(active_run["id"]) == rid
        recent_links += (
            f'<div class="cx-recent-row{" is-active" if is_cur else ""}" data-search="{esc_attr(str(rr.get("prompt", "")).lower())}">'
            f'<a href="/ws-admin/ai-studio?tab=agent&run={rid}&scope={quote(str(rr.get("project_scope", "")))}" '
            f'class="cx-recent-open" title="{esc_attr(str(rr.get("prompt", "")))}">'
            f'<span class="cx-trunc">{esc_html(str(rr.get("prompt", ""))[:36])}</span></a>'
            f'<form method="post" action="/ws-admin/ai-studio?tab=agent" class="cx-recent-delete-form" '
            f'onsubmit="return confirm(\'Delete this recent chat? File rollback snapshots will be kept.\');">'
            f'<input type="hidden" name="action" value="delete_recent_run" />'
            f'<input type="hidden" name="delete_run_id" value="{rid}" />'
            f'<button type="submit" class="cx-recent-delete" title="Delete recent chat" aria-label="Delete recent chat">×</button></form></div>'
        )
    if not recent_links:
        recent_links = '<div class="cx-empty-lbl">No chats</div>'

    project_opts = '<option value="">Choose project</option>' + "".join(
        f'<option value="{esc_attr(p["key"])}" {"selected" if p["key"] == project_scope else ""}>{esc_html(p["label"])}</option>'
        for p in projects if p["key"]
    )

    alert_html = ""
    if notice:
        alert_html += f'<div class="cx-alert cx-alert-ok">{esc_html(notice)}</div>'
    if error:
        alert_html += f'<div class="cx-alert cx-alert-err">{esc_html(error)}</div>'

    # Build Right-Side Codex Inspector Drawer (Changes / Files / Checks)
    side_body = ""
    if side_tab == "changes":
        pending_list = active_run.get("pending_edits", []) if active_run else []
        applied_list = active_run.get("applied_edits", []) if active_run else []
        changes_blocks = ""

        if pending_list and active_run:
            approve_bar = f"""
            <div class="cx-side-banner">
              <div style="font-size:12.5px;font-weight:600;color:#fbbf24;">Pending approval ({len(pending_list)} file)</div>
              <div style="display:flex;gap:6px;">
                <form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes" style="margin:0;">
                  <input type="hidden" name="action" value="approve_run" />
                  <input type="hidden" name="run_id" value="{int(active_run['id'])}" />
                  <input type="hidden" name="project_scope" value="{esc_attr(project_scope)}" />
                  <button type="submit" class="cx-btn cx-btn-accent">Apply</button>
                </form>
                <form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes" style="margin:0;">
                  <input type="hidden" name="action" value="reject_run" />
                  <input type="hidden" name="run_id" value="{int(active_run['id'])}" />
                  <button type="submit" class="cx-btn">Discard</button>
                </form>
              </div>
            </div>
            """
            diff_items = ""
            for pe in pending_list:
                rp = str(pe.get("rel_path", ""))
                diff_items += f"""
                <div class="cx-diff-card">
                  <div class="cx-diff-head">
                    <span class="mono cx-trunc">{esc_html(rp)}</span>
                    <span class="cx-diff-stat">{esc_html(str(pe.get('action', 'edit')).upper())}</span>
                  </div>
                  <pre class="cx-diff-pre">{_render_diff_html(str(pe.get('diff', '')))}</pre>
                </div>
                """
            changes_blocks += approve_bar + diff_items

        if applied_list and active_run:
            b_map = {str(b["rel_path"]): int(b["id"]) for b in recent_backups if int(b.get("run_id", 0)) == int(active_run["id"])}
            for ae in applied_list:
                rp = str(ae.get("rel_path", ""))
                bid = b_map.get(rp, 0)
                edit_link = (
                    f'<a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&file={quote(rp)}'
                    f'&scope={quote(project_scope)}&run={int(active_run["id"])}" class="cx-btn-xs">Edit</a>'
                )
                undo_btn = (
                    f'<form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes" style="margin:0;">'
                    f'<input type="hidden" name="action" value="rollback_backup" />'
                    f'<input type="hidden" name="run_id" value="{int(active_run["id"])}" />'
                    f'<input type="hidden" name="backup_id" value="{bid}" />'
                    f'<button type="submit" class="cx-btn-xs">Undo</button></form>'
                    if bid > 0
                    else ""
                )
                changes_blocks += f"""
                <div class="cx-diff-card">
                  <div class="cx-diff-head">
                    <span class="mono cx-trunc" style="color:#6ee7b7;">✓ {esc_html(rp)}</span>
                    <div style="display:flex;gap:5px;flex-shrink:0;">{edit_link}{undo_btn}</div>
                  </div>
                  <pre class="cx-diff-pre">{_render_diff_html(str(ae.get('diff', '')))}</pre>
                </div>
                """

        # Recent edit history across workspace with 1-click Undo + Edit
        hist_rows = ""
        for b in recent_backups[:8]:
            rp = str(b["rel_path"])
            hist_rows += f"""
            <div class="cx-hist-row">
              <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&file={quote(rp)}&scope={quote(project_scope)}" class="mono cx-trunc" style="color:#cbd5e1;text-decoration:none;">{esc_html(rp)}</a>
              <form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes" style="margin:0;">
                <input type="hidden" name="action" value="rollback_backup" />
                <input type="hidden" name="backup_id" value="{int(b['id'])}" />
                <input type="hidden" name="run_id" value="{active_run_id}" />
                <button type="submit" class="cx-btn-xs">Undo</button>
              </form>
            </div>
            """

        if not changes_blocks:
            changes_blocks = '<div class="cx-side-empty">No uncommitted diffs in the current task. Edit a file in <strong>Files</strong> or ask the agent to create/edit code.</div>'

        side_body = f"""
        <div class="cx-side-scroll">
          {changes_blocks}
          <div style="margin-top:16px;">
            <div class="cx-side-sec">Recent Snapshots (Rollback)</div>
            {hist_rows or '<div class="cx-muted" style="font-size:12px;">No snapshots yet.</div>'}
          </div>
        </div>
        """

    elif side_tab == "files":
        ok_fl, file_list, err_fl = list_workspace_files(project_scope, max_items=220)
        file_items = ""
        for fi in file_list:
            fp = fi["path"]
            is_sel = fp == selected_file
            file_items += (
                f'<a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&scope={quote(project_scope)}'
                f'&file={quote(fp)}{f"&run={active_run_id}" if active_run_id else ""}" '
                f'class="cx-file-item{" is-active" if is_sel else ""}" data-fpath="{esc_attr(fp.lower())}">'
                f'<span class="mono cx-trunc">{esc_html(fp)}</span>'
                f'<span class="cx-muted mono" style="font-size:11px;">{int(fi["size"])}B</span></a>'
            )
        if not file_items:
            file_items = f'<div class="cx-muted" style="padding:10px;font-size:12px;">{esc_html(err_fl or "No files found.")}</div>'

        cur_content = ""
        if selected_file:
            ok_p, abs_p, _, err_p = resolve_workspace_path(selected_file, allow_protected_read=False)
            if ok_p and abs_p is not None and abs_p.is_file():
                cur_content = abs_p.read_text(encoding="utf-8", errors="replace")
            elif err_p:
                error = error or err_p

        side_body = f"""
        <div class="cx-side-files">
          <div style="padding:10px 12px 6px;">
            <input type="text" id="cx_file_filter" oninput="cxFilterFiles(this.value)" placeholder="Filter workspace files..." class="cx-side-input mono" />
          </div>
          <div class="cx-file-list" id="cx_file_list">{file_items}</div>
          <form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files" class="cx-side-editor">
            <input type="hidden" name="action" value="save_workspace_file" />
            <input type="hidden" name="project_scope" value="{esc_attr(project_scope)}" />
            <input type="hidden" name="run_id" value="{active_run_id}" />
            <div style="display:flex;gap:6px;align-items:center;">
              <input type="text" name="file_path" value="{esc_attr(selected_file)}" class="cx-side-input mono" placeholder="path/to/file.html or .py" required />
              <button type="submit" class="cx-btn cx-btn-accent" style="flex-shrink:0;">Save</button>
            </div>
            <textarea name="file_content" rows="11" class="cx-code-area mono" placeholder="Select a file above or enter a new file path to create &amp; edit code...">{esc_html(cur_content)}</textarea>
          </form>
        </div>
        """

    else:  # checks
        if diag_report is None:
            diag_report = run_workspace_diagnostics(project_scope)
        chk_rows = "".join(
            f'<div class="cx-chk-row"><div><strong>{esc_html(c["name"])}</strong><div class="cx-muted mono" style="font-size:11.5px;margin-top:2px;">{esc_html(c["detail"])}</div></div>'
            f'<span class="{"cx-st-ok" if c["status"]=="ok" else "cx-st-warn"}">{esc_html(c["status"].upper())}</span></div>'
            for c in diag_report["checks"]
        )
        build_btn = (
            f'<form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=checks" style="margin:0;">'
            f'<input type="hidden" name="action" value="run_project_build" />'
            f'<input type="hidden" name="project_scope" value="{esc_attr(project_scope)}" />'
            f'<button type="submit" class="cx-btn" style="width:100%;">Run npm build ({esc_html(project_scope)})</button></form>'
            if project_scope.startswith("public_html/")
            else ""
        )
        side_body = f"""
        <div class="cx-side-scroll">
          <div style="display:flex;gap:8px;margin-bottom:12px;">
            <form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=checks" style="flex:1;margin:0;">
              <input type="hidden" name="action" value="run_diagnostics" />
              <input type="hidden" name="project_scope" value="{esc_attr(project_scope)}" />
              <button type="submit" class="cx-btn cx-btn-accent" style="width:100%;">Run Bug &amp; Syntax Check</button>
            </form>
          </div>
          {f'<div style="margin-bottom:12px;">{build_btn}</div>' if build_btn else ''}
          <div style="display:grid;gap:8px;">{chk_rows}</div>
        </div>
        """

    side_toggle_href = (
        f"/ws-admin/ai-studio?tab={esc_attr(active_tab)}&scope={quote(project_scope)}"
        f"{f'&run={active_run_id}' if active_run_id else ''}"
        f"&side={'closed' if side_open else 'open'}&side_tab={esc_attr(side_tab)}"
    )

    side_drawer_html = ""
    if active_tab == "agent" and side_open:
        side_drawer_html = f"""
        <aside class="cx-right-panel" aria-label="Workspace Files and Changes">
          <div class="cx-right-tabs">
            <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&scope={quote(project_scope)}{f'&run={active_run_id}' if active_run_id else ''}" class="cx-right-tab{" is-active" if side_tab == "files" else ""}">Files</a>
            <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes&scope={quote(project_scope)}{f'&run={active_run_id}' if active_run_id else ''}" class="cx-right-tab{" is-active" if side_tab == "changes" else ""}">Changes</a>
            <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=checks&scope={quote(project_scope)}{f'&run={active_run_id}' if active_run_id else ''}" class="cx-right-tab{" is-active" if side_tab == "checks" else ""}">Checks</a>
          </div>
          {side_body}
        </aside>
        """

    # Main Workspace View
    if active_tab == "agent":
        if active_run is None:
            # Exact Codex Empty Canvas ("What should we build?")
            center_html = """
            <div class="cx-empty">
              <div class="cx-empty-icon" aria-hidden="true">
                <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#6b7280" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M12 3a6.5 6.5 0 0 0-6.5 6.5c0 2.3 1.1 4.2 2.8 5.4V17.5a2 2 0 0 0 2 2h3.4a2 2 0 0 0 2-2v-2.6c1.7-1.2 2.8-3.1 2.8-5.4A6.5 6.5 0 0 0 12 3Z"/>
                  <path d="M9.5 9.5l2 2-2 2M13 13.5h2"/>
                </svg>
              </div>
              <h1>What should we build?</h1>
            </div>
            """
        else:
            plan_steps = active_run.get("steps", [])
            done_st = sum(1 for s in plan_steps if str(s.get("status", "")).lower() in ("done", "completed"))
            tot_st = max(1, len(plan_steps))
            pct_st = int((done_st / tot_st) * 100) if plan_steps else 100

            plan_items_html = ""
            for st in plan_steps:
                st_status = str(st.get("status", "done")).lower()
                is_done = st_status in ("done", "completed")
                is_active = st_status in ("in_progress", "active")
                icon_border = "#34d399" if is_done else ("#60a5fa" if is_active else "#52525b")
                icon_bg = "rgba(52,211,153,0.12)" if is_done else ("rgba(96,165,250,0.12)" if is_active else "transparent")
                icon_color = "#34d399" if is_done else ("#60a5fa" if is_active else "#71717a")
                icon_char = "✓" if is_done else ("○" if is_active else "·")

                plan_items_html += (
                    f'<div style="display:flex;align-items:flex-start;gap:12px;">'
                    f'<span style="width:20px;height:20px;border-radius:50%;border:1.5px solid {icon_border};background:{icon_bg};'
                    f'display:inline-flex;align-items:center;justify-content:center;color:{icon_color};font-size:11px;font-weight:700;'
                    f'flex-shrink:0;margin-top:1px;">{icon_char}</span>'
                    f'<div style="min-width:0;flex:1;">'
                    f'<div style="font-size:13.5px;font-weight:600;color:#f4f4f5;">{esc_html(str(st.get("title", "")))}</div>'
                    f'<div style="font-size:12px;color:#9ca3af;margin-top:2px;">{esc_html(str(st.get("detail", "")))}</div>'
                    f'</div></div>'
                )

            plan_card_html = (
                f'<div style="background:#19191d;border:1px solid #28282e;border-radius:12px;padding:16px 18px;margin-bottom:14px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">'
                f'<span style="font-size:13px;font-weight:700;color:#f4f4f5;display:flex;align-items:center;gap:8px;">'
                f'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#60a5fa" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="3"/><polyline points="7 9 10 12 7 15"/></svg>'
                f'Execution Plan &amp; Progress</span>'
                f'<span class="mono" style="font-size:12px;color:#9ca3af;">{done_st} of {tot_st} completed</span></div>'
                f'<div class="cx-prog-track" style="margin-bottom:14px;"><div class="cx-prog-fill" style="width:{pct_st}%;"></div></div>'
                f'<div style="display:flex;flex-direction:column;gap:11px;">{plan_items_html}</div>'
                f'</div>'
            ) if plan_steps else ""

            edit_notice_card = ""
            if active_run.get("pending_edits"):
                pfiles = ", ".join(str(x.get("rel_path", "")) for x in active_run["pending_edits"])
                edit_notice_card = (
                    f'<div class="cx-inline-action">'
                    f'<span>Staged changes for <code class="mono">{esc_html(pfiles)}</code> — review in the right side panel.</span>'
                    f'<form method="post" action="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes" style="margin:0;">'
                    f'<input type="hidden" name="action" value="approve_run" />'
                    f'<input type="hidden" name="run_id" value="{int(active_run["id"])}" />'
                    f'<button type="submit" class="cx-btn cx-btn-accent">Approve &amp; Apply</button></form></div>'
                )

            center_html = f"""
            <div class="cx-thread">
              <div class="cx-msg-user">
                <div class="cx-muted" style="font-size:11.5px;margin-bottom:4px;">{esc_html(str(active_run.get('project_scope') or 'This computer'))}</div>
                <div style="color:#f4f4f5;font-size:14.5px;line-height:1.5;">{esc_html(str(active_run.get('prompt', '')))}</div>
              </div>

              {plan_card_html}

              <div class="cx-msg-assistant">{esc_html(str(active_run.get('reply', '')))}</div>
              {edit_notice_card}
            </div>
            """

        main_content_html = f"""
        <div class="cx-canvas-body">
          <div class="cx-canvas-main">
            <div class="cx-scroll">
              {alert_html}
              {center_html}
            </div>

            <div class="cx-composer-wrap">
              <form method="post" action="/ws-admin/ai-studio?tab=agent" class="cx-composer-stack" id="cx_main_form">
                <input type="hidden" name="action" value="run_agent" />
                <input type="hidden" name="session_id" value="{int(active_run.get('session_id') or active_run['id']) if active_run else 0}" />
                <div class="cx-composer-rail">
                  <span class="cx-rail-lbl">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>
                    This computer
                  </span>
                  <label class="cx-rail-select-wrap">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/></svg>
                    <select name="project_scope" class="cx-ghost-select" aria-label="Choose project">{project_opts}</select>
                  </label>
                </div>

                <div class="cx-composer-box">
                  <textarea id="cx_prompt_input" name="prompt" rows="2" class="cx-textarea" placeholder="Do anything"></textarea>
                  <div class="cx-composer-foot">
                    <div class="cx-foot-left">
                      <button type="button" class="cx-plus-btn" onclick="cxToggleQuickMenu(event)" title="Quick commands">+</button>
                      <select name="approval_mode" class="cx-ghost-select" aria-label="Approval mode">
                        <option value="ask" {"selected" if approval_mode == "ask" else ""}>Ask for approval</option>
                        <option value="auto" {"selected" if approval_mode == "auto" else ""}>Auto-Apply Edits</option>
                      </select>
                    </div>
                    <div class="cx-foot-right">
                      <select name="model_id" class="cx-ghost-select" aria-label="Model">
                        {_model_options(models, str(cfg['default_model']))}
                      </select>
                      <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&scope={quote(project_scope)}" class="cx-icon-subtle" title="Open side file editor">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/></svg>
                      </a>
                      <button type="submit" class="cx-send-btn" title="Send command">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>
                      </button>
                    </div>
                  </div>
                </div>

                <div id="cx_quick_menu" class="cx-popover" style="display:none;bottom:108px;left:14px;">
                  <button type="button" onclick="cxSetPrompt('সব ফাইলে কোনো বাগ বা এরর আছে কিনা চেক করে রিপোর্ট দাও')">Check all files for bugs &amp; errors</button>
                  <button type="button" onclick="cxSetPrompt('BiswaKosh প্রজেক্টে একটা নতুন ক্যালকুলেটর HTML পেজ তৈরি করো')">Create calculator HTML page in BiswaKosh</button>
                  <button type="button" onclick="cxSetPrompt('workshop/urls.py ফাইলটা পড়ে দেখাও')">Inspect workshop/urls.py</button>
                </div>
              </form>
            </div>
          </div>

          {side_drawer_html}
        </div>
        """

    elif active_tab == "models":
        model_rows = ""
        for m in models:
            st_lbl = '<span class="cx-st-ok">Ready</span>' if m.get("runtime_ready") else '<span class="cx-muted">Catalog</span>'
            btns = (
                f'<form method="post" action="/ws-admin/ai-studio?tab=models" style="display:inline-block;margin:0 4px 4px 0;">'
                f'<input type="hidden" name="action" value="set_default_model" />'
                f'<input type="hidden" name="model_id" value="{esc_attr(str(m["id"]))}" />'
                f'<input type="hidden" name="backend" value="{esc_attr(str(m.get("backend", "auto")))}" />'
                f'<button type="submit" class="cx-btn">Use</button></form>'
            )
            if m.get("ollama_tag"):
                btns += (
                    f'<form method="post" action="/ws-admin/ai-studio?tab=models" style="display:inline-block;margin:0 4px 4px 0;">'
                    f'<input type="hidden" name="action" value="pull_ollama" />'
                    f'<input type="hidden" name="ollama_tag" value="{esc_attr(str(m["ollama_tag"]))}" />'
                    f'<button type="submit" class="cx-btn">Pull Ollama</button></form>'
                )
            if m.get("gguf_url"):
                fname = str(m["gguf_url"]).split("/")[-1]
                btns += (
                    f'<form method="post" action="/ws-admin/ai-studio?tab=models" style="display:inline-block;margin:0 4px 4px 0;">'
                    f'<input type="hidden" name="action" value="download_gguf" />'
                    f'<input type="hidden" name="gguf_url" value="{esc_attr(str(m["gguf_url"]))}" />'
                    f'<input type="hidden" name="gguf_filename" value="{esc_attr(fname)}" />'
                    f'<button type="submit" class="cx-btn">GGUF</button></form>'
                )
            model_rows += f"""
            <tr>
              <td><strong>{esc_html(str(m['name']))}</strong><div class="cx-muted mono" style="font-size:11.5px;">{esc_html(str(m['family']))} · {esc_html(str(m['id']))}</div></td>
              <td class="cx-muted" style="font-size:12px;">{esc_html(str(m.get('params', '')))} · {esc_html(str(m.get('license', '')))}</td>
              <td>{st_lbl}</td>
              <td>{btns}</td>
            </tr>
            """
        main_content_html = f"""
        <div class="cx-scroll" style="padding:24px 28px;">
          {alert_html}
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
            <div>
              <h2 style="margin:0;font-size:19px;">Local &amp; Cloud Model Catalog</h2>
              <div class="cx-muted" style="font-size:13px;">Qwen3.6/Qwen3.5 large and small variants, Qwen Coder, installed Ollama models, and cloud open-weight models when enabled.</div>
            </div>
            <a href="/ws-admin/ai-studio?tab=agent&scope={quote(project_scope)}" class="cx-btn">← Back to BKCode</a>
          </div>
          <div class="cx-panel-card">
            <input type="search" class="cx-side-input" placeholder="Search model catalog (or use Ollama model tag below)" oninput="document.querySelectorAll('.cx-table tbody tr').forEach(r=>r.style.display=r.innerText.toLowerCase().includes(this.value.toLowerCase())?'':'none')" style="margin-bottom:12px;" />
            <table class="cx-table">
              <thead><tr><th>Model</th><th>Specs &amp; License</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>{model_rows}</tbody>
            </table>
            <form method="post" action="/ws-admin/ai-studio?tab=models" style="display:flex;gap:8px;margin-top:14px;">
              <input type="hidden" name="action" value="pull_ollama" />
              <input name="ollama_tag" class="cx-side-input mono" placeholder="Any Ollama tag, e.g. qwen3.6:27b or qwen3-coder:480b" required />
              <button type="submit" class="cx-btn cx-btn-accent">Install Model</button>
            </form>
            <div class="cx-muted" style="font-size:12px;margin-top:8px;">Model weights are downloaded only when you choose Install and stored under <code>BK Code/.models/ollama</code>. Download while online, then enable Strict Offline Mode for air-gapped inference.</div>
            <form method="post" action="/ws-admin/ai-studio?tab=models" style="margin-top:12px;">
              <input type="hidden" name="action" value="refresh_cloud_catalog" />
              <button type="submit" class="cx-btn">Refresh hosted model catalog</button>
            </form>
          </div>
        </div>
        """

    else:  # engines
        cloud_providers = provider_key_status()
        saved_team = cfg.get("model_team_members", [])
        if isinstance(saved_team, str):
            saved_team = [saved_team]
        saved_team_ids = {str(x) for x in saved_team}
        team_options = []
        for m in models:
            if not m.get("runtime_ready") or m.get("category") == "instant":
                continue
            member_id = str(m["id"])
            if m.get("backend") == "openai_local":
                member_id = f"openai_local/{member_id}"
            team_options.append(
                f'<option value="{esc_attr(member_id)}" {"selected" if member_id in saved_team_ids else ""}>'
                f'{esc_html(str(m["name"]))} · {esc_html(str(m.get("family", "model")))}</option>'
            )
        cloud_status_html = "".join(
            f'<tr><td>{esc_html(str(p["name"]))}</td><td><span class="{"cx-st-ok" if p["configured"] else "cx-muted"}">{"CONNECTED" if p["configured"] else "API KEY NEEDED"}</span></td><td class="mono cx-muted">{esc_html(str(p["api_key_env"]))}</td></tr>'
            for p in cloud_providers
        )
        eng_rows = "".join(
            f'<tr><td><strong>{esc_html(str(engines[k]["label"]))}</strong></td>'
            f'<td><span class="{"cx-st-ok" if engines[k].get("online") else "cx-muted"}">{"ONLINE" if engines[k].get("online") else ("READY" if engines[k].get("available") else "IDLE")}</span></td>'
            f'<td class="mono cx-muted" style="font-size:12px;">{esc_html(str(engines[k].get("url") or engines[k].get("note") or engines[k].get("binary") or ""))}</td></tr>'
            for k in ("offline_core", "openhands", "rea", "ollama", "openai_local", "llama_cpp_python", "transformers")
        )
        main_content_html = f"""
        <div class="cx-scroll" style="padding:24px 28px;">
          {alert_html}
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
            <h2 style="margin:0;font-size:19px;">Local AI Engines &amp; Settings</h2>
            <a href="/ws-admin/ai-studio?tab=agent&scope={quote(project_scope)}" class="cx-btn">← Back to BKCode</a>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;">
            <div class="cx-panel-card">
              <strong style="display:block;margin-bottom:10px;">Connected Local Runtimes</strong>
              <table class="cx-table"><tbody>{eng_rows}</tbody></table>
            </div>
            <form method="post" action="/ws-admin/ai-studio?tab=engines" class="cx-panel-card">
              <input type="hidden" name="action" value="save_ai_settings" />
              <strong style="display:block;margin-bottom:12px;">Runtime Endpoints</strong>
              <label class="cx-side-sec">Default Model</label>
              <select name="default_model" class="cx-side-input mono" style="margin-bottom:10px;">{_model_options(models, str(cfg['default_model']))}</select>
              <label class="cx-side-sec">Ollama Local URL</label>
              <input type="url" name="ollama_url" value="{esc_attr(str(cfg['ollama_url']))}" class="cx-side-input mono" style="margin-bottom:10px;" />
              <label class="cx-side-sec">OpenAI-Compatible Local URL</label>
              <input type="url" name="openai_local_url" value="{esc_attr(str(cfg['openai_local_url']))}" class="cx-side-input mono" style="margin-bottom:10px;" />
              <label style="display:flex;align-items:center;gap:8px;margin:8px 0 8px;font-size:12.5px;color:#cbd5e1;cursor:pointer;">
                <input type="hidden" name="cloud_enabled_present" value="1" />
                <input type="checkbox" name="cloud_enabled" value="1" {"checked" if cfg.get("cloud_enabled") else ""} /> Enable cloud model catalog/routing
              </label>
              <div class="cx-muted" style="font-size:12px;margin-bottom:10px;">Set a provider API key in the Workshop server environment, then restart Workshop. For a custom OpenAI-compatible provider also set BKCODE_CUSTOM_API_BASE_URL. Turn off strict offline mode to use hosted models. API keys are not stored in the database.</div>
              <div class="cx-muted" style="font-size:12px;margin-bottom:10px;">OpenRouter aggregates a large changing catalog. Optional provider API keys also enable catalogs/routing through Hugging Face, Together, Fireworks, DeepInfra, Groq, and Qwen Cloud. Model terms and availability depend on each upstream provider.</div>
              <input type="hidden" name="model_team_enabled_present" value="1" />
              <input type="hidden" name="model_team_members_present" value="1" />
              <label style="display:flex;align-items:center;gap:8px;margin:14px 0 8px;font-size:12.5px;color:#cbd5e1;cursor:pointer;">
                <input type="checkbox" name="model_team_enabled" value="1" {"checked" if cfg.get("model_team_enabled") else ""} /> Enable Model Team review
              </label>
              <label class="cx-side-sec">Reviewer models (choose up to two)</label>
              <select name="model_team_members" class="cx-side-input mono" multiple size="6" style="margin-bottom:8px;">{"".join(team_options)}</select>
              <div class="cx-muted" style="font-size:12px;margin-bottom:12px;">The selected primary model works with these reviewers, then synthesizes their feedback. If Workshop Offline Core is primary, the first available selected model leads. Only ready models appear. Cloud review sends prompts/code to those providers and may add API cost; local review stays on your machine. Team mode runs once at the start of each BK Code task.</div>
              <label style="display:flex;align-items:center;gap:8px;margin:8px 0 14px;font-size:12.5px;color:#cbd5e1;cursor:pointer;">
                <input type="checkbox" name="offline_only" value="1" {"checked" if cfg.get("offline_only") else ""} /> Strict Air-Gapped Offline Mode
              </label>
              <button type="submit" class="cx-btn cx-btn-accent">Save Settings</button>
            </form>
          </div>
          <div class="cx-panel-card" style="margin-top:16px;"><strong>Cloud provider connections</strong><table class="cx-table"><thead><tr><th>Provider</th><th>Status</th><th>Environment variable</th></tr></thead><tbody>{cloud_status_html}</tbody></table></div>
        </div>
        """

    is_popup = query.get("popup") == "1"
    initials = _user_initials(user)

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BKCode — Workshop Offline AI Studio</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --shell: #141416;
      --canvas: #1c1c1f;
      --surface: #232327;
      --border: #2a2a2f;
      --ink: #f4f4f5;
      --muted: #8e8e98;
      --accent: #3b82f6;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      height: 100vh;
      overflow: hidden;
      background: var(--shell);
      color: var(--ink);
      font-family: 'DM Sans', system-ui, -apple-system, sans-serif;
      display: flex;
      flex-direction: column;
    }}
    h1, h2, h3 {{ font-family: 'Plus Jakarta Sans', system-ui, sans-serif; }}
    .mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; font-variant-numeric: tabular-nums; }}
    .cx-trunc {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}

    /* Top Desktop Titlebar */
    .cx-menubar {{
      height: 38px;
      background: var(--shell);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 10px;
      flex-shrink: 0;
      user-select: none;
    }}
    .cx-menu-left {{ display: flex; align-items: center; gap: 4px; position: relative; }}
    .cx-win-ico {{
      width: 28px; height: 26px; border: none; background: transparent;
      color: #a1a1aa; border-radius: 6px; cursor: pointer;
      display: inline-flex; align-items: center; justify-content: center;
    }}
    .cx-win-ico:hover {{ background: #232327; color: #fff; }}
    .cx-menu-item {{
      border: none; background: transparent; color: #d4d4d8;
      font: inherit; font-size: 12.5px; padding: 4px 8px; border-radius: 5px; cursor: pointer;
    }}
    .cx-menu-item:hover {{ background: #232327; color: #fff; }}
    .cx-win-controls {{ display: flex; align-items: center; gap: 2px; }}
    .cx-win-ctrl {{
      width: 34px; height: 28px; border: none; background: transparent;
      color: #a1a1aa; cursor: pointer; border-radius: 6px; font-size: 13px;
      display: inline-flex; align-items: center; justify-content: center; text-decoration: none;
    }}
    .cx-win-ctrl:hover {{ background: #27272c; color: #fff; }}
    .cx-win-close:hover {{ background: #dc2626; color: #fff; }}

    /* App Body */
    .cx-frame {{
      flex: 1;
      min-height: 0;
      display: flex;
      padding: 0 8px 8px 0;
    }}

    /* Far-Left Vertical Icon Rail */
    .cx-rail {{
      width: 50px;
      flex-shrink: 0;
      background: var(--shell);
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 4px 0 10px;
      gap: 6px;
    }}
    .cx-rail-btn {{
      width: 34px; height: 34px; border-radius: 9px;
      display: inline-flex; align-items: center; justify-content: center;
      color: #9ca3af; text-decoration: none; border: none; background: transparent; cursor: pointer;
    }}
    .cx-rail-btn:hover {{ background: #222226; color: #f4f4f5; }}
    .cx-rail-btn.is-active {{ background: #2d2d32; color: #ffffff; }}
    .cx-avatar {{
      margin-top: auto;
      width: 28px; height: 28px; border-radius: 999px;
      background: #f59e0b; color: #18181b;
      font-size: 11px; font-weight: 800;
      display: inline-flex; align-items: center; justify-content: center;
    }}

    /* Second Column: Codex Sidebar */
    .cx-sidebar {{
      width: 244px;
      flex-shrink: 0;
      background: var(--shell);
      display: flex;
      flex-direction: column;
      padding: 4px 12px 6px 4px;
      gap: 12px;
      overflow-y: auto;
    }}
    .cx-sidebar.is-hidden {{ display: none; }}
    .cx-sb-head {{
      display: flex; align-items: center; justify-content: space-between;
      padding: 4px 6px 2px;
    }}
    .cx-brand-btn {{
      display: inline-flex; align-items: center; gap: 5px;
      background: transparent; border: none; color: #f4f4f5;
      font-family: 'Plus Jakarta Sans', sans-serif; font-size: 16px; font-weight: 700;
      cursor: pointer; padding: 2px 4px;
    }}
    .cx-sb-actions {{ display: flex; align-items: center; gap: 2px; }}
    .cx-new-link {{
      display: flex; align-items: center; gap: 8px;
      padding: 6px 8px; border-radius: 7px;
      color: #e4e4e7; text-decoration: none; font-size: 13px; font-weight: 500;
    }}
    .cx-new-link:hover {{ background: #212125; color: #fff; }}
    .cx-sec-title {{
      font-size: 12px; font-weight: 600; color: #9ca3af;
      padding: 2px 8px 4px;
    }}
    .cx-row {{
      display: flex; align-items: center; gap: 8px;
      padding: 6px 8px; border-radius: 7px;
      color: #d4d4d8; text-decoration: none; font-size: 12.5px;
    }}
    .cx-row:hover {{ background: #212125; color: #fff; }}
    .cx-row.is-active {{ background: #27272c; color: #fff; font-weight: 600; }}
    .cx-recent-row {{ display: flex; align-items: center; gap: 3px; padding: 2px 4px 2px 8px; border-radius: 7px; color: #d4d4d8; }}
    .cx-recent-row:hover, .cx-recent-row.is-active {{ background: #212125; color: #fff; }}
    .cx-recent-open {{ flex: 1; min-width: 0; color: inherit; text-decoration: none; font-size: 12.5px; padding: 4px 0; }}
    .cx-recent-delete-form {{ margin: 0; flex-shrink: 0; }}
    .cx-recent-delete {{ width: 22px; height: 22px; border: 0; border-radius: 5px; background: transparent; color: #a1a1aa; font-size: 17px; line-height: 1; cursor: pointer; opacity: 1; }}
    .cx-recent-delete:hover {{ background: #3f2429; color: #fda4af; }}
    .cx-row-ico {{ color: #8e8e98; flex-shrink: 0; }}
    .cx-empty-lbl {{ padding: 4px 8px; font-size: 12.5px; color: #71717a; }}

    /* Getting Started Bottom Card */
    .cx-start-card {{
      margin-top: auto;
      background: #19191c;
      border: 1px solid #28282d;
      border-radius: 12px;
      padding: 12px;
      font-size: 12.5px;
    }}
    .cx-start-head {{
      display: flex; justify-content: space-between; align-items: center;
      margin-bottom: 8px; font-weight: 600; color: #f4f4f5;
    }}
    .cx-prog-track {{
      height: 3px; background: #2c2c32; border-radius: 999px; overflow: hidden; margin-bottom: 10px;
    }}
    .cx-prog-fill {{ height: 100%; background: #60a5fa; border-radius: 999px; }}
    .cx-task-row {{
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
      padding: 5px 2px; color: #d4d4d8; text-decoration: none;
      background: transparent; border: none; width: 100%; font: inherit; font-size: 12px;
      text-align: left; cursor: pointer;
    }}
    .cx-task-row:hover {{ color: #fff; }}
    .cx-task-circle {{
      width: 14px; height: 14px; border-radius: 999px;
      border: 1.5px solid #52525b; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center;
    }}
    .cx-task-circle.is-done {{ border-color: #34d399; background: rgba(52,211,153,0.16); color: #34d399; font-size: 10px; }}

    /* Inset Rounded Main Workspace Container */
    .cx-workspace {{
      flex: 1;
      min-width: 0;
      background: var(--canvas);
      border: 1px solid var(--border);
      border-radius: 14px;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      position: relative;
    }}
    .cx-ws-topbar {{
      height: 46px;
      display: flex;
      align-items: center;
      justify-content: flex-end;
      padding: 0 14px;
      gap: 10px;
      flex-shrink: 0;
    }}
    .cx-plus-pill {{
      display: inline-flex; align-items: center; gap: 6px;
      background: #1f2e48; border: 1px solid #2b4269;
      color: #dbeafe; text-decoration: none;
      padding: 6px 13px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
    }}
    .cx-plus-pill:hover {{ background: #26395a; }}
    .cx-panel-btn {{
      width: 30px; height: 30px; border-radius: 8px;
      display: inline-flex; align-items: center; justify-content: center;
      color: #a1a1aa; text-decoration: none; border: 1px solid transparent;
    }}
    .cx-panel-btn:hover, .cx-panel-btn.is-active {{ background: #27272c; color: #fff; border-color: #35353c; }}

    .cx-canvas-body {{
      flex: 1;
      min-height: 0;
      display: flex;
    }}
    .cx-canvas-main {{
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}
    .cx-scroll {{
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 8px 24px 16px;
    }}
    .cx-empty {{
      min-height: 52vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      gap: 12px;
    }}
    .cx-empty h1 {{
      margin: 0;
      font-size: 31px;
      font-weight: 600;
      letter-spacing: -0.025em;
      color: #f4f4f5;
    }}

    /* Thread Output */
    .cx-thread {{ max-width: 780px; margin: 0 auto; display: grid; gap: 14px; }}
    .cx-msg-user {{
      background: #252529; border: 1px solid #323238;
      border-radius: 12px; padding: 12px 15px;
    }}
    .cx-trace-box {{
      background: #17171a; border: 1px solid #28282e;
      border-radius: 10px; padding: 10px 14px;
    }}
    .cx-trace-sum {{ cursor: pointer; font-size: 12.5px; font-weight: 600; color: #93c5fd; }}
    .cx-trace-list {{ margin-top: 8px; display: grid; gap: 6px; font-size: 12.5px; }}
    .cx-trace-item {{ display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; border-top: 1px solid #222227; padding-top: 5px; }}
    .cx-msg-assistant {{
      white-space: pre-wrap; font-size: 14px; line-height: 1.65; color: #e4e4e7;
      padding: 4px 2px;
    }}
    .cx-inline-action {{
      display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
      background: #1a212e; border: 1px solid #2d3e5e; border-radius: 10px; padding: 10px 14px; font-size: 13px;
    }}

    /* Exact 2-Tier Floating Bottom Composer */
    .cx-composer-wrap {{
      padding: 0 24px 22px;
      display: flex;
      justify-content: center;
      flex-shrink: 0;
    }}
    .cx-composer-stack {{
      width: 100%;
      max-width: 740px;
      position: relative;
    }}
    .cx-composer-rail {{
      margin: 0 12px;
      background: #18181b;
      border: 1px solid #2a2a30;
      border-bottom: none;
      border-radius: 12px 12px 0 0;
      padding: 8px 14px;
      display: flex;
      align-items: center;
      gap: 16px;
      font-size: 12.5px;
      color: #d4d4d8;
    }}
    .cx-rail-lbl, .cx-rail-select-wrap {{
      display: inline-flex; align-items: center; gap: 6px; color: #d4d4d8;
    }}
    .cx-composer-box {{
      background: #252528;
      border: 1px solid #35353a;
      border-radius: 16px;
      padding: 12px 14px 10px;
      box-shadow: 0 12px 30px rgba(0,0,0,0.35);
    }}
    .cx-textarea {{
      width: 100%;
      background: transparent;
      border: none;
      outline: none;
      resize: none;
      color: #f4f4f5;
      font: inherit;
      font-size: 14px;
      line-height: 1.45;
      min-height: 44px;
    }}
    .cx-textarea::placeholder {{ color: #71717a; }}
    .cx-composer-foot {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding-top: 6px;
    }}
    .cx-foot-left, .cx-foot-right {{ display: flex; align-items: center; gap: 10px; }}
    .cx-plus-btn {{
      width: 26px; height: 26px; border-radius: 999px; border: none;
      background: transparent; color: #a1a1aa; font-size: 19px; line-height: 1;
      cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
    }}
    .cx-plus-btn:hover {{ background: #323237; color: #fff; }}
    .cx-ghost-select {{
      background: transparent; color: #a1a1aa; border: none; outline: none;
      font: inherit; font-size: 12.5px; cursor: pointer; padding: 2px 4px;
    }}
    .cx-ghost-select option {{ background: #1e1e22; color: #f4f4f5; }}
    .cx-icon-subtle {{
      color: #8e8e98; display: inline-flex; align-items: center; justify-content: center;
      padding: 4px; border-radius: 6px; text-decoration: none;
    }}
    .cx-icon-subtle:hover {{ color: #fff; background: #323237; }}
    .cx-send-btn {{
      width: 30px; height: 30px; border-radius: 999px; border: none;
      background: #36507e; color: #dbeafe; cursor: pointer;
      display: inline-flex; align-items: center; justify-content: center;
    }}
    .cx-send-btn:hover {{ background: #3b82f6; color: #fff; }}

    /* Codex Right-Side File & Diff Inspector Drawer */
    .cx-right-panel {{
      width: 390px;
      flex-shrink: 0;
      border-left: 1px solid var(--border);
      background: #17171a;
      display: flex;
      flex-direction: column;
      min-height: 0;
    }}
    .cx-right-tabs {{
      display: flex;
      gap: 4px;
      padding: 8px 12px;
      border-bottom: 1px solid var(--border);
      flex-shrink: 0;
    }}
    .cx-right-tab {{
      color: var(--muted); text-decoration: none; font-size: 12.5px; font-weight: 500;
      padding: 5px 10px; border-radius: 7px;
    }}
    .cx-right-tab:hover {{ color: #fff; background: #232328; }}
    .cx-right-tab.is-active {{ color: #fff; background: #27272d; font-weight: 600; }}
    .cx-side-scroll {{ flex: 1; min-height: 0; overflow-y: auto; padding: 12px; }}
    .cx-side-files {{ flex: 1; min-height: 0; display: flex; flex-direction: column; }}
    .cx-file-list {{ flex: 1; min-height: 120px; overflow-y: auto; padding: 4px 8px; border-bottom: 1px solid var(--border); }}
    .cx-file-item {{
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      padding: 5px 8px; border-radius: 6px; text-decoration: none; color: #cbd5e1; font-size: 12px;
    }}
    .cx-file-item:hover {{ background: #222227; }}
    .cx-file-item.is-active {{ background: #2a2f3d; color: #fff; font-weight: 600; }}
    .cx-side-editor {{ padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; background: #141417; }}
    .cx-side-input {{
      width: 100%; background: #1c1c20; color: #f4f4f5; border: 1px solid #2e2e35;
      border-radius: 7px; padding: 6px 9px; font-size: 12px; outline: none;
    }}
    .cx-code-area {{
      width: 100%; background: #111114; color: #e4e4e7; border: 1px solid #2a2a30;
      border-radius: 7px; padding: 8px 10px; font-size: 11.5px; line-height: 1.5; outline: none; resize: vertical;
    }}
    .cx-side-banner {{
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      padding: 8px 10px; background: #1f1d16; border: 1px solid #52421d; border-radius: 8px; margin-bottom: 10px;
    }}
    .cx-diff-card {{ border: 1px solid #292930; border-radius: 8px; overflow: hidden; margin-bottom: 10px; background: #111114; }}
    .cx-diff-head {{
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      padding: 6px 10px; background: #1c1c21; border-bottom: 1px solid #292930; font-size: 12px;
    }}
    .cx-diff-stat {{ font-size: 10.5px; font-weight: 700; color: #fbbf24; }}
    .cx-diff-pre {{ margin: 0; padding: 8px; font-size: 11.5px; line-height: 1.45; overflow-x: auto; }}
    .cx-diff-meta {{ color: #9ca3af; font-weight: 600; }}
    .cx-diff-add {{ background: rgba(16,185,129,0.14); color: #6ee7b7; padding: 0 4px; }}
    .cx-diff-del {{ background: rgba(244,63,94,0.14); color: #fda4af; padding: 0 4px; }}
    .cx-diff-hunk {{ color: #60a5fa; }}
    .cx-diff-ctx {{ color: #a1a1aa; }}
    .cx-side-empty {{ padding: 14px; border: 1px dashed #2e2e36; border-radius: 8px; font-size: 12.5px; color: #9ca3af; line-height: 1.5; }}
    .cx-side-sec {{ display: block; font-size: 11px; font-weight: 600; color: #8e8e98; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 6px; }}
    .cx-hist-row {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 5px 0; border-bottom: 1px solid #232329; font-size: 12px; }}
    .cx-chk-row {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; padding: 9px 10px; border: 1px solid #28282f; border-radius: 8px; background: #1c1c20; font-size: 12.5px; }}

    /* Shared Buttons, Tables, Popovers */
    .cx-btn {{
      background: #27272d; color: #e4e4e7; border: 1px solid #35353d;
      border-radius: 7px; padding: 5px 11px; font-size: 12px; font-weight: 600;
      cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; justify-content: center;
    }}
    .cx-btn:hover {{ background: #32323a; }}
    .cx-btn-accent {{ background: #2563eb; border-color: #2563eb; color: #fff; }}
    .cx-btn-accent:hover {{ background: #1d4ed8; }}
    .cx-btn-xs {{
      background: #25252b; color: #d4d4d8; border: 1px solid #35353d;
      border-radius: 5px; padding: 2px 8px; font-size: 11px; cursor: pointer; text-decoration: none;
    }}
    .cx-panel-card {{ background: #18181b; border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; overflow-x: auto; }}
    .cx-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    .cx-table th, .cx-table td {{ padding: 9px 10px; border-bottom: 1px solid #25252b; text-align: left; }}
    .cx-popover {{
      position: absolute; background: #1e1e22; border: 1px solid #32323a;
      border-radius: 10px; padding: 6px; box-shadow: 0 16px 36px rgba(0,0,0,0.55);
      display: flex; flex-direction: column; gap: 2px; min-width: 220px; z-index: 80;
    }}
    .cx-popover button, .cx-popover a {{
      background: transparent; border: none; color: #e4e4e7; text-decoration: none;
      font: inherit; font-size: 12.5px; text-align: left; padding: 6px 10px; border-radius: 6px; cursor: pointer;
    }}
    .cx-popover button:hover, .cx-popover a:hover {{ background: #2b2b33; }}
    .cx-muted {{ color: var(--muted); }}
    .cx-st-ok {{ color: #34d399; font-weight: 700; font-size: 11.5px; }}
    .cx-st-warn {{ color: #fbbf24; font-weight: 700; font-size: 11.5px; }}
    .cx-alert {{ padding: 9px 12px; border-radius: 8px; margin: 4px auto 12px; max-width: 740px; font-size: 12.5px; }}
    .cx-alert-ok {{ background: rgba(16,185,129,0.13); border: 1px solid #059669; color: #6ee7b7; }}
    .cx-alert-err {{ background: rgba(244,63,94,0.13); border: 1px solid #e11d48; color: #fda4af; }}

    @media (max-width: 960px) {{
      .cx-right-panel {{ width: 310px; }}
    }}
    @media (max-width: 760px) {{
      .cx-sidebar, .cx-right-panel {{ display: none; }}
      .cx-frame {{ padding: 0 6px 6px; }}
    }}
  </style>
</head>
<body>
  <header class="cx-menubar">
    <div class="cx-menu-left">
      <button type="button" class="cx-win-ico" onclick="cxToggleSidebar()" title="Toggle sidebar">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9 3v18"/></svg>
      </button>
      <button type="button" class="cx-win-ico" onclick="history.back()" title="Back">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
      </button>
      <button type="button" class="cx-win-ico" onclick="history.forward()" title="Forward">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>
      </button>

      <button type="button" class="cx-menu-item" onclick="cxToggleMenu('cx_menu_file', event)">File</button>
      <button type="button" class="cx-menu-item" onclick="cxToggleMenu('cx_menu_edit', event)">Edit</button>
      <button type="button" class="cx-menu-item" onclick="cxToggleMenu('cx_menu_view', event)">View</button>
      <button type="button" class="cx-menu-item" onclick="cxToggleMenu('cx_menu_help', event)">Help</button>

      <div id="cx_menu_file" class="cx-popover" style="display:none;top:34px;left:96px;">
        <a href="/ws-admin/ai-studio?tab=agent&new=1&scope={quote(project_scope)}">New chat</a>
        <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&scope={quote(project_scope)}">Open workspace file...</a>
        <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=checks&scope={quote(project_scope)}">Run diagnostics &amp; build check</a>
        <button type="button" onclick="cxCloseWindow()">Exit / Close</button>
      </div>
      <div id="cx_menu_edit" class="cx-popover" style="display:none;top:34px;left:138px;">
        <button type="button" onclick="cxSetApproval('ask')">Ask for approval mode</button>
        <button type="button" onclick="cxSetApproval('auto')">Auto-Apply edits mode</button>
        <button type="button" onclick="cxSetPrompt('')">Clear prompt</button>
      </div>
      <div id="cx_menu_view" class="cx-popover" style="display:none;top:34px;left:180px;">
        <button type="button" onclick="cxToggleSidebar()">Toggle left sidebar</button>
        <a href="{esc_attr(side_toggle_href)}">Toggle right files/diff panel</a>
        <a href="/ws-admin/ai-studio?tab=models&scope={quote(project_scope)}">Open-Source Models hub</a>
        <a href="/ws-admin/ai-studio?tab=engines&scope={quote(project_scope)}">Local AI Engines</a>
      </div>
      <div id="cx_menu_help" class="cx-popover" style="display:none;top:34px;left:224px;">
        <button type="button" onclick="cxSetPrompt('সব ফাইলে কোনো বাগ বা এরর আছে কিনা চেক করে রিপোর্ট দাও')">Command: Check all bugs (Bengali)</button>
        <button type="button" onclick="cxSetPrompt('BiswaKosh প্রজেক্টে একটা নতুন ক্যালকুলেটর HTML পেজ তৈরি করো')">Command: Create page in BiswaKosh</button>
      </div>
    </div>

    <div class="cx-win-controls">
      <button type="button" class="cx-win-ctrl" onclick="cxCloseWindow()" title="Minimize">—</button>
      <a href="/ws-admin/ai-studio?tab={esc_attr(active_tab)}&scope={quote(project_scope)}" class="cx-win-ctrl" target="_top" title="Full window">□</a>
      <button type="button" class="cx-win-ctrl cx-win-close" onclick="cxCloseWindow()" title="Close">✕</button>
    </div>
  </header>

  <div class="cx-frame">
    <nav class="cx-rail" aria-label="Primary rail">
      <a href="/ws-admin/ai-studio?tab=agent&new=1&scope={quote(project_scope)}" class="cx-rail-btn{" is-active" if active_tab == "agent" and not side_open else ""}" title="BKCode Home">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M12 3.2 3.5 10v10a1 1 0 0 0 1 1h5v-6h5v6h5a1 1 0 0 0 1-1V10Z"/></svg>
      </a>
      <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=files&scope={quote(project_scope)}" class="cx-rail-btn{" is-active" if side_open and side_tab == "files" else ""}" title="Workspace Files &amp; Editor">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/></svg>
      </a>
      <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=checks&scope={quote(project_scope)}" class="cx-rail-btn{" is-active" if side_open and side_tab == "checks" else ""}" title="Bug &amp; Build Checks">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="m9 12 2 2 4-4"/></svg>
      </a>
      <a href="/ws-admin/ai-studio?tab=models&scope={quote(project_scope)}" class="cx-rail-btn{" is-active" if active_tab == "models" else ""}" title="Open-Source Models">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>
      </a>
      <a href="/ws-admin/ai-studio?tab=engines&scope={quote(project_scope)}" class="cx-rail-btn{" is-active" if active_tab == "engines" else ""}" title="Local Engines &amp; API">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
      </a>
      <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=changes&scope={quote(project_scope)}{f'&run={active_run_id}' if active_run_id else ''}" class="cx-rail-btn{" is-active" if side_open and side_tab == "changes" else ""}" title="File Diffs &amp; Rollback">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><circle cx="6" cy="18" r="2.5"/><path d="M6 8.5v7M8.5 6H15a3 3 0 0 1 3 3v6.5"/></svg>
      </a>

      <div class="cx-avatar" title="{esc_attr(str(user.get('display_name', 'Admin')))}">{esc_html(initials)}</div>
    </nav>

    <aside class="cx-sidebar" id="cx_sidebar">
      <div class="cx-sb-head">
        <button type="button" class="cx-brand-btn" onclick="cxToggleMenu('cx_menu_view', event)">
          <span>BKCode</span>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#8e8e98" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>
        </button>
        <div class="cx-sb-actions">
          <a href="/ws-admin/ai-studio?tab=agent&side=open&side_tab=checks&scope={quote(project_scope)}" class="cx-win-ico" title="Diagnostics">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
          </a>
          <button type="button" class="cx-win-ico" onclick="cxToggleSidebarSearch()" title="Search projects &amp; chats">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>
          </button>
        </div>
      </div>

      <div id="cx_sb_search_wrap" style="display:none;padding:0 6px;">
        <input type="text" oninput="cxFilterSidebar(this.value)" placeholder="Filter projects &amp; chats..." class="cx-side-input" />
      </div>

      <a href="/ws-admin/ai-studio?tab=agent&new=1&scope={quote(project_scope)}" class="cx-new-link">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
        <span>New chat</span>
      </a>

      <div>
        <div class="cx-sec-title">Projects</div>
        <div id="cx_sb_projects">{proj_links}</div>
      </div>

      <div>
        <div class="cx-sec-title">Recents</div>
        <div id="cx_sb_recents">{recent_links}</div>
      </div>

      {start_card_html}
    </aside>

    <main class="cx-workspace">
      <div class="cx-ws-topbar">
        <a href="/ws-admin/ai-studio?tab=models&scope={quote(project_scope)}" class="cx-plus-pill" title="Manage open-source offline models">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2Z"/></svg>
          <span>{esc_html(pill_label)}</span>
        </a>
        <a href="{esc_attr(side_toggle_href)}" class="cx-panel-btn{" is-active" if side_open else ""}" title="Toggle right-side Files &amp; Diffs panel">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/></svg>
        </a>
      </div>

      {main_content_html}
    </main>
  </div>

  <script>
    function cxCloseWindow() {{
      try {{
        if (window.parent && window.parent !== window) {{
          window.parent.postMessage('ws-close-ai-popup', '*');
          return;
        }}
      }} catch (e) {{}}
      window.location.href = '/ws-admin/app-studio';
    }}
    function cxToggleSidebar() {{
      var sb = document.getElementById('cx_sidebar');
      if (sb) sb.classList.toggle('is-hidden');
    }}
    function cxToggleSidebarSearch() {{
      var w = document.getElementById('cx_sb_search_wrap');
      if (!w) return;
      w.style.display = w.style.display === 'none' ? 'block' : 'none';
      var inp = w.querySelector('input');
      if (inp && w.style.display === 'block') inp.focus();
    }}
    function cxFilterSidebar(q) {{
      var low = (q || '').toLowerCase();
      document.querySelectorAll('#cx_sb_projects a, #cx_sb_recents .cx-recent-row').forEach(function(a) {{
        var s = a.getAttribute('data-search') || '';
        a.style.display = (!low || s.indexOf(low) !== -1) ? 'flex' : 'none';
      }});
    }}
    function cxFilterFiles(q) {{
      var low = (q || '').toLowerCase();
      document.querySelectorAll('#cx_file_list a').forEach(function(a) {{
        var p = a.getAttribute('data-fpath') || '';
        a.style.display = (!low || p.indexOf(low) !== -1) ? 'flex' : 'none';
      }});
    }}
    function cxSetPrompt(txt) {{
      var el = document.getElementById('cx_prompt_input');
      if (el) {{ el.value = txt; el.focus(); }}
      cxHidePopovers();
    }}
    function cxSetApproval(mode) {{
      var sel = document.querySelector('select[name="approval_mode"]');
      if (sel) sel.value = mode;
      cxHidePopovers();
    }}
    function cxHidePopovers() {{
      document.querySelectorAll('.cx-popover').forEach(function(p) {{ p.style.display = 'none'; }});
    }}
    function cxToggleMenu(id, ev) {{
      if (ev) ev.stopPropagation();
      var el = document.getElementById(id);
      if (!el) return;
      var wasOpen = el.style.display === 'flex';
      cxHidePopovers();
      el.style.display = wasOpen ? 'none' : 'flex';
    }}
    function cxToggleQuickMenu(ev) {{
      cxToggleMenu('cx_quick_menu', ev);
    }}
    document.addEventListener('click', function(ev) {{
      if (!ev.target.closest('.cx-popover')) cxHidePopovers();
    }});
    (function() {{
      var isPopup = {repr(is_popup)};
      var sid = {repr(user.get("_session_id", ""))};
      if (sid) {{
        try {{ sessionStorage.setItem("ws_sid", sid); }} catch (e) {{}}
      }} else {{
        try {{ sid = sessionStorage.getItem("ws_sid") || ""; }} catch (e) {{}}
      }}
      function appendParam(url, k, v) {{
        if (!url || url.indexOf(k + '=') !== -1) return url;
        return url + (url.indexOf('?') === -1 ? '?' : '&') + k + '=' + encodeURIComponent(v);
      }}
      document.querySelectorAll('a[href^="/ws-admin/ai-studio"]').forEach(function(a) {{
        if (a.getAttribute('target') === '_top') {{
          if (sid) a.setAttribute('href', appendParam(a.getAttribute('href'), 'ws_sid', sid));
          return;
        }}
        var href = a.getAttribute('href');
        if (isPopup) href = appendParam(href, 'popup', '1');
        if (sid) href = appendParam(href, 'ws_sid', sid);
        a.setAttribute('href', href);
      }});
      document.querySelectorAll('form').forEach(function(f) {{
        var act = f.getAttribute('action') || '';
        if (act.indexOf('/ws-admin/ai-studio') === 0) {{
          if (isPopup) act = appendParam(act, 'popup', '1');
          if (sid) act = appendParam(act, 'ws_sid', sid);
          f.setAttribute('action', act);
        }}
      }});
      var promptEl = document.getElementById('cx_prompt_input');
      if (promptEl) {{
        promptEl.addEventListener('keydown', function(ev) {{
          if (ev.key === 'Enter' && !ev.shiftKey) {{
            ev.preventDefault();
            if (promptEl.form) promptEl.form.submit();
          }}
        }});
      }}
    }})();
  </script>
</body>
</html>
"""
    return 200, "text/html; charset=utf-8", html_doc, {}
