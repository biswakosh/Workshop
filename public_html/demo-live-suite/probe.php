<?php
$app = 'Public HTML Verification Workbench';
$folder = 'public_html/demo-live-suite';
$status = 'PHP Bridge Active';
$server_time = date('Y-m-d H:i:s');
$probe_id = 'php-public-html-ok';
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title><?= htmlspecialchars($app) ?> — PHP Probe</title>
  <style>
    body { font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 36px 20px; }
    .panel { max-width: 720px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 28px; }
    h1 { margin: 0 0 8px; font-size: 20px; font-weight: 700; }
    p { margin: 0 0 18px; color: #475569; font-size: 14px; line-height: 1.6; }
    table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
    th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #f1f5f9; }
    th { color: #475569; font-weight: 600; width: 180px; }
    .mono { font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace; font-size: 12.5px; }
    a { color: #0369a1; text-decoration: none; font-weight: 600; font-size: 13.5px; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <div class="panel">
    <h1>PHP Execution Verified inside public_html</h1>
    <p>This response was rendered live from <code><?= htmlspecialchars($folder) ?>/probe.php</code>.</p>
    <table>
      <tr><th>Application</th><td><?= htmlspecialchars($app) ?></td></tr>
      <tr><th>Runtime Status</th><td><?= htmlspecialchars($status) ?></td></tr>
      <tr><th>Folder</th><td class="mono"><?= htmlspecialchars($folder) ?></td></tr>
      <tr><th>Server Timestamp</th><td class="mono"><?= htmlspecialchars($server_time) ?></td></tr>
      <tr><th>Probe Marker</th><td class="mono"><?= htmlspecialchars($probe_id) ?></td></tr>
    </table>
    <p style="margin-top:18px;margin-bottom:0;"><a href="./">← Return to Demo Workbench</a></p>
  </div>
  <script type="application/json" id="php-probe-data">
    {"ok":true,"runtime":"PHP Bridge","app":"<?= htmlspecialchars($app) ?>","folder":"<?= htmlspecialchars($folder) ?>","status":"<?= htmlspecialchars($status) ?>","server_time":"<?= htmlspecialchars($server_time) ?>","probe_id":"<?= htmlspecialchars($probe_id) ?>"}
  </script>
</body>
</html>
