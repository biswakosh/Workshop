# Workshop CMS

<p align="center">
  <a href="https://github.com/biswakosh/Workshop-IT">
    <img
      src="https://raw.githubusercontent.com/biswakosh/workshop-app/f2b7220905d75eed73246fb853ef7ae44e687c51/1d488a7c-fa71-4752-bbe2-85be55827453.webp"
      alt="Workshop CMS — Open Source Python Framework for Websites, Apps and Software"
      width="100%"
    />
  </a>
</p>

html = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#071226">
<meta name="description" content="Workshop CMS is a Python-powered open-source CMS with WordPress theme, plugin, WXR import/export, and REST API compatibility.">
<title>Workshop CMS — Python-Powered Open Source CMS</title>
<style>
:root{--bg:#071226;--bg2:#0b1930;--panel:#0e203a;--panel2:#102744;--text:#f4f8ff;--muted:#a9bad2;--cyan:#22d3ee;--blue:#5b9cff;--line:rgba(159,192,235,.16);--radius:20px;--max:1160px}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:88px}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.7 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}a{color:inherit;text-decoration:none}button{font:inherit}.container{width:min(var(--max),calc(100% - 40px));margin:auto}.muted{color:var(--muted)}.gradient{background:linear-gradient(100deg,var(--cyan),#80aaff);-webkit-background-clip:text;background-clip:text;color:transparent}
.announce{padding:9px 16px;text-align:center;background:#0c2442;border-bottom:1px solid var(--line);font-size:13px;color:#d6f7ff}.announce a{color:var(--cyan);font-weight:700}
header{position:sticky;top:0;z-index:20;background:#071226eF;backdrop-filter:blur(16px);border-bottom:1px solid var(--line)}.nav{height:76px;display:flex;align-items:center;justify-content:space-between;gap:20px}.brand{display:flex;align-items:center;gap:11px;font-weight:850;font-size:21px;letter-spacing:-.7px}.mark{width:42px;height:42px;display:grid;place-items:center;border:1px solid #27bfea;border-radius:13px;background:linear-gradient(145deg,#1d5ba3,#08152a);box-shadow:0 0 24px #159bff25;font-size:24px;font-weight:900}.links{display:flex;align-items:center;gap:24px;color:var(--muted);font-size:13px}.links a:hover{color:var(--cyan)}.btn{display:inline-flex;justify-content:center;align-items:center;gap:9px;padding:12px 18px;border-radius:11px;border:1px solid transparent;font-size:14px;font-weight:750;transition:.2s;cursor:pointer}.btn:hover{transform:translateY(-2px)}.primary{background:linear-gradient(110deg,#22d3ee,#6ba5ff);color:#041328;box-shadow:0 8px 28px #168dff24}.secondary{border-color:#365273;background:#10213a;color:white}.menu{display:none;background:transparent;color:white;border:1px solid var(--line);border-radius:9px;padding:7px 11px}
.hero{position:relative;overflow:hidden;padding:94px 0 76px;background:radial-gradient(ellipse at 85% 18%,#14579a45,transparent 42%),radial-gradient(ellipse at 5% 80%,#06a2b518,transparent 38%)}.hero-grid{display:grid;grid-template-columns:1.05fr .95fr;align-items:center;gap:55px}.eyebrow{display:inline-flex;align-items:center;gap:8px;padding:7px 12px;border:1px solid #22d3ee40;border-radius:50px;background:#22d3ee0b;color:#9cefff;font-size:11px;font-weight:800;letter-spacing:1px;text-transform:uppercase}.eyebrow:before{content:"";width:7px;height:7px;border-radius:50%;background:var(--cyan);box-shadow:0 0 12px var(--cyan)}h1{font-size:clamp(42px,5.2vw,68px);line-height:1.08;letter-spacing:-2.8px;margin:23px 0 20px}h2{font-size:clamp(29px,3.5vw,43px);line-height:1.15;letter-spacing:-1.4px;margin:0 0 16px}h3{margin:0 0 9px;font-size:18px}.hero p{color:var(--muted);font-size:17px;max-width:620px}.actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:28px}.ticks{display:flex;flex-wrap:wrap;gap:16px;margin-top:25px;color:#c6d5e9;font-size:12px}.ticks span:before{content:"✓";color:var(--cyan);font-weight:900;margin-right:7px}
.mock-wrap{position:relative}.mock-glow{position:absolute;inset:12%;background:#087bff32;filter:blur(65px)}.mock{position:relative;border:1px solid #5d86b54a;border-radius:19px;background:#0b172b;overflow:hidden;box-shadow:0 28px 90px #0007;transform:perspective(1200px) rotateY(-4deg)}.mock-top{height:43px;display:flex;align-items:center;gap:6px;padding:0 15px;border-bottom:1px solid var(--line);color:#9aacc4;font-size:11px}.dot{width:7px;height:7px;border-radius:50%;background:#54708d}.mock-body{display:grid;grid-template-columns:130px 1fr;min-height:300px}.mock-side{padding:18px 12px;background:#0d1d34;border-right:1px solid var(--line)}.mock-logo{font-weight:800;font-size:12px;margin-bottom:23px}.mock-item{font-size:10px;padding:8px 9px;color:#93a8c5;border-radius:7px;margin:3px 0}.mock-item.active{background:#153a5e;color:#6feaff}.mock-main{padding:20px}.mock-label{font-size:10px;color:#9db2cf}.mock-heading{font-size:20px;font-weight:800;margin:4px 0 16px}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.stat{border:1px solid var(--line);background:#10233d;border-radius:10px;padding:11px}.stat strong{display:block;font-size:18px;color:#6ee7f9}.stat small{font-size:9px;color:#a9bad2}.chart{height:88px;margin-top:12px;border:1px solid var(--line);border-radius:10px;background:linear-gradient(180deg,#143c5c55,#0b1a2c);position:relative;overflow:hidden}.chart svg{width:100%;height:100%}.float-card{position:absolute;right:-16px;bottom:18px;padding:12px 15px;border:1px solid #4d83a6;background:#0e263f;border-radius:12px;box-shadow:0 15px 45px #0005;font-size:12px}.float-card b{color:#77eafa}
.strip{border-top:1px solid var(--line);border-bottom:1px solid var(--line);background:#09172b}.strip-inner{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;padding:23px 0}.strip-label{font-size:11px;letter-spacing:1px;color:#8fa6c3;text-transform:uppercase}.pill-list{display:flex;gap:10px;flex-wrap:wrap}.pill{padding:7px 12px;border:1px solid var(--line);border-radius:9px;background:#0d2038;color:#d2e4fa;font-size:12px}
section{padding:86px 0}.section-head{max-width:760px;margin:0 auto 42px;text-align:center}.section-head p{color:var(--muted);margin:0}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:17px}.card{padding:25px;border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(145deg,#10233d,#0a172b);transition:transform .2s,border-color .2s}.card:hover{transform:translateY(-4px);border-color:#22d3ee55}.icon{width:44px;height:44px;display:grid;place-items:center;margin-bottom:18px;border-radius:13px;background:#22d3ee12;border:1px solid #22d3ee2b;font-size:21px}.card p{margin:0;color:var(--muted);font-size:14px}.card code{color:#9feafa;font-size:12px;overflow-wrap:anywhere}
.split{display:grid;grid-template-columns:1fr 1fr;gap:50px;align-items:center}.feature-list{display:grid;gap:17px;margin-top:27px}.feature{display:flex;gap:13px}.check{flex:0 0 27px;height:27px;display:grid;place-items:center;background:#22d3ee14;border:1px solid #22d3ee30;border-radius:8px;color:var(--cyan)}.feature p{margin:3px 0 0;color:var(--muted);font-size:14px}.code-panel{border:1px solid #2d4c70;border-radius:17px;overflow:hidden;background:#06101f;box-shadow:0 20px 55px #0003}.code-head{display:flex;justify-content:space-between;padding:14px 18px;background:#10223a;border-bottom:1px solid var(--line);font-size:12px;color:#b8cce4}.code-panel pre{padding:20px;margin:0;overflow:auto;color:#c4e5ff;font:12px/1.9 ui-monospace,SFMono-Regular,Consolas,monospace}.code-panel .cyan{color:#6ee7f9}.code-panel .green{color:#a5f3c5}.compat{background:linear-gradient(180deg,#0a1930,#071226)}.compat-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.compat-item{padding:19px 15px;text-align:center;border:1px solid var(--line);border-radius:14px;background:#0d2037}.compat-item strong{display:block;margin-bottom:4px}.compat-item span{font-size:12px;color:var(--muted)}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;counter-reset:step}.step{padding:22px;border:1px solid var(--line);border-radius:16px;background:#0c1d34;counter-increment:step}.step:before{content:"0" counter(step);display:block;color:var(--cyan);font-size:13px;font-weight:900;margin-bottom:17px}.step p{font-size:13px;color:var(--muted);margin-bottom:0}
.command{display:flex;align-items:center;justify-content:space-between;gap:15px;padding:17px 19px;background:#050e1c;border:1px solid #29476a;border-radius:12px;margin:22px 0}.command code{font:13px ui-monospace,Consolas,monospace;color:#9beeff;overflow-wrap:anywhere}.copy{border:1px solid #375879;border-radius:8px;background:#112640;color:white;padding:8px 12px;cursor:pointer;font-size:12px;white-space:nowrap}.note{font-size:12px;color:#f6cf83}
.faq{max-width:850px;margin:auto;display:grid;gap:11px}.faq details{border:1px solid var(--line);border-radius:13px;background:#0c1d33;padding:17px 20px}.faq summary{cursor:pointer;font-weight:700}.faq details p{color:var(--muted);font-size:14px;margin-bottom:0}
.cta{padding:0 0 85px}.cta-box{position:relative;overflow:hidden;padding:55px 30px;text-align:center;border:1px solid #2878ff55;border-radius:25px;background:radial-gradient(ellipse at top right,#145e9a55,transparent 55%),linear-gradient(135deg,#102746,#0a1930)}.cta-box p{max-width:650px;margin:0 auto 25px;color:var(--muted)}
footer{border-top:1px solid var(--line);padding:32px 0;color:var(--muted);font-size:12px}.footer-inner{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}.footer-links{display:flex;gap:18px;flex-wrap:wrap}.footer-links a:hover{color:var(--cyan)}
@media(max-width:900px){.hero-grid,.split{grid-template-columns:1fr}.hero-grid{gap:48px}.mock-wrap{max-width:650px;margin:auto;width:100%}.grid{grid-template-columns:repeat(2,1fr)}.links{gap:13px}.compat-grid{grid-template-columns:repeat(2,1fr)}.steps{grid-template-columns:repeat(2,1fr)}}
@media(max-width:680px){.container{width:min(100% - 28px,var(--max))}.nav{height:67px}.brand{font-size:18px}.mark{width:37px;height:37px}.menu{display:block}.links{display:none;position:absolute;top:67px;left:0;right:0;padding:18px;background:#08162b;border-bottom:1px solid var(--line);flex-direction:column;align-items:stretch}.links.open{display:flex}.links .btn{width:100%}.nav>.btn{display:none}.hero{padding:65px 0 55px}h1{font-size:43px;letter-spacing:-1.8px}.hero p{font-size:15px}.hero-actions .btn{flex:1}.ticks{gap:10px}.mock-body{grid-template-columns:95px 1fr;min-height:260px}.mock-side{padding:14px 8px}.mock-main{padding:14px 10px}.mock-heading{font-size:16px}.stat{padding:7px}.stat strong{font-size:14px}.float-card{right:5px;bottom:-22px}.strip-inner{padding:18px 0}.strip-label{width:100%}section{padding:64px 0}.grid{grid-template-columns:1fr}.card{padding:22px}.compat-grid{grid-template-columns:repeat(2,1fr)}.steps{grid-template-columns:1fr}.command{align-items:flex-start;flex-direction:column}.cta-box{padding:38px 20px}.footer-inner{align-items:flex-start;flex-direction:column}}
</style>
</head>
<body>
<div class="announce">Open-source development, built with Python. <a href="https://github.com/biswakosh/Workshop-IT">Explore the project on GitHub →</a></div>
<header>
  <div class="container nav">
    <a class="brand" href="#home" aria-label="Workshop CMS home"><span class="mark">W</span><span>Workshop <span class="gradient">CMS</span></span></a>
    <button class="menu" id="menuButton" aria-label="Toggle navigation" aria-expanded="false">☰</button>
    <nav class="links" id="navLinks" aria-label="Main navigation">
      <a href="#features">Features</a><a href="#wordpress">WordPress Compatibility</a><a href="#architecture">Architecture</a><a href="#quickstart">Quick Start</a><a href="#faq">FAQ</a>
      <a class="btn primary" href="https://github.com/biswakosh/Workshop-IT">⌘ View on GitHub</a>
    </nav>
    <a class="btn primary" href="https://github.com/biswakosh/Workshop-IT">★ GitHub Project</a>
  </div>
</header>

<main>
<section class="hero" id="home">
  <div class="container hero-grid">
    <div>
      <span class="eyebrow">Open-source · Python-powered</span>
      <h1>Build the web.<br>Make it <span class="gradient">yours.</span></h1>
      <p>Meet Workshop CMS — a Python-powered content management system designed for flexible website publishing, WordPress theme and plugin compatibility, and a developer-friendly project structure.</p>
      <div class="actions">
        <a class="btn primary" href="https://github.com/biswakosh/Workshop-IT">Explore on GitHub <span>↗</span></a>
        <a class="btn secondary" href="#quickstart">Get Started ↓</a>
      </div>
      <div class="ticks"><span>Open source</span><span>Python architecture</span><span>WordPress compatibility layer</span></div>
    </div>
    <div class="mock-wrap" aria-label="Illustrative Workshop CMS admin dashboard preview">
      <div class="mock-glow"></div>
      <div class="mock">
        <div class="mock-top"><span class="dot"></span><span class="dot"></span><span class="dot"></span><span style="margin-left:10px">Workshop CMS / Dashboard</span></div>
        <div class="mock-body">
          <aside class="mock-side"><div class="mock-logo">◈ WORKSHOP</div><div class="mock-item active">▦ Dashboard</div><div class="mock-item">▤ Posts & Pages</div><div class="mock-item">▧ Media Library</div><div class="mock-item">◈ Appearance</div><div class="mock-item">⚙ Settings</div></aside>
          <div class="mock-main"><div class="mock-label">OVERVIEW</div><div class="mock-heading">Welcome back</div>
            <div class="stats"><div class="stat"><strong>Posts</strong><small>Content management</small></div><div class="stat"><strong>Media</strong><small>File library</small></div><div class="stat"><strong>API</strong><small>REST endpoints</small></div></div>
            <div class="chart"><svg viewBox="0 0 400 100" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#22d3ee" stop-opacity=".35"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/></linearGradient></defs><path d="M0 78 C35 70 40 42 75 55 S130 77 165 40 S220 60 250 32 S310 49 340 20 S375 28 400 8 L400 100 L0 100Z" fill="url(#area)"/><path d="M0 78 C35 70 40 42 75 55 S130 77 165 40 S220 60 250 32 S310 49 340 20 S375 28 400 8" fill="none" stroke="#22d3ee" stroke-width="2.5"/></svg></div>
          </div>
        </div>
      </div>
      <div class="float-card">⚡ Python-powered<br><b>Developer-friendly CMS</b></div>
    </div>
  </div>
</section>

<div class="strip"><div class="container strip-inner"><span class="strip-label">Built around an extensible CMS workflow</span><div class="pill-list"><span class="pill">Python</span><span class="pill">SQLite</span><span class="pill">Theme Engine</span><span class="pill">Plugin Hooks</span><span class="pill">REST API</span><span class="pill">WXR Import / Export</span></div></div></div>

<section id="features">
  <div class="container">
    <div class="section-head"><span class="eyebrow">Platform capabilities</span><h2>Everything for a <span class="gradient">content-powered site</span></h2><p>A practical CMS foundation with familiar publishing tools, compatibility features, and a Python-oriented codebase.</p></div>
    <div class="grid">
      <article class="card"><div class="icon">🐍</div><h3>Python Architecture</h3><p>A structured Python application with <code>manage.py</code>, project settings, URL routing, WSGI entry point, and an SQLite-backed data layer.</p></article>
      <article class="card"><div class="icon">🎨</div><h3>Theme Management</h3><p>Install and activate ZIP theme archives through the Appearance → Themes workflow, with support for supported block and classic theme structures.</p></article>
      <article class="card"><div class="icon">🧩</div><h3>Plugin Compatibility</h3><p>Extend the platform using native Python plugins and the compatibility layer for supported WordPress-style plugin hooks and PHP plugin packages.</p></article>
      <article class="card"><div class="icon">📝</div><h3>Content Publishing</h3><p>Manage posts, pages, categories, tags, media uploads, comments, menus, and editorial content from the Workshop admin area.</p></article>
      <article class="card"><div class="icon">🔐</div><h3>Users & Settings</h3><p>Administration features include user and role management, site settings, tools, site health, and comment moderation.</p></article>
      <article class="card"><div class="icon">🔌</div><h3>REST API</h3><p>Access content through the Workshop REST API at <code>/ws-json/ws/v2/</code>, with compatibility aliases at <code>/wp-json/wp/v2/</code>.</p></article>
    </div>
  </div>
</section>

<section id="wordpress" class="compat">
  <div class="container">
    <div class="split">
      <div><span class="eyebrow">Compatibility layer</span><h2>WordPress-inspired workflows.<br><span class="gradient">Python-powered core.</span></h2><p class="muted">Workshop includes dedicated theme and plugin compatibility modules designed to handle supported WordPress formats and conventions. Compatibility may vary by theme or plugin, especially where complex PHP behavior or external dependencies are involved.</p>
        <div class="feature-list">
          <div class="feature"><span class="check">✓</span><div><strong>Block themes & FSE files</strong><p>Theme support for <code>theme.json</code>, style variations, HTML templates, template parts, and supported patterns.</p></div></div>
          <div class="feature"><span class="check">✓</span><div><strong>Classic PHP theme templates</strong><p>Compatibility handling for common files such as <code>header.php</code>, <code>footer.php</code>, <code>index.php</code>, <code>single.php</code>, and <code>page.php</code>.</p></div></div>
          <div class="feature"><span class="check">✓</span><div><strong>Hooks, shortcodes & content types</strong><p>Bridges for APIs such as <code>add_action</code>, <code>add_filter</code>, <code>add_shortcode</code>, and supported registration functions.</p></div></div>
          <div class="feature"><span class="check">✓</span><div><strong>WXR XML migration</strong><p>Import and export content through the built-in Tools workflow.</p></div></div>
        </div>
      </div>
      <div class="code-panel">
        <div class="code-head"><span>Workshop project layout</span><span>Python · CMS</span></div>
        <pre><span class="cyan">workshop-project/</span>
├── manage.py
├── workshop/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── ws_includes/
├── ws_compat/
│   ├── theme_engine.py
│   └── plugin_engine.py
├── ws_admin/
└── ws-content/
    └── plugins/

<span class="green"># Admin dashboard</span>
/ws-admin/

<span class="green"># Workshop REST API</span>
/ws-json/ws/v2/

<span class="green"># WordPress REST aliases</span>
/wp-json/wp/v2/</pre>
      </div>
    </div>
    <div class="compat-grid" style="margin-top:42px">
      <div class="compat-item"><strong>theme.json</strong><span>Block theme configuration</span></div>
      <div class="compat-item"><strong>ZIP Installer</strong><span>Theme archive workflow</span></div>
      <div class="compat-item"><strong>Plugin Hooks</strong><span>Compatibility bridge</span></div>
      <div class="compat-item"><strong>WXR XML</strong><span>Content import / export</span></div>
    </div>
  </div>
</section>

<section id="architecture">
  <div class="container">
    <div class="section-head"><span class="eyebrow">Inside the platform</span><h2>A clear, modular <span class="gradient">project structure</span></h2><p>Explore the core areas described by the Workshop project architecture.</p></div>
    <div class="grid">
      <article class="card"><div class="icon">⚙️</div><h3>Core project</h3><p><code>manage.py</code> and the <code>workshop/</code> package contain the main project configuration, routing, and WSGI entry point.</p></article>
      <article class="card"><div class="icon">🔗</div><h3>Compatibility modules</h3><p><code>ws_compat/</code> contains theme and plugin engines that translate supported WordPress conventions.</p></article>
      <article class="card"><div class="icon">🛠️</div><h3>Admin interface</h3><p><code>ws_admin/</code> provides the Workshop administration experience for site and content management.</p></article>
      <article class="card"><div class="icon">📦</div><h3>Content & extensions</h3><p><code>ws-content/</code> is the described location for content-related assets and native Python plugins.</p></article>
      <article class="card"><div class="icon">🗄️</div><h3>SQLite data layer</h3><p>The project describes tables for posts, metadata, options, users, comments, terms, taxonomy, and relationships.</p></article>
      <article class="card"><div class="icon">🌐</div><h3>API endpoints</h3><p>Workshop exposes a versioned REST API and WordPress-style compatibility aliases for supported routes.</p></article>
    </div>
  </div>
</section>

<section id="quickstart" class="compat">
  <div class="container">
    <div class="section-head"><span class="eyebrow">Quick start</span><h2>Run Workshop <span class="gradient">locally</span></h2><p>Use the command documented by the project to start the development server.</p></div>
    <div style="max-width:820px;margin:auto">
      <div class="code-panel">
        <div class="code-head"><span>Terminal</span><span>Development server</span></div>
        <pre><span class="green"># Start the Workshop development server</span>
python3 manage.py runserver 0.0.0.0:3000</pre>
      </div>
      <div class="command"><div><div class="muted" style="font-size:12px">Public site</div><code>http://localhost:3000/</code></div><button class="copy" data-copy="http://localhost:3000/">Copy URL</button></div>
      <div class="command"><div><div class="muted" style="font-size:12px">Admin dashboard</div><code>http://localhost:3000/ws-admin/</code></div><button class="copy" data-copy="http://localhost:3000/ws-admin/">Copy URL</button></div>
      <p class="note">Security note: the credentials listed in project documentation are defaults for local development only. Change or disable default credentials before exposing an installation to a network or the public internet.</p>
      <div class="actions" style="justify-content:center;margin-top:27px"><a class="btn primary" href="https://github.com/biswakosh/Workshop-IT">View Source on GitHub ↗</a></div>
    </div>
  </div>
</section>

<section id="faq">
  <div class="container">
    <div class="section-head"><span class="eyebrow">Questions & answers</span><h2>Workshop CMS <span class="gradient">FAQ</span></h2><p>Quick answers about the platform based on its documented feature set.</p></div>
    <div class="faq">
      <details><summary>What is Workshop CMS?</summary><p>Workshop is described as a free, open-source, Python-based content management system with a Django-style project layout and WordPress compatibility components.</p></details>
      <details><summary>Can I install WordPress themes?</summary><p>The project describes a ZIP theme installer and compatibility for supported block-theme files and common classic PHP templates. Results may vary depending on each theme's requirements.</p></details>
      <details><summary>Does it support WordPress plugins?</summary><p>The compatibility layer is designed to bridge selected WordPress hooks and support PHP plugin ZIP uploads, alongside native Python plugins. This should not be interpreted as a guarantee that every WordPress plugin works.</p></details>
      <details><summary>Where is the admin dashboard?</summary><p>When the development server is running, open <code>http://localhost:3000/ws-admin/</code>.</p></details>
      <details><summary>Can I import existing WordPress content?</summary><p>The documented Tools section includes WXR XML import and export for supported content migration workflows.</p></details>
      <details><summary>Where can I report an issue or contribute?</summary><p>Visit the Workshop-IT GitHub repository to review the source, open issues, and explore contribution options.</p></details>
    </div>
  </div>
</section>

<section class="cta">
  <div class="container">
    <div class="cta-box">
      <span class="eyebrow">Build with the community</span>
      <h2 style="margin:20px 0 14px">Your next project starts with <span class="gradient">Workshop.</span></h2>
      <p>Explore the source code, learn how the CMS is structured, test its documented features, and help improve the open-source project.</p>
      <div class="actions" style="justify-content:center">
        <a class="btn primary" href="https://github.com/biswakosh/Workshop-IT">★ Explore on GitHub</a>
        <a class="btn secondary" href="https://github.com/biswakosh/Workshop-IT/issues">Report an Issue ↗</a>
      </div>
    </div>
  </div>
</section>
</main>

<footer>
  <div class="container footer-inner">
    <a class="brand" href="#home"><span class="mark">W</span><span>Workshop <span class="gradient">CMS</span></span></a>
    <span>Open-source software project · Built with Python</span>
    <div class="footer-links"><a href="#features">Features</a><a href="#quickstart">Quick Start</a><a href="https://github.com/biswakosh/Workshop-IT">GitHub</a><a href="https://github.com/biswakosh/Workshop-IT/issues">Issues</a></div>
  </div>
</footer>
<script>
const menuButton = document.getElementById('menuButton');
const navLinks = document.getElementById('navLinks');
menuButton.addEventListener('click', () => {
  const open = navLinks.classList.toggle('open');
  menuButton.setAttribute('aria-expanded', String(open));
});
navLinks.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
  navLinks.classList.remove('open');
  menuButton.setAttribute('aria-expanded', 'false');
}));
document.querySelectorAll('[data-copy]').forEach(button => {
  button.addEventListener('click', async () => {
    const value = button.getAttribute('data-copy');
    try {
      await navigator.clipboard.writeText(value);
      button.textContent = 'Copied!';
    } catch {
      button.textContent = value;
    }
    setTimeout(() => button.textContent = 'Copy URL', 1800);
  });
});
</script>
</body>
</html>
'''
path = "/mnt/data/workshop-cms-landing-page.html"
with open(path, "w", encoding="utf-8") as f:
    f.write(html)
print(f"Created {path} ({len(html)} characters)")
