<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ $appName }} — Laravel on Workshop</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }
    header { background: #0f172a; color: #fff; padding: 14px 28px; display: flex; justify-content: space-between; align-items: center; }
    header a { color: #38bdf8; text-decoration: none; margin-left: 16px; font-weight: 600; }
    .container { max-width: 980px; margin: 32px auto; padding: 0 20px; }
    .card { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 24px; margin-bottom: 20px; }
    .badge { display: inline-block; background: #fee2e2; color: #b91c1c; padding: 3px 10px; border-radius: 6px; font-size: 12px; font-weight: 700; }
  </style>
</head>
<body>
  <header>
    <div><strong>{{ $appName }}</strong> <span class="badge">Laravel Blade Bridge</span></div>
    <nav>
      <a href="{{ $baseUrl }}/">Home</a>
      <a href="{{ $baseUrl }}/dashboard">Dashboard</a>
      <a href="{{ $baseUrl }}/api/status">API Status</a>
      <a href="/ws-admin/app-studio">Workshop Admin</a>
    </nav>
  </header>
  <main class="container">
    @yield('content')
  </main>
</body>
</html>
