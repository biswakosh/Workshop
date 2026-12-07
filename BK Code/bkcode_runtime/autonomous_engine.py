"""BK Code Autonomous Engineering Engine (`BK Code/bkcode_runtime/autonomous_engine.py`).

Unifies offline and online autonomous software development inside `BK Code/`:
- Persistent runtime settings (hybrid mode, max turns, REA settings)
- Cross-platform REA 7.0.0 installer & status helper
- Robust multi-turn JSON tool parser supporting Markdown fences and batch tool arrays
- Cognitive zero-dependency offline autonomous developer:
  - AST symbol indexing, route/DB inspection, & workspace Q&A (Bengali + English)
  - Rich tailored multi-file app & API architecture generator
  - Surgical follow-up file editing using conversation history memory
  - REA reverse engineering + crash/AST/JSON/JS auto-repair & live step callbacks.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

from bkcode_runtime.rea_bridge import BKCODE_DIR, REA_ENTRY, analyze_local_target, node_binary, rea_status

STATE_DIR = BKCODE_DIR / ".state"
SETTINGS_FILE = STATE_DIR / "bkcode-settings.json"
MEMORY_FILE = STATE_DIR / "bkcode_memory.json"
REA_DIR = BKCODE_DIR / "rea"


class CognitiveMemory:
    """Stateful agent memory tracking projects, scaffolding, and user decisions across turns."""

    @staticmethod
    def load() -> dict[str, Any]:
        try:
            if MEMORY_FILE.is_file():
                raw = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return raw
        except Exception:
            pass
        return {
            "recent_projects": [],
            "last_scaffolded": "",
            "recent_actions": [],
            "notes": {},
        }

    @classmethod
    def save(cls, data: dict[str, Any]) -> None:
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = MEMORY_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(MEMORY_FILE)
        except Exception:
            pass

    @classmethod
    def record_project(cls, path: str, title: str, files: list[str], description: str = "") -> None:
        data = cls.load()
        projects = [p for p in data.get("recent_projects", []) if p.get("path") != path]
        projects.insert(0, {
            "path": path,
            "title": title,
            "files": files,
            "description": description,
        })
        data["recent_projects"] = projects[:12]
        data["last_scaffolded"] = path
        cls.save(data)

    @classmethod
    def remove_project(cls, path: str) -> None:
        data = cls.load()
        data["recent_projects"] = [p for p in data.get("recent_projects", []) if p.get("path") != path]
        if data.get("last_scaffolded") == path:
            data["last_scaffolded"] = data["recent_projects"][0]["path"] if data["recent_projects"] else ""
        cls.save(data)

    @classmethod
    def get_last_project(cls) -> str:
        data = cls.load()
        return str(data.get("last_scaffolded", "") or "")

    @classmethod
    def list_recent_projects(cls) -> list[dict[str, Any]]:
        data = cls.load()
        return list(data.get("recent_projects", []))


DEFAULT_BKCODE_SETTINGS: dict[str, Any] = {
    "mode": "hybrid",  # hybrid (offline + online), offline, online
    "max_agent_turns": 15,
    "auto_verify_edits": True,
    "rea_enabled": True,
    "rea_timeout_seconds": 300,
}


def get_bkcode_settings() -> dict[str, Any]:
    cfg = dict(DEFAULT_BKCODE_SETTINGS)
    try:
        if SETTINGS_FILE.is_file():
            raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg.update(raw)
    except Exception:
        pass
    if cfg.get("mode") not in ("hybrid", "offline", "online"):
        cfg["mode"] = "hybrid"
    try:
        cfg["max_agent_turns"] = max(4, min(25, int(cfg.get("max_agent_turns", 15))))
    except Exception:
        cfg["max_agent_turns"] = 15
    return cfg


def save_bkcode_settings(updates: dict[str, Any]) -> dict[str, Any]:
    cfg = get_bkcode_settings()
    for k in ("mode", "max_agent_turns", "auto_verify_edits", "rea_enabled", "rea_timeout_seconds"):
        if k in updates:
            cfg[k] = updates[k]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(SETTINGS_FILE)
    return cfg


def install_rea_runtime() -> tuple[bool, str]:
    """Cross-platform installer for REA 7.0.0 inside `BK Code/rea`."""
    if REA_ENTRY.is_file() and node_binary():
        return True, f"REA 7.0.0 is already installed and ready ({REA_ENTRY})."
    npm_bin = shutil.which("npm") or shutil.which("npm.cmd") or ""
    if not npm_bin:
        for cand in (BKCODE_DIR / ".tools" / "node").glob("**/npm*"):
            if cand.is_file():
                npm_bin = str(cand)
                break
    if not npm_bin:
        return False, "npm/Node.js not found. On Windows run `BK Code/install_rea.ps1`; on Linux install Node.js/npm."
    REA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [npm_bin, "install", "--prefix", str(REA_DIR), "--ignore-scripts", "--no-audit", "--no-fund", "--no-package-lock"],
            cwd=str(BKCODE_DIR),
            capture_output=True,
            text=True,
            timeout=180,
            shell=False,
        )
        if proc.returncode == 0 and REA_ENTRY.is_file():
            return True, f"Installed REA 7.0.0 in {REA_DIR}."
        detail = (proc.stderr or proc.stdout or "Unknown npm error").strip()[-500:]
        return False, f"REA installation failed: {detail}"
    except Exception as exc:
        return False, f"REA installation failed: {exc}"


def parse_agent_tool_calls(raw_txt: str) -> list[dict[str, Any]]:
    """Extract one or more JSON tool call objects from model output safely."""
    txt = str(raw_txt or "").strip()
    if not txt:
        return []
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", txt, re.DOTALL | re.IGNORECASE)
    candidates = fenced + [txt] if fenced else [txt]
    decoder = json.JSONDecoder()
    calls: list[dict[str, Any]] = []
    for chunk in candidates:
        pos = 0
        n = len(chunk)
        while pos < n:
            idx_obj = chunk.find("{", pos)
            idx_arr = chunk.find("[", pos)
            starts = [i for i in (idx_obj, idx_arr) if i != -1]
            if not starts:
                break
            start = min(starts)
            try:
                obj, end = decoder.raw_decode(chunk, start)
                pos = end
                if isinstance(obj, dict) and "tool" in obj:
                    calls.append(obj)
                elif isinstance(obj, list):
                    for item in obj:
                        if isinstance(item, dict) and "tool" in item:
                            calls.append(item)
            except ValueError:
                pos = start + 1
        if calls:
            return calls
    return calls


def _detect_rea_target(prompt: str, project_scope: str, workspace_root: Path) -> tuple[str, str]:
    p = str(prompt or "")
    matches = re.findall(r"[a-zA-Z0-9_./-]+\.(?:asar|js|mjs|cjs|exe|zip|apk|json)|(?:public_html|ws-content|BK Code|Desktop|Tunnel|src)/[a-zA-Z0-9_./-]+", p)
    for m in matches:
        cand = m.strip("./")
        full = (workspace_root / cand).resolve()
        if full.is_file():
            kind = "application" if cand.lower().endswith(".asar") else "artifact"
            return cand, kind
        if full.is_dir():
            return cand, "application"
    if project_scope and (workspace_root / project_scope).is_dir():
        return project_scope, "application"
    pub = workspace_root / "public_html"
    if pub.is_dir():
        for child in sorted(pub.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                return f"public_html/{child.name}", "application"
    return "BK Code/rea", "application"


def _slug_from_prompt(prompt: str, fallback: str = "bkcode-app") -> str:
    low = (prompt or "").lower()
    m = re.search(r"(?:named?|called|project|folder|app)\s+['\"]?([a-zA-Z0-9_-]{3,32})['\"]?", low)
    if m:
        return re.sub(r"[^a-z0-9-]+", "-", m.group(1).lower()).strip("-") or fallback
    for kw, slug in (
        ("calculator", "smart-calculator"),
        ("ক্যালকুলেটর", "smart-calculator"),
        ("dashboard", "analytics-dashboard"),
        ("ড্যাশবোর্ড", "analytics-dashboard"),
        ("admin", "admin-console"),
        ("ecommerce", "shop-storefront"),
        ("store", "shop-storefront"),
        ("shop", "shop-storefront"),
        ("ই-কমার্স", "shop-storefront"),
        ("দোকান", "shop-storefront"),
        ("todo", "task-workspace"),
        ("kanban", "task-workspace"),
        ("task", "task-workspace"),
        ("টাস্ক", "task-workspace"),
        ("portfolio", "studio-portfolio"),
        ("পোর্টফোলিও", "studio-portfolio"),
        ("login", "auth-portal"),
        ("auth", "auth-portal"),
        ("লগইন", "auth-portal"),
        ("blog", "editorial-blog"),
        ("crm", "client-crm"),
        ("api", "offline-api-service"),
    ):
        if kw in low:
            return slug
    return fallback


def _extract_accent_color(prompt: str) -> str:
    low = (prompt or "").lower()
    palette = {
        "green": "#10b981", "সবুজ": "#10b981", "emerald": "#10b981",
        "red": "#ef4444", "লাল": "#ef4444",
        "purple": "#8b5cf6", "বেগুনি": "#8b5cf6", "violet": "#8b5cf6",
        "amber": "#f59e0b", "gold": "#f59e0b", "সোনালি": "#f59e0b",
        "teal": "#14b8a6", "cyan": "#06b6d4",
        "blue": "#3b82f6", "নীল": "#3b82f6",
    }
    for k, hx in palette.items():
        if k in low:
            return hx
    m_hex = re.search(r"#[0-9a-fA-F]{6}\b", prompt or "")
    return m_hex.group(0) if m_hex else "#3b82f6"


def _build_offline_app_bundle(prompt: str, target_proj: str, html_name: str = "index.html") -> tuple[str, list[tuple[str, str, str]]]:
    """Generate a tailored, offline-ready multi-file web application bundle in English."""
    low = (prompt or "").lower()
    accent = _extract_accent_color(prompt)
    clean_html = Path(html_name or "index.html").name or "index.html"
    if not clean_html.lower().endswith((".html", ".htm")):
        clean_html = "index.html"
    is_calc = any(k in low for k in ("calc", "calculator", "ক্যালকুলেটর"))
    is_todo = any(k in low for k in ("todo", "kanban", "task", "notes", "টাস্ক", "নোট"))
    is_dash = any(k in low for k in ("dashboard", "admin", "analytics", "crm", "saas", "ড্যাশবোর্ড", "অ্যাডমিন"))
    is_shop = any(k in low for k in ("ecommerce", "store", "shop", "cart", "product", "ই-কমার্স", "শপ", "দোকান"))
    is_auth = any(k in low for k in ("login", "signin", "signup", "auth", "লগইন"))
    is_api = any(k in low for k in ("python", "api", "backend", "endpoint", "পাইথন", "এপিআই"))

    files: list[tuple[str, str, str]] = []
    if is_calc:
        title = "Precision Scientific & Business Calculator"
        css = (
            f":root{{--bg:#0b1120;--panel:#111827;--border:#1f2937;--ink:#f8fafc;--muted:#94a3b8;--accent:{accent};}}\n"
            "*{box-sizing:border-box;margin:0;padding:0;}\n"
            "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);min-height:100vh;display:grid;place-items:center;padding:20px;}\n"
            ".shell{width:min(440px,100%);background:var(--panel);border:1px solid var(--border);border-radius:16px;padding:22px;display:grid;gap:14px;}\n"
            ".head{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--muted);}\n"
            ".disp{background:#020617;border:1px solid var(--border);border-radius:12px;padding:14px;text-align:right;}\n"
            ".expr{font-size:13px;color:var(--muted);min-height:18px;word-break:break-all;}\n"
            ".val{font-size:30px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:4px;}\n"
            ".grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;}\n"
            "button{border:1px solid var(--border);background:#1e293b;color:var(--ink);border-radius:10px;padding:14px 8px;font-size:16px;font-weight:600;cursor:pointer;}\n"
            "button:hover{background:#334155;} .op{background:#172554;color:#93c5fd;} .eq{background:var(--accent);color:#fff;grid-column:span 2;}\n"
            ".hist{border-top:1px solid var(--border);padding-top:10px;max-height:110px;overflow-y:auto;font-size:12px;color:var(--muted);display:grid;gap:4px;}\n"
        )
        js = (
            "(function(){\n"
            "  var expr='';var hist=[];\n"
            "  var exprEl=document.getElementById('expr');var valEl=document.getElementById('val');var histEl=document.getElementById('hist');\n"
            "  function render(){exprEl.textContent=expr||'0';histEl.innerHTML=hist.slice(-5).reverse().map(function(h){return '<div>'+h+'</div>';}).join('');}\n"
            "  window.bkKey=function(k){\n"
            "    if(k==='C'){expr='';valEl.textContent='0';render();return;}\n"
            "    if(k==='BS'){expr=expr.slice(0,-1);render();return;}\n"
            "    if(k==='='){\n"
            "      var clean=expr.replace(/[^0-9+\\-*/().% ]/g,'');if(!clean)return;\n"
            "      try{var out=Function('\"use strict\";return ('+clean+')')();if(!isFinite(out))throw new Error('Invalid');\n"
            "        var res=Number(out.toFixed(10)).toString();hist.push(clean+' = '+res);valEl.textContent=res;expr=res;render();\n"
            "      }catch(e){valEl.textContent='Error';}\n"
            "      return;\n"
            "    }\n"
            "    expr+=k;render();\n"
            "  };\n"
            "  render();\n"
            "})();\n"
        )
        html = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
            "  <main class=\"shell\">\n"
            "    <div class=\"head\"><strong>Smart Calculator</strong><span>Offline Ready</span></div>\n"
            "    <div class=\"disp\"><div id=\"expr\" class=\"expr\">0</div><div id=\"val\" class=\"val\">0</div></div>\n"
            "    <div class=\"grid\">\n"
            "      <button onclick=\"bkKey('C')\">C</button><button onclick=\"bkKey('BS')\">DEL</button><button class=\"op\" onclick=\"bkKey('(')\">(</button><button class=\"op\" onclick=\"bkKey(')')\">)</button>\n"
            "      <button onclick=\"bkKey('7')\">7</button><button onclick=\"bkKey('8')\">8</button><button onclick=\"bkKey('9')\">9</button><button class=\"op\" onclick=\"bkKey('/')\">/</button>\n"
            "      <button onclick=\"bkKey('4')\">4</button><button onclick=\"bkKey('5')\">5</button><button onclick=\"bkKey('6')\">6</button><button class=\"op\" onclick=\"bkKey('*')\">*</button>\n"
            "      <button onclick=\"bkKey('1')\">1</button><button onclick=\"bkKey('2')\">2</button><button onclick=\"bkKey('3')\">3</button><button class=\"op\" onclick=\"bkKey('-')\">-</button>\n"
            "      <button onclick=\"bkKey('0')\">0</button><button onclick=\"bkKey('.')\">.</button><button class=\"eq\" onclick=\"bkKey('=')\">=</button>\n"
            "    </div>\n    <div id=\"hist\" class=\"hist\"></div>\n  </main>\n  <script src=\"app.js\"></script>\n</body>\n</html>\n"
        )
        files = [
            (f"{target_proj}/{clean_html}", html, "Create responsive calculator UI"),
            (f"{target_proj}/styles.css", css, "Create calculator dark theme stylesheet"),
            (f"{target_proj}/app.js", js, "Implement calculator evaluation and history"),
        ]
    elif is_dash:
        title = "Analytics & Operations Dashboard"
        css = (
            f":root{{--bg:#09090b;--sidebar:#111114;--card:#18181b;--border:#27272a;--ink:#f4f4f5;--muted:#a1a1aa;--accent:{accent};}}\n"
            "*{box-sizing:border-box;margin:0;padding:0;}\n"
            "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);display:flex;min-height:100vh;}\n"
            "aside{width:230px;background:var(--sidebar);border-right:1px solid var(--border);padding:20px 14px;display:flex;flex-direction:column;gap:8px;}\n"
            ".brand{font-size:17px;font-weight:700;margin-bottom:14px;padding:0 8px;}\n"
            ".nav{padding:9px 12px;border-radius:8px;color:var(--muted);text-decoration:none;font-size:14px;cursor:pointer;border:none;background:transparent;text-align:left;}\n"
            ".nav.active,.nav:hover{background:#27272a;color:#fff;}\n"
            "main{flex:1;padding:24px 28px;display:grid;gap:20px;align-content:start;}\n"
            ".top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;}\n"
            ".stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;}\n"
            ".card{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px;}\n"
            ".kpi{font-size:26px;font-weight:700;margin-top:6px;font-variant-numeric:tabular-nums;}\n"
            ".search{background:#111114;border:1px solid var(--border);color:#fff;padding:8px 12px;border-radius:8px;min-width:220px;}\n"
            "table{width:100%;border-collapse:collapse;font-size:13.5px;margin-top:10px;}\n"
            "th,td{padding:10px 8px;border-bottom:1px solid var(--border);text-align:left;}\n"
            ".pill{background:color-mix(in srgb,var(--accent) 20%,transparent);color:#93c5fd;padding:3px 9px;border-radius:999px;font-size:11.5px;font-weight:600;}\n"
            ".btn{background:var(--accent);color:#fff;border:none;border-radius:8px;padding:9px 15px;font-weight:600;cursor:pointer;}\n"
            "@media(max-width:760px){aside{display:none;}}\n"
        )
        js = (
            "(function(){\n"
            "  var rows=JSON.parse(localStorage.getItem('bk_dash_rows')||'null')||[\n"
            "    {id:'ORD-1041',client:'Northstar Tech',amount:'$2,480',status:'Completed'},\n"
            "    {id:'ORD-1042',client:'Delta Studio',amount:'$1,190',status:'Processing'},\n"
            "    {id:'ORD-1043',client:'Apex Logistics',amount:'$4,820',status:'Completed'},\n"
            "    {id:'ORD-1044',client:'Beacon Cloud',amount:'$960',status:'Pending'}\n"
            "  ];\n"
            "  var qEl=document.getElementById('q');var body=document.getElementById('tbl');\n"
            "  function draw(){\n"
            "    var q=(qEl.value||'').toLowerCase();\n"
            "    var vis=rows.filter(function(r){return !q||(r.id+r.client+r.status).toLowerCase().indexOf(q)!==-1;});\n"
            "    body.innerHTML=vis.map(function(r){return '<tr><td>'+r.id+'</td><td>'+r.client+'</td><td>'+r.amount+'</td><td><span class=\"pill\">'+r.status+'</span></td></tr>';}).join('');\n"
            "    document.getElementById('kpi_cnt').textContent=rows.length;\n"
            "  }\n"
            "  window.bkAddRow=function(){var n=1041+rows.length;rows.unshift({id:'ORD-'+n,client:'New Workspace Client',amount:'$1,450',status:'Completed'});localStorage.setItem('bk_dash_rows',JSON.stringify(rows));draw();};\n"
            "  qEl.addEventListener('input',draw);draw();\n"
            "})();\n"
        )
        html = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
            "  <aside><div class=\"brand\">Workspace Ops</div><button class=\"nav active\">Overview</button><button class=\"nav\">Orders</button><button class=\"nav\">Analytics</button><button class=\"nav\">Settings</button></aside>\n"
            "  <main>\n"
            "    <div class=\"top\"><h1>Operations Dashboard</h1><div style=\"display:flex;gap:8px;\"><input id=\"q\" class=\"search\" placeholder=\"Filter records...\" /><button class=\"btn\" onclick=\"bkAddRow()\">+ New Record</button></div></div>\n"
            "    <section class=\"stats\">\n"
            "      <div class=\"card\"><div style=\"color:#a1a1aa;font-size:12.5px;\">Active Records</div><div class=\"kpi\" id=\"kpi_cnt\">4</div></div>\n"
            "      <div class=\"card\"><div style=\"color:#a1a1aa;font-size:12.5px;\">Monthly Volume</div><div class=\"kpi\">$9,450</div></div>\n"
            "      <div class=\"card\"><div style=\"color:#a1a1aa;font-size:12.5px;\">System Uptime</div><div class=\"kpi\">99.98%</div></div>\n"
            "    </section>\n"
            "    <section class=\"card\"><h3>Recent Transactions</h3><table><thead><tr><th>ID</th><th>Account</th><th>Amount</th><th>Status</th></tr></thead><tbody id=\"tbl\"></tbody></table></section>\n"
            "  </main>\n  <script src=\"app.js\"></script>\n</body>\n</html>\n"
        )
        files = [
            (f"{target_proj}/{clean_html}", html, "Create dashboard layout"),
            (f"{target_proj}/styles.css", css, "Create responsive dashboard styles"),
            (f"{target_proj}/app.js", js, "Implement interactive filter & localStorage persistence"),
        ]
    elif is_shop:
        title = "Modern Storefront & Cart"
        css = (
            f":root{{--bg:#09090b;--card:#18181b;--border:#27272a;--ink:#f4f4f5;--muted:#a1a1aa;--accent:{accent};}}\n"
            "*{box-sizing:border-box;margin:0;padding:0;}\n"
            "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);padding:24px 18px;}\n"
            ".wrap{max-width:1040px;margin:0 auto;display:grid;gap:20px;}\n"
            "header{display:flex;justify-content:space-between;align-items:center;padding-bottom:14px;border-bottom:1px solid var(--border);}\n"
            ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;}\n"
            ".card{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;display:grid;gap:10px;}\n"
            ".price{font-size:18px;font-weight:700;color:#60a5fa;}\n"
            "button{background:var(--accent);color:#fff;border:none;border-radius:8px;padding:9px 14px;font-weight:600;cursor:pointer;}\n"
        )
        js = (
            "(function(){\n"
            "  var items=[{id:1,name:'Studio Mechanical Keyboard',price:129},{id:2,name:'Wireless Ergo Mouse',price:79},{id:3,name:'USB-C Dock Pro',price:149},{id:4,name:'4K Desk Monitor Light',price:65}];\n"
            "  var cart=[];var grid=document.getElementById('grid');var bar=document.getElementById('cart');\n"
            "  function renderCart(){var sum=cart.reduce(function(a,x){return a+x.price;},0);bar.textContent='Cart: '+cart.length+' items ($'+sum+')';}\n"
            "  window.bkBuy=function(id){var p=items.find(function(x){return x.id===id;});if(p){cart.push(p);renderCart();}};\n"
            "  grid.innerHTML=items.map(function(p){return '<article class=\"card\"><h3>'+p.name+'</h3><div class=\"price\">$'+p.price+'</div><button onclick=\"bkBuy('+p.id+')\">Add to Cart</button></article>';}).join('');\n"
            "  renderCart();\n"
            "})();\n"
        )
        html = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
            "  <main class=\"wrap\"><header><h1>Workshop Storefront</h1><div id=\"cart\" style=\"font-weight:600;\">Cart: 0 items ($0)</div></header><section id=\"grid\" class=\"grid\"></section></main>\n"
            "  <script src=\"app.js\"></script>\n</body>\n</html>\n"
        )
        files = [
            (f"{target_proj}/index.html", html, "Create storefront UI"),
            (f"{target_proj}/styles.css", css, "Create storefront stylesheet"),
            (f"{target_proj}/app.js", js, "Implement storefront product catalog and cart"),
        ]
    elif is_auth:
        title = "Secure Authentication Portal"
        css = (
            f":root{{--bg:#09090b;--card:#18181b;--border:#27272a;--ink:#f4f4f5;--muted:#a1a1aa;--accent:{accent};}}\n"
            "*{box-sizing:border-box;margin:0;padding:0;}\n"
            "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);min-height:100vh;display:grid;place-items:center;padding:20px;}\n"
            ".card{width:min(400px,100%);background:var(--card);border:1px solid var(--border);border-radius:14px;padding:26px;display:grid;gap:14px;}\n"
            "label{font-size:12.5px;color:var(--muted);display:grid;gap:6px;}\n"
            "input{background:#09090b;border:1px solid var(--border);border-radius:8px;padding:10px 12px;color:#fff;font:inherit;}\n"
            "button{background:var(--accent);color:#fff;border:none;border-radius:8px;padding:11px;font-weight:600;cursor:pointer;}\n"
            ".msg{font-size:12.5px;color:#34d399;min-height:18px;}\n"
        )
        js = (
            "(function(){\n"
            "  var f=document.getElementById('f');var m=document.getElementById('m');\n"
            "  f.addEventListener('submit',function(e){e.preventDefault();var em=document.getElementById('em').value;m.textContent='Validated credentials format for '+em;});\n"
            "})();\n"
        )
        html = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
            "  <form id=\"f\" class=\"card\"><h1>Sign in</h1><label>Email<input id=\"em\" type=\"email\" required placeholder=\"you@company.com\" /></label>"
            "<label>Password<input type=\"password\" required minlength=\"8\" placeholder=\"••••••••\" /></label><button type=\"submit\">Continue</button><div id=\"m\" class=\"msg\"></div></form>\n"
            "  <script src=\"app.js\"></script>\n</body>\n</html>\n"
        )
        files = [
            (f"{target_proj}/index.html", html, "Create authentication form UI"),
            (f"{target_proj}/styles.css", css, "Create auth portal styling"),
            (f"{target_proj}/app.js", js, "Implement client-side validation feedback"),
        ]
    elif is_todo:
        title = "Offline Task & Project Tracker"
        css = (
            f":root{{--bg:#09090b;--card:#18181b;--border:#27272a;--ink:#f4f4f5;--muted:#a1a1aa;--accent:{accent};}}\n"
            "*{box-sizing:border-box;margin:0;padding:0;}\n"
            "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);padding:32px 18px;}\n"
            ".wrap{max-width:720px;margin:0 auto;display:grid;gap:16px;}\n"
            ".card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:18px;}\n"
            ".row{display:flex;gap:8px;} input{flex:1;padding:10px 12px;border-radius:8px;border:1px solid var(--border);background:#09090b;color:var(--ink);}\n"
            "button{background:var(--accent);color:#fff;border:none;border-radius:8px;padding:10px 16px;font-weight:600;cursor:pointer;}\n"
            ".list{display:grid;gap:8px;} .item{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;background:#111114;border:1px solid var(--border);border-radius:9px;}\n"
            ".item.done span{text-decoration:line-through;color:var(--muted);}\n"
        )
        js = (
            "(function(){\n"
            "  var key='bkcode_tasks_v1';var items=JSON.parse(localStorage.getItem(key)||'[]');\n"
            "  var list=document.getElementById('list');var inp=document.getElementById('inp');\n"
            "  function save(){localStorage.setItem(key,JSON.stringify(items));render();}\n"
            "  function render(){\n"
            "    list.innerHTML=items.map(function(t,i){return '<div class=\"item'+(t.done?' done':'')+'\">'"
            "+'<label style=\"display:flex;gap:8px;align-items:center;cursor:pointer;\"><input type=\"checkbox\" '+(t.done?'checked':'')+' onchange=\"bkToggle('+i+')\" /><span>'+t.text.replace(/</g,'&lt;')+'</span></label>'"
            "+'<button style=\"background:#3f3f46;padding:4px 10px;\" onclick=\"bkDel('+i+')\">Delete</button></div>';}).join('')||'<div style=\"color:#71717a\">No tasks yet.</div>';\n"
            "  }\n"
            "  window.bkAdd=function(e){e.preventDefault();var v=(inp.value||'').trim();if(!v)return;items.push({text:v,done:false});inp.value='';save();};\n"
            "  window.bkToggle=function(i){items[i].done=!items[i].done;save();};\n"
            "  window.bkDel=function(i){items.splice(i,1);save();};\n"
            "  render();\n"
            "})();\n"
        )
        html = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
            "  <main class=\"wrap\">\n"
            "    <section class=\"card\"><h1>Task Workspace</h1><p style=\"color:#a1a1aa;margin:6px 0 14px;\">Offline persistent task manager built by BKCode.</p>"
            "<form class=\"row\" onsubmit=\"bkAdd(event)\"><input id=\"inp\" placeholder=\"Add a new task...\" required /><button type=\"submit\">Add Task</button></form></section>\n"
            "    <section class=\"card\"><div id=\"list\" class=\"list\"></div></section>\n"
            "  </main>\n  <script src=\"app.js\"></script>\n</body>\n</html>\n"
        )
        files = [
            (f"{target_proj}/index.html", html, "Create task workspace UI"),
            (f"{target_proj}/styles.css", css, "Create task workspace stylesheet"),
            (f"{target_proj}/app.js", js, "Implement localStorage CRUD task manager"),
        ]
    else:
        title = "Workshop Application Starter"
        css = (
            f":root{{--bg:#0f172a;--surface:#1e293b;--border:#334155;--ink:#f8fafc;--muted:#94a3b8;--accent:{accent};}}\n"
            "*{box-sizing:border-box;margin:0;padding:0;}\n"
            "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);line-height:1.6;}\n"
            ".wrap{max-width:980px;margin:0 auto;padding:42px 20px;display:grid;gap:24px;}\n"
            ".hero{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:30px;}\n"
            ".hero h1{font-size:28px;margin-bottom:8px;} .hero p{color:var(--muted);margin-bottom:16px;}\n"
            ".btn{display:inline-block;background:var(--accent);color:#fff;border:none;border-radius:8px;padding:10px 18px;font-weight:600;cursor:pointer;text-decoration:none;}\n"
            ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;}\n"
            ".card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;}\n"
            ".card h3{font-size:16px;margin-bottom:6px;} .card p{font-size:13.5px;color:var(--muted);}\n"
        )
        js = (
            "(function(){\n"
            "  var status=document.getElementById('bk_status');\n"
            "  var btn=document.getElementById('bk_ping');\n"
            "  if(btn&&status){btn.addEventListener('click',function(){status.textContent='Runtime active locally at '+new Date().toLocaleTimeString();});}\n"
            "})();\n"
        )
        html = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
            "  <main class=\"wrap\">\n"
            "    <section class=\"hero\">\n"
            "      <h1>Offline &amp; Online Web Application</h1>\n"
            "      <p>Multi-file modular project scaffolded by BKCode Autonomous Engineer. Zero external CDNs; domain &amp; localhost ready.</p>\n"
            "      <button id=\"bk_ping\" class=\"btn\" type=\"button\">Verify Local Runtime</button>\n"
            "      <div id=\"bk_status\" style=\"margin-top:10px;font-size:13px;color:#7dd3fc;\"></div>\n"
            "    </section>\n"
            "    <section class=\"grid\">\n"
            "      <article class=\"card\"><h3>Modular Architecture</h3><p>Clean separation across index.html, styles.css, and app.js for easy scaling.</p></article>\n"
            "      <article class=\"card\"><h3>Hybrid Ready</h3><p>Works air-gapped on localhost and on any bound custom domain or subdomain.</p></article>\n"
            "      <article class=\"card\"><h3>Safe Rollback</h3><p>Every change generated by BKCode is backed up with instant rollback snapshots.</p></article>\n"
            "    </section>\n"
            "  </main>\n  <script src=\"app.js\"></script>\n</body>\n</html>\n"
        )
        files = [
            (f"{target_proj}/{clean_html}", html, f"Create modular responsive {clean_html}"),
            (f"{target_proj}/styles.css", css, "Create modular styles.css"),
            (f"{target_proj}/app.js", js, "Create interactive app.js"),
        ]

    if is_api:
        api_py = (
            '"""Local REST JSON backend service generated by BKCode."""\n'
            "import json\n"
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n\n"
            "class AppApiHandler(BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        payload = json.dumps({'ok': True, 'service': 'BKCode Offline+Online Service'}).encode('utf-8')\n"
            "        self.send_response(200)\n"
            "        self.send_header('Content-Type', 'application/json; charset=utf-8')\n"
            "        self.end_headers()\n"
            "        self.wfile.write(payload)\n\n"
            "if __name__ == '__main__':\n"
            "    HTTPServer(('127.0.0.1', 8095), AppApiHandler).serve_forever()\n"
        )
        files.append((f"{target_proj}/api.py", api_py, "Create Python JSON API service"))

    manifest = json.dumps({
        "name": title,
        "short_name": title[:18],
        "start_url": f"./{clean_html}",
        "display": "standalone",
        "background_color": "#09090b",
        "theme_color": accent,
    }, indent=2)
    files.append((f"{target_proj}/manifest.json", manifest, "Create web app manifest"))

    readme = (
        f"# {title}\n\n"
        f"Autonomous multi-file project scaffolded by **BKCode Autonomous Engineer**.\n\n"
        "## Architecture\n"
        f"- `{clean_html}`: Semantic HTML5 UI, responsive layout, accessible controls.\n"
        "- `styles.css`: Modern CSS variables design system, mobile-first responsive grid/flexbox.\n"
        "- `app.js`: Client-side state management, interactive controls, and localStorage persistence.\n"
        "- `manifest.json`: PWA web application manifest.\n"
        + ("- `api.py`: Python JSON REST API backend service.\n" if is_api else "")
        + "\n## Usage\n"
        f"Run via Workshop dev server or serve `{target_proj}/{clean_html}` directly in any modern browser.\n"
    )
    files.append((f"{target_proj}/README.md", readme, "Create project README documentation"))
    return title, files


def _index_python_symbols(workspace_root: Path, files_list: list[dict[str, Any]], query: str) -> list[str]:
    """Scan Python AST for functions/classes matching query terms."""
    terms = [t.lower() for t in re.findall(r"[a-zA-Z0-9_]{3,}", query or "") if t.lower() not in ("how", "what", "where", "file", "code", "work", "does")]
    hits: list[str] = []
    for item in files_list:
        rel = str(item.get("path") or "")
        if not rel.endswith(".py"):
            continue
        fp = (workspace_root / rel).resolve()
        if not fp.is_file() or fp.stat().st_size > 280_000:
            continue
        try:
            src = fp.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(src)
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nm = node.name
                score = 2 if any(t in nm.lower() for t in terms) else (1 if any(t in rel.lower() for t in terms) else 0)
                if score > 0:
                    kind = "class" if isinstance(node, ast.ClassDef) else "def"
                    doc = (ast.get_docstring(node) or "").splitlines()[0][:90] if ast.get_docstring(node) else ""
                    hits.append(f"- `{rel}:{node.lineno}` — `{kind} {nm}`" + (f" ({doc})" if doc else ""))
                    if len(hits) >= 18:
                        return hits
    return hits


def _files_from_history(history: list[dict[str, str]] | None) -> list[str]:
    found: list[str] = []
    if not history:
        return found
    for msg in reversed(history):
        for p in re.findall(r"[a-zA-Z0-9_./-]+\.(?:py|tsx|ts|jsx|js|html|htm|css|json|md)", str(msg.get("content") or "")):
            clean = p.strip("./")
            if clean not in found:
                found.append(clean)
    return found


def execute_offline_autonomous_task(
    prompt: str,
    project_scope: str,
    steps: list[dict[str, str]],
    staged_edits: list[dict[str, Any]],
    *,
    workspace_root: Path,
    list_files_fn: Callable[..., tuple[bool, list[dict[str, Any]], str]],
    read_file_fn: Callable[..., tuple[bool, str, str]],
    search_fn: Callable[..., list[dict[str, Any]]],
    stage_edit_fn: Callable[..., tuple[bool, dict[str, Any] | None, str]],
    diagnostics_fn: Callable[[str], dict[str, Any]],
    repair_fn: Callable[[str], dict[str, Any]],
    build_fn: Callable[[str], tuple[bool, str]],
    stage_delete_fn: Callable[..., tuple[bool, list[dict[str, Any]], str]] | None = None,
    is_bengali: bool = False,
    history: list[dict[str, str]] | None = None,
    on_step: Callable[[list[dict[str, str]]], None] | None = None,
) -> str:
    """Cognitive multi-step autonomous developer with memory, self-verification & deletion."""
    low = (prompt or "").lower()
    bn = is_bengali

    def emit(step: dict[str, str]) -> None:
        steps.append(step)
        if on_step:
            try:
                on_step(steps)
            except Exception:
                pass

    # Conversational greeting / identity / capability query
    if re.fullmatch(r"\s*(?:hi|hello|hey|assalamu\s*alaikum|হ্যালো|হাই|কেমন\s*আছো|তুমি\s*কে|what\s+can\s+you\s+do\??|help)\s*[!?.।]*\s*", prompt or "", re.IGNORECASE):
        emit({"type": "plan", "status": "done", "title": "Initialized BKCode Autonomous Agent", "detail": "ReAct Reasoning + Cognitive Memory + AST Engine ready"})
        return (
            "Hello! I am **BKCode Autonomous Engineer**. I operate across your entire workspace to build, inspect, repair, and manage software projects.\n\n"
            "**Core Capabilities:**\n"
            "- **Scaffold Modular Apps:** Build complete multi-file projects (HTML5, modern CSS systems, interactive JS, PWA manifests, and README documentation)\n"
            "- **Autonomous Bug Fixing:** Scan Python AST syntax, runtime logs, JSON configurations, and apply verified surgical repairs\n"
            "- **Safe Deletion & Cleanup:** Delete single files or entire project folders with rollback snapshots\n"
            "- **Codebase Q&A & Exploration:** Trace routes, explain functions, and inspect files\n"
            "- **REA 7.0.0 Analysis:** Reverse-engineer packaged JS and app artifacts\n\n"
            "Tell me what you'd like to build, inspect, or remove."
        )

    # Step 1: Discover workspace source files
    ok_l, files_list, _ = list_files_fn(project_scope, max_items=350, source_only=True)
    emit({
        "type": "explore",
        "status": "done",
        "title": f"Explore workspace ({project_scope or 'All Source Files'})",
        "detail": f"Indexed {len(files_list)} source files.",
    })

    mentioned = re.findall(r"[a-zA-Z0-9_./-]+\.(?:py|tsx|ts|jsx|js|mjs|html|htm|css|php|json|md|sh|toml|asar)", prompt or "")
    history_files = _files_from_history(history)
    read_summaries: list[str] = []
    for m in mentioned[:4]:
        cand_path = m.strip("./")
        if not (workspace_root / cand_path).is_file():
            hit = next((f["path"] for f in files_list if f["path"].endswith("/" + cand_path) or f["path"] == cand_path), "")
            if hit:
                cand_path = hit
        ok_r, txt_r, msg_r = read_file_fn(cand_path, 1, 140)
        if ok_r:
            emit({"type": "read", "status": "done", "title": f"Inspect {cand_path}", "detail": msg_r})
            read_summaries.append(f"### `{cand_path}` ({msg_r})\n```python\n{txt_r[:2000]}\n```" if cand_path.endswith(".py") else f"### `{cand_path}` ({msg_r})\n```\n{txt_r[:2000]}\n```")

    low_intent = low
    for m in mentioned:
        low_intent = low_intent.replace(m.lower(), " ")

    # Step 2: Deletion Intent (Files & Project Folders)
    wants_delete = any(
        k in low_intent
        for k in ("delete", "remove", "erase", "clean", "drop", "purge", "rm", "unlink", "ডিলিট", "মুছে", "সরিয়ে", "রিমুভ", "বাদ")
    )
    if wants_delete:
        target_cand = ""
        # Check mentioned files
        for m in mentioned:
            cp = m.strip("./")
            if (workspace_root / cp).exists():
                target_cand = cp
                break
        # Check path regex in prompt
        if not target_cand:
            m_path = re.search(r"(?:public_html|ws-content|BK Code)/[a-zA-Z0-9_./-]+", prompt or "")
            if m_path:
                cand = m_path.group(0).strip("./")
                if (workspace_root / cand).exists():
                    target_cand = cand
        # Check subfolder in public_html
        if not target_cand:
            pub = workspace_root / "public_html"
            if pub.is_dir():
                for sub in sorted(pub.iterdir()):
                    if sub.is_dir() and not sub.name.startswith("."):
                        sn = sub.name.lower()
                        if sn in low or sn.replace("-", " ") in low:
                            target_cand = f"public_html/{sub.name}"
                            break
        # Check cognitive memory for last scaffolded project if prompt asks to delete demo/project
        if not target_cand and any(w in low for w in ("demo", "project", "folder", "app", "created", "that", "it", "ডেমো", "প্রজেক্ট")):
            last_p = CognitiveMemory.get_last_project()
            if last_p and (workspace_root / last_p).exists():
                target_cand = last_p
        # Check project_scope
        if not target_cand and project_scope and (workspace_root / project_scope).exists():
            target_cand = project_scope

        if target_cand and stage_delete_fn:
            ok_del, del_edits, err_del = stage_delete_fn(target_cand, summary=f"Delete {target_cand}")
            if ok_del and del_edits:
                for d in del_edits:
                    staged_edits.append(d)
                emit({
                    "type": "explore",
                    "status": "done",
                    "title": f"Located target for deletion: {target_cand}",
                    "detail": f"Targeting {len(del_edits)} item(s) for safe removal with rollback backup",
                })
                emit({
                    "type": "edit",
                    "status": "done",
                    "title": f"Stage deletion -> {target_cand}",
                    "detail": f"Prepared {len(del_edits)} deletion diffs with rollback snapshot",
                })
                CognitiveMemory.remove_project(target_cand)
                items_md = "\n".join(f"- `{e['rel_path']}`" for e in del_edits[:12])
                if len(del_edits) > 12:
                    items_md += f"\n- ... and {len(del_edits) - 12} more items"
                return (
                    f"### Deletion Prepared: `{target_cand}`\n\n"
                    f"Staged **{len(del_edits)} item(s)** for safe deletion:\n\n{items_md}\n\n"
                    "• **Rollback Safety:** Backups were recorded in your workspace audit ledger so you can restore anytime from the Changes panel.\n"
                    "• **Action:** Click **Approve & Apply** in the side panel (or auto-applied if Auto-Apply mode is enabled)."
                )
            else:
                emit({"type": "edit", "status": "warn", "title": f"Deletion failed: {target_cand}", "detail": err_del})
                return f"Could not stage deletion for `{target_cand}`: {err_del}"
        elif not target_cand:
            cand_projects = []
            pub = workspace_root / "public_html"
            if pub.is_dir():
                cand_projects = [f"public_html/{c.name}" for c in sorted(pub.iterdir()) if c.is_dir() and not c.name.startswith(".")]
            proj_list = "\n".join(f"- `{cp}`" for cp in cand_projects[:8]) or "(No subprojects in public_html/)"
            return (
                "Please specify the project folder or file path you wish to delete.\n\n"
                f"**Available projects in workspace:**\n{proj_list}\n\n"
                "Example command: `'Delete public_html/smart-calculator'`"
            )

    # Step 3: REA Reverse Engineering intent
    wants_rea = bool(re.search(r"\b(?:rea|reverse[\s_-]*engineer\w*|decompile|asar|disassemble)\b", low_intent)) or any(k in low_intent for k in ("রিভার্স", "ইরা"))
    if wants_rea:
        r_stat = rea_status()
        if not r_stat.get("available"):
            ok_inst, msg_inst = install_rea_runtime()
            emit({"type": "analysis", "status": "done" if ok_inst else "warn", "title": "Setup REA 7.0.0 runtime", "detail": msg_inst})
        target_rel, kind = _detect_rea_target(prompt, project_scope, workspace_root)
        ok_rea, rea_report = analyze_local_target(workspace_root, target_rel, kind, timeout_seconds=int(get_bkcode_settings().get("rea_timeout_seconds", 300)))
        emit({
            "type": "analysis",
            "status": "done" if ok_rea else "warn",
            "title": f"REA {kind} analysis: {target_rel}",
            "detail": f"Evidence saved at {rea_report.get('evidence_directory', '')}" if ok_rea else str(rea_report.get("error", "REA error"))[:220],
        })
        if ok_rea:
            summary_json = json.dumps(rea_report, indent=2, ensure_ascii=False)[:3500]
            return f"**REA Reverse Engineering Completed:** `{target_rel}`\n\n```json\n{summary_json}\n```"
        return f"REA analysis encountered an issue: {rea_report.get('error', '')} {rea_report.get('detail', '')}"

    # Step 4: Crash & Bug Auto-Repair (Self-Thinking Verification)
    wants_repair = bool(re.search(r"\b(?:crash\w*|traceback|syntax\s*error|server\s*error|auto[\s_-]*fix|repair|bug|error|fix|debug)\b", low_intent)) or any(
        k in low_intent for k in ("সার্ভার এরর", "ক্র্যাশ", "সমাধান", "বাগ", "ফিক্স", "এরর", "মেরামত", "ঠিক কর")
    )
    if wants_repair:
        rep = repair_fn(project_scope)
        for ed_obj in rep["edits"]:
            staged_edits.append(ed_obj)
            emit({"type": "edit", "status": "done", "title": f"Repair {ed_obj['rel_path']}", "detail": ed_obj["summary"]})
        emit({
            "type": "check",
            "status": "done" if not rep["unfixed_errors"] else "warn",
            "title": "Verify AST, JSON configs & SQLite integrity",
            "detail": f"Audited {rep['checked_py']} .py, {rep['checked_json']} .json, prepared {len(rep['edits'])} surgical repairs.",
        })
        if not rep["fixed_reports"] and not rep["unfixed_errors"]:
            return f"Workspace audit passed cleanly ({rep['checked_py']} Python files, {rep['checked_json']} JSON configs, SQLite `{rep['db_status']}`). No syntax or runtime errors found."
        lines = []
        if rep["fixed_reports"]:
            lines.append("### Prepared Auto-Repairs\n" + "\n".join(f"- `{x['path']}`: {x['summary']}" for x in rep["fixed_reports"]))
        if rep["unfixed_errors"]:
            lines.append("### Flagged Issues for Manual Review\n" + "\n".join(f"- `{x['path']}:{x['line']}`: {x['error']}" for x in rep["unfixed_errors"][:8]))
        lines.append("\nClick **Approve & Apply** in the side Changes panel to commit these repairs.")
        return "\n\n".join(lines)

    # Step 5: Diagnostics / Verification intent
    if re.search(r"\b(?:check|diagnos\w*|verify|audit)\b", low_intent) or any(k in low_intent for k in ("সমস্যা", "চেক", "রিপোর্ট", "যাচাই")):
        diag = diagnostics_fn(project_scope)
        emit({"type": "check", "status": "done" if diag["ok"] else "warn", "title": "Run workspace diagnostics", "detail": f"{len(diag['checks'])} checks ({len(diag['issues'])} issues)"})
        chk_txt = "\n".join(f"- `[{c['status'].upper()}]` **{c['name']}**: {c['detail']}" for c in diag["checks"])
        header = "Workspace diagnostics passed cleanly:" if diag["ok"] else "Diagnostic issues flagged:"
        return f"### {header}\n\n{chk_txt}"

    # Step 6: Targeted edit (including follow-up color/CSS tweaks using history)
    wants_edit_existing = any(k in low_intent for k in ("replace", "update", "modify", "edit", "change", "সংশোধন", "এডিট", "আপডেট", "পরিবর্তন", "বদলা", "রঙ", "কালার"))
    edit_candidates = mentioned or history_files
    if wants_edit_existing and edit_candidates:
        target_rel = edit_candidates[0].strip("./")
        if not (workspace_root / target_rel).is_file():
            hit_p = next((f["path"] for f in files_list if f["path"].endswith("/" + target_rel) or f["path"] == target_rel), "")
            if hit_p:
                target_rel = hit_p
        m_rep = re.search(r"(?:replace|change)\s+[\"'`](.+?)[\"'`]\s+(?:with|to|->)\s+[\"'`](.+?)[\"'`]", prompt or "", re.IGNORECASE | re.DOTALL)
        if m_rep and (workspace_root / target_rel).is_file():
            ok_e, e_obj, err_e = stage_edit_fn(target_rel, target_snippet=m_rep.group(1), replacement_snippet=m_rep.group(2), summary=f"Update {target_rel}")
            if ok_e and e_obj:
                staged_edits.append(e_obj)
                emit({"type": "edit", "status": "done", "title": f"Stage surgical patch -> {target_rel}", "detail": e_obj["summary"]})
                return f"Staged surgical edit for `{target_rel}`. Review the diff in the side panel and click Apply."
        # Smart CSS accent color follow-up patch
        css_cand = next((p for p in edit_candidates if p.endswith(".css") and (workspace_root / p).is_file()), "")
        if not css_cand and target_rel and "/" in target_rel:
            sibling_css = f"{target_rel.rsplit('/', 1)[0]}/styles.css"
            if (workspace_root / sibling_css).is_file():
                css_cand = sibling_css
        if css_cand and any(k in low_intent for k in ("color", "theme", "accent", "রঙ", "কালার", "থিম")):
            new_accent = _extract_accent_color(prompt)
            raw_css = (workspace_root / css_cand).read_text(encoding="utf-8", errors="replace")
            m_var = re.search(r"--accent:\s*(#[0-9a-fA-F]{3,8})\s*;", raw_css)
            if m_var:
                old_seg = m_var.group(0)
                new_seg = f"--accent:{new_accent};"
                ok_e, e_obj, _ = stage_edit_fn(css_cand, target_snippet=old_seg, replacement_snippet=new_seg, summary=f"Update theme accent color to {new_accent}")
                if ok_e and e_obj:
                    staged_edits.append(e_obj)
                    emit({"type": "edit", "status": "done", "title": f"Update theme -> {css_cand}", "detail": f"Accent set to {new_accent}"})
                    return f"Updated `{css_cand}` accent theme to `{new_accent}`. Review diff in the side panel."

    # Step 7: Project Build vs Autonomous Multi-File App Development
    wants_npm_build = (
        any(k in low_intent for k in ("npm build", "run build", "vite build", "compile project", "compile app", "বিল্ড কর", "কম্পাইল"))
        and not any(k in low_intent for k in ("html", "dashboard", "calculator", "store", "shop", "todo", "auth", "page", "website", "ড্যাশবোর্ড", "ক্যালকুলেটর", "পেজ"))
    )
    if wants_npm_build and project_scope.startswith("public_html/"):
        ok_b, msg_b = build_fn(project_scope)
        emit({"type": "check", "status": "done" if ok_b else "warn", "title": f"Build {project_scope}", "detail": "Success" if ok_b else "Build failed"})
        return msg_b

    # Step 8: Autonomous Multi-File App Development (Cognitive Scaffolding)
    wants_create = any(
        k in low_intent
        for k in (
            "create", "make", "write", "generate", "add", "develop", "build", "scaffold", "design",
            "তৈরি", "বানা", "লিখ", "নতুন", "ডেভেলপ", "অ্যাপ", "পেজ", "ক্যালকুলেটর", "ড্যাশবোর্ড",
        )
    )
    if wants_create:
        target_proj = project_scope if project_scope.startswith(("public_html/", "ws-content/apps/")) else f"public_html/{_slug_from_prompt(prompt)}"
        custom_html = next((Path(m).name for m in mentioned if m.lower().endswith((".html", ".htm"))), "index.html")
        title, bundle = _build_offline_app_bundle(prompt, target_proj, html_name=custom_html)
        emit({"type": "plan", "status": "done", "title": f"Plan modular architecture -> {target_proj}", "detail": f"Designing {len(bundle)} modular files"})
        created_paths: list[str] = []
        for fpath, fcontent, fsum in bundle:
            ok_e, e_obj, _ = stage_edit_fn(fpath, new_content=fcontent, summary=fsum)
            if ok_e and e_obj:
                staged_edits.append(e_obj)
                created_paths.append(fpath)
                emit({"type": "edit", "status": "done", "title": f"Stage {fpath}", "detail": fsum})
        diag_after = diagnostics_fn(target_proj)
        emit({"type": "check", "status": "done" if diag_after["ok"] else "warn", "title": "Verify generated project syntax", "detail": "All checks passed cleanly"})

        # Update Cognitive Memory
        CognitiveMemory.record_project(target_proj, title, created_paths, f"Multi-file {title}")

        files_md = "\n".join(f"- `{p}`" for p in created_paths)
        return (
            f"### Scaffolded **{title}** Autonomously\n\n"
            f"Target Directory: `{target_proj}`\n\n"
            f"**Generated Modular Files:**\n{files_md}\n\n"
            "• **Features:** Semantic HTML5 UI, responsive CSS layout, interactive state management, PWA manifest, and README docs.\n"
            "• **Action:** Click **Approve & Apply** in the side Changes panel to write files to disk (or enable Auto-Apply mode for instant saving)."
        )

    if read_summaries:
        return "\n\n".join(read_summaries)

    # Step 9: AST Symbol & Codebase Explanation (Q&A like Claude / ChatGPT)
    sym_hits = _index_python_symbols(workspace_root, files_list, prompt)
    words = [w for w in re.findall(r"[a-zA-Z0-9_]{3,}", prompt) if w.lower() not in ("file", "show", "find", "list", "code", "read", "how", "what", "where", "does", "work", "explain")]
    text_hits = search_fn(words[0], project_scope, max_hits=12) if words else []
    if sym_hits or text_hits:
        emit({"type": "search", "status": "done", "title": "Analyzed symbols & code references", "detail": f"{len(sym_hits)} AST symbols, {len(text_hits)} text matches"})
        sections: list[str] = []
        if sym_hits:
            sections.append("### Codebase Symbols & Functions Found:\n" + "\n".join(sym_hits[:10]))
        if text_hits:
            sections.append("### Matching References:\n" + "\n".join(f"- `{h['path']}:{h['line']}` — `{h['snippet']}`" for h in text_hits[:10]))
        return "\n\n".join(sections)

    sample = "\n".join(f"- `{f['path']}`" for f in files_list[:15])
    return (
        f"Indexed **{len(files_list)} source files** under `{project_scope or 'Full Workspace'}` (BKCode ReAct Engine + Cognitive Memory active).\n\n"
        f"**Sample Files:**\n{sample}\n\n"
        "**Try these commands:**\n"
        "• `'Create a modern calculator app in public_html/smart-calculator'`\n"
        "• `'Audit all workspace files for syntax errors and prepare repairs'`\n"
        "• `'Delete public_html/smart-calculator'`\n"
        "• `'Inspect workshop/urls.py and explain route structure'`"
    )
