"""
Workshop Core Updates & Settings -> Updates UI (`ws_admin/update_core.py`).
Python equivalent of `wp-admin/update-core.php`.

Provides transparent GitHub Release version checking, real-time update
notifications, repository/channel configuration, one-click GitHub installation,
manual ZIP package updates, and update/backup history.
"""

from __future__ import annotations

from typing import Any

import ws_config
from ws_admin.includes.class_ws_automatic_updater import (
    apply_github_update,
    apply_update_zip_bytes,
    get_update_history,
)
from ws_admin.templates import render_admin_shell
from ws_compat.plugin_engine import list_plugins
from ws_compat.theme_engine import list_themes
import json
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.telemetry import (
    fetch_github_adoption_metrics,
    get_telemetry_payload,
    get_telemetry_settings,
    save_telemetry_settings,
    send_telemetry_ping,
)
from ws_includes.update import (
    get_update_settings,
    save_update_settings,
    ws_version_check,
)


def handle_update_core(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    notice = ""
    error = ""
    update_info = ws_version_check(force=False)

    if method == "POST":
        action = str(form.get("action") or "").strip()
        if action == "check_updates":
            update_info = ws_version_check(force=True)
            if update_info.get("error"):
                error = f"Could not reach GitHub API: {update_info['error']}"
            elif update_info.get("has_update"):
                notice = f"New version available on GitHub: v{update_info['latest_version']}!"
            else:
                notice = f"Checked GitHub ({update_info['repo']}): Workshop {update_info['current_version']} is up to date."

        elif action == "save_update_settings":
            repo_in = str(form.get("github_repo") or "")
            auto_chk = bool(form.get("auto_check"))
            channel = str(form.get("channel") or "stable")
            ok_s, msg_s, _ = save_update_settings(repo_in, auto_chk, channel)
            if ok_s:
                update_info = ws_version_check(force=True)
                notice = msg_s
            else:
                error = msg_s

        elif action == "install_github_update":
            zip_url = str(form.get("zipball_url") or update_info.get("zipball_url") or "").strip()
            target_ver = str(form.get("target_version") or update_info.get("latest_version") or "").strip()
            if not zip_url:
                error = "No downloadable GitHub release archive URL found for this version."
            else:
                ok_u, msg_u, _ = apply_github_update(
                    zip_url,
                    target_version=target_ver,
                    repo=str(update_info.get("repo") or ""),
                )
                if ok_u:
                    notice = msg_u
                    update_info = ws_version_check(force=True)
                else:
                    error = msg_u

        elif action == "upload_update_zip":
            file_info = files.get("update_zip") if isinstance(files, dict) else None
            if not file_info or not file_info.get("data"):
                error = "Select a valid Workshop CMS release .zip archive to install."
            else:
                target_ver = str(form.get("manual_version") or "").strip()
                fname = str(file_info.get("filename") or "release.zip")
                ok_u, msg_u, _ = apply_update_zip_bytes(
                    file_info["data"],
                    target_version=target_ver,
                    source_label=f"Manual ZIP ({fname})",
                )
                if ok_u:
                    notice = msg_u
                    update_info = ws_version_check(force=True)
                else:
                    error = msg_u

        elif action == "save_telemetry":
            telem_enabled = bool(form.get("telemetry_enabled"))
            telem_url = str(form.get("telemetry_endpoint") or "")
            ok_t, msg_t, _ = save_telemetry_settings(telem_enabled, telem_url)
            if ok_t:
                notice = msg_t
            else:
                error = msg_t

        elif action == "test_telemetry_ping":
            ok_p, msg_p = send_telemetry_ping(force=True)
            if ok_p:
                notice = msg_p
            else:
                error = msg_p

    settings = get_update_settings()
    history = get_update_history()
    telem_settings = get_telemetry_settings()
    telem_payload = get_telemetry_payload()
    adoption = fetch_github_adoption_metrics(settings["github_repo"])
    cur_ver = str(update_info.get("current_version") or ws_config.WS_VERSION)
    latest_ver = str(update_info.get("latest_version") or cur_ver)
    has_update = bool(update_info.get("has_update"))
    release_name = str(update_info.get("release_name") or f"v{latest_ver}")
    release_notes = str(update_info.get("release_notes") or "").strip()
    published_at = str(update_info.get("published_at") or "").strip()
    checked_label = str(update_info.get("checked_label") or "Just now")
    html_url = str(update_info.get("html_url") or f"https://github.com/{settings['github_repo']}/releases")
    zipball_url = str(update_info.get("zipball_url") or "")
    api_err = str(update_info.get("error") or "")

    if has_update:
        status_banner = f"""
        <div class="ws-card" style="margin-bottom:20px;border-left:4px solid #d97706;background:#fffbeb;">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:16px;">
            <div>
              <div style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#b45309;margin-bottom:4px;">New GitHub Update Available</div>
              <h2 style="margin:0 0 6px;font-size:20px;color:#0f172a;">{esc_html(release_name)} (<span class="mono">v{esc_html(latest_ver)}</span>)</h2>
              <p style="margin:0;color:#475569;font-size:13.5px;">
                Installed: <strong class="mono">v{esc_html(cur_ver)}</strong> &rarr;
                Available: <strong class="mono">v{esc_html(latest_ver)}</strong>
                {f' &middot; Published {esc_html(published_at[:10])}' if published_at else ''}
              </p>
            </div>
            <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
              {f'''
              <form method="post" action="/ws-admin/update-core" style="margin:0;">
                <input type="hidden" name="action" value="install_github_update" />
                <input type="hidden" name="zipball_url" value="{esc_attr(zipball_url)}" />
                <input type="hidden" name="target_version" value="{esc_attr(latest_ver)}" />
                <button type="submit" class="ws-btn ws-btn-primary">Download &amp; Install v{esc_html(latest_ver)}</button>
              </form>
              ''' if zipball_url else ''}
              <a href="{esc_url(html_url)}" target="_blank" rel="noopener" class="ws-btn">View Release on GitHub &nearr;</a>
            </div>
          </div>
          {f'<div style="margin-top:14px;padding:12px 14px;background:#ffffff;border:1px solid #fde68a;border-radius:6px;white-space:pre-wrap;font-size:13px;color:#334155;">{esc_html(release_notes)}</div>' if release_notes else ''}
        </div>
        """
    else:
        err_note = f'<p style="color:#b91c1c;font-size:12.5px;margin:8px 0 0;">Last check note: {esc_html(api_err)}</p>' if api_err else ""
        status_banner = f"""
        <div class="ws-card" style="margin-bottom:20px;border-left:4px solid #15803d;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px;">
            <div>
              <h3 class="ws-card-title" style="border-bottom:none;padding-bottom:0;margin-bottom:6px;">You have the latest version of Workshop CMS.</h3>
              <p style="margin:0;color:#475569;">
                Current version: <strong class="mono">v{esc_html(cur_ver)}</strong>
                &middot; WordPress <span class="mono">{esc_html(ws_config.WS_COMPAT_WP_VERSION)}</span> compatibility layer
                &middot; Last checked: <span class="mono">{esc_html(checked_label)}</span>
              </p>
              {f'<p style="margin:6px 0 0;color:#64748b;font-size:12.5px;">{esc_html(release_notes)}</p>' if release_notes else ''}
              {err_note}
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <form method="post" action="/ws-admin/update-core" style="margin:0;">
                <input type="hidden" name="action" value="check_updates" />
                <button type="submit" class="ws-btn ws-btn-dark">Check GitHub Again</button>
              </form>
              <a href="{esc_url(html_url)}" target="_blank" rel="noopener" class="ws-btn">GitHub Releases &nearr;</a>
            </div>
          </div>
        </div>
        """

    history_rows = ""
    if history:
        for h in history:
            history_rows += f"""
            <tr>
              <td class="mono" style="font-size:12px;">{esc_html(str(h.get('time', '')))}</td>
              <td>{esc_html(str(h.get('source', 'GitHub')))}</td>
              <td class="mono">v{esc_html(str(h.get('from_version', '')))} &rarr; v{esc_html(str(h.get('to_version', '')))}</td>
              <td class="mono">{int(h.get('applied_files', 0))} updated / {int(h.get('backed_up_files', 0))} backed up</td>
              <td class="mono" style="font-size:12px;">{esc_html(str(h.get('backup_dir', '')))}</td>
            </tr>
            """
    else:
        history_rows = '<tr><td colspan="5" class="ws-muted">No updates have been applied on this installation yet.</td></tr>'

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Software Updates</h1>
        <div class="ws-muted">Automatic GitHub Release notifications and safe core package installation (preserving your database, config, media, themes, plugins, and <code>public_html</code>).</div>
      </div>
      <form method="post" action="/ws-admin/update-core" style="margin:0;">
        <input type="hidden" name="action" value="check_updates" />
        <button type="submit" class="ws-btn ws-btn-primary">Check for Updates</button>
      </form>
    </div>

    {status_banner}

    <div class="ws-grid-2" style="margin-bottom:20px;">
      <div class="ws-card">
        <h3 class="ws-card-title">GitHub Release Feed Configuration</h3>
        <form method="post" action="/ws-admin/update-core">
          <input type="hidden" name="action" value="save_update_settings" />
          <div class="ws-field">
            <label class="ws-label" for="github_repo">GitHub Repository (<code>owner/repo</code>)</label>
            <input id="github_repo" name="github_repo" type="text" class="ws-input mono" value="{esc_attr(settings['github_repo'])}" placeholder="biswakosh/Workshop" required />
            <div class="ws-muted" style="margin-top:4px;">Checks public GitHub Releases/Tags read-only. Zero user email, domain, or tracking data leaves your server.</div>
          </div>
          <div class="ws-field">
            <label class="ws-label" for="channel">Release Channel</label>
            <select id="channel" name="channel" class="ws-select">
              <option value="stable" {"selected" if settings['channel'] == 'stable' else ""}>Stable Releases (Recommended)</option>
              <option value="prerelease" {"selected" if settings['channel'] == 'prerelease' else ""}>Include Pre-Releases / Beta Tags</option>
            </select>
          </div>
          <div class="ws-field">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
              <input type="checkbox" name="auto_check" value="1" {"checked" if settings['auto_check'] else ""} />
              <span>Automatically check GitHub every 6 hours and show admin update notifications</span>
            </label>
          </div>
          <button type="submit" class="ws-btn ws-btn-dark">Save Update Source</button>
        </form>
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">Install Update Package Manually (.zip)</h3>
        <p class="ws-muted" style="margin-top:0;">Upload an official Workshop release ZIP downloaded from GitHub for offline or air-gapped servers. Core files are backed up to <code>ws-content/upgrade/</code> before applying.</p>
        <form method="post" action="/ws-admin/update-core" enctype="multipart/form-data">
          <input type="hidden" name="action" value="upload_update_zip" />
          <div class="ws-field">
            <label class="ws-label" for="update_zip">Release Archive (.zip)</label>
            <input id="update_zip" name="update_zip" type="file" accept=".zip" class="ws-input" required />
          </div>
          <div class="ws-field">
            <label class="ws-label" for="manual_version">Target Version Label (optional)</label>
            <input id="manual_version" name="manual_version" type="text" class="ws-input mono" placeholder="e.g. 1.1.0" />
          </div>
          <button type="submit" class="ws-btn">Upload &amp; Apply Update</button>
        </form>
      </div>
    </div>

    <div class="ws-grid-2" style="margin-bottom:20px;">
      <div class="ws-card">
        <h3 class="ws-card-title">Plugins ({len(list_plugins())})</h3>
        <p class="ws-muted" style="margin:0;">Installed plugins are active and preserved during core updates. <a href="/ws-admin/plugins" style="color:var(--ws-accent);font-weight:600;">Manage Plugins &rarr;</a></p>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Themes ({len(list_themes())})</h3>
        <p class="ws-muted" style="margin:0;">Active block &amp; classic themes remain untouched during core upgrades. <a href="/ws-admin/themes" style="color:var(--ws-accent);font-weight:600;">Manage Themes &rarr;</a></p>
      </div>
    </div>

    <div class="ws-card" style="margin-bottom:20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid var(--ws-border);">
        <h3 class="ws-card-title" style="margin:0;padding:0;border:none;">Project Adoption &amp; User Reach Metrics</h3>
        <a href="https://github.com/{esc_attr(settings['github_repo'])}/graphs/traffic" target="_blank" rel="noopener" class="ws-btn ws-btn-sm">GitHub Traffic &amp; Clones Insights &nearr;</a>
      </div>
      <p class="ws-muted" style="margin-top:0;">Track public community engagement, downloads, and interest from the official GitHub repository (<span class="mono">https://github.com/{esc_html(settings['github_repo'])}</span>):</p>
      <div class="ws-grid-4">
        <div style="background:#f8fafc;border:1px solid var(--ws-border);border-radius:8px;padding:14px 16px;">
          <div class="ws-muted" style="font-size:12px;font-weight:600;">Release Downloads</div>
          <div class="tabular-nums" style="font-size:24px;font-weight:800;color:#0f172a;margin-top:4px;">{adoption.get('total_release_downloads', 0):,}</div>
          <div class="ws-muted" style="font-size:11.5px;margin-top:2px;">Across all published release assets</div>
        </div>
        <div style="background:#f8fafc;border:1px solid var(--ws-border);border-radius:8px;padding:14px 16px;">
          <div class="ws-muted" style="font-size:12px;font-weight:600;">GitHub Stars</div>
          <div class="tabular-nums" style="font-size:24px;font-weight:800;color:#d97706;margin-top:4px;">{adoption.get('stars', 0):,}</div>
          <div class="ws-muted" style="font-size:11.5px;margin-top:2px;">Developers starring repository</div>
        </div>
        <div style="background:#f8fafc;border:1px solid var(--ws-border);border-radius:8px;padding:14px 16px;">
          <div class="ws-muted" style="font-size:12px;font-weight:600;">GitHub Forks</div>
          <div class="tabular-nums" style="font-size:24px;font-weight:800;color:#6366f1;margin-top:4px;">{adoption.get('forks', 0):,}</div>
          <div class="ws-muted" style="font-size:11.5px;margin-top:2px;">Independent deployed copies</div>
        </div>
        <div style="background:#f8fafc;border:1px solid var(--ws-border);border-radius:8px;padding:14px 16px;">
          <div class="ws-muted" style="font-size:12px;font-weight:600;">Active Releases</div>
          <div class="tabular-nums" style="font-size:24px;font-weight:800;color:#10b981;margin-top:4px;">{adoption.get('releases_count', 0)}</div>
          <div class="ws-muted" style="font-size:11.5px;margin-top:2px;">Tagged software versions</div>
        </div>
      </div>
      <div style="margin-top:14px;padding:12px 14px;background:#f1f5f9;border-radius:6px;font-size:12.5px;color:#475569;">
        <strong>How open-source maintainers track user counts:</strong> GitHub automatically logs every repository clone and visitor under <a href="https://github.com/{esc_attr(settings['github_repo'])}/graphs/traffic" target="_blank" rel="noopener" style="color:var(--ws-accent);font-weight:600;">Insights &rarr; Traffic &rarr; Clones</a>. Additionally, every release package download increments GitHub release asset counters.
      </div>
    </div>

    <div class="ws-grid-2" style="margin-bottom:20px;">
      <div class="ws-card">
        <h3 class="ws-card-title">Community Telemetry &amp; Usage Heartbeat (Opt-In)</h3>
        <p class="ws-muted" style="margin-top:0;">Open-source software standard (like WordPress, Ghost, and Nextcloud): users can voluntarily opt in to send an anonymous heartbeat ping to an author/community webhook to report active installation counts.</p>
        <form method="post" action="/ws-admin/update-core">
          <input type="hidden" name="action" value="save_telemetry" />
          <div class="ws-field">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
              <input type="checkbox" name="telemetry_enabled" value="1" {"checked" if telem_settings['enabled'] else ""} />
              <span style="font-weight:600;">Enable Anonymous Community Heartbeat (Opt-In)</span>
            </label>
            <div class="ws-muted" style="margin-top:4px;">Disabled by default. When enabled, sends an anonymous heartbeat ping with zero personal credentials, emails, or site contents.</div>
          </div>
          <div class="ws-field">
            <label class="ws-label" for="telemetry_endpoint">Heartbeat Webhook / Endpoint URL</label>
            <input id="telemetry_endpoint" name="telemetry_endpoint" type="url" class="ws-input mono" value="{esc_attr(telem_settings['endpoint_url'])}" placeholder="https://api.yourdomain.com/telemetry/ping" />
            <div class="ws-muted" style="margin-top:4px;">Your central server or webhook endpoint that receives JSON pings to count active installations.</div>
          </div>
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
            <button type="submit" class="ws-btn ws-btn-dark">Save Telemetry Settings</button>
            <span class="ws-muted">Status: <strong class="mono">{esc_html(telem_settings['last_ping_status'])}</strong></span>
          </div>
        </form>

        {f'''
        <form method="post" action="/ws-admin/update-core" style="margin-top:12px;">
          <input type="hidden" name="action" value="test_telemetry_ping" />
          <button type="submit" class="ws-btn ws-btn-sm">Send Test Heartbeat Ping</button>
        </form>
        ''' if telem_settings['endpoint_url'] else ''}
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">Transparent Payload Preview</h3>
        <p class="ws-muted" style="margin-top:0;">To ensure privacy compliance and trust, here is the exact anonymous JSON payload transmitted when enabled:</p>
        <pre class="mono" style="background:#0f172a;color:#38bdf8;padding:14px;border-radius:6px;font-size:12px;overflow-x:auto;margin:0;">{esc_html(json.dumps(telem_payload, indent=2))}</pre>
        <p class="ws-muted" style="margin:10px 0 0;font-size:12px;">Notice: No passwords, private database records, user emails, or secret keys are ever included.</p>
      </div>
    </div>

    <div class="ws-card">
      <h3 class="ws-card-title">Applied Updates &amp; Backup History</h3>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Source</th>
              <th>Version</th>
              <th>Files Changed</th>
              <th>Backup Location</th>
            </tr>
          </thead>
          <tbody>{history_rows}</tbody>
        </table>
      </div>
    </div>
    """

    return 200, "text/html; charset=utf-8", render_admin_shell(
        "Updates",
        "settings",
        body,
        current_user,
        notice=notice,
        error=error,
        active_submenu="updates",
    ), {}
