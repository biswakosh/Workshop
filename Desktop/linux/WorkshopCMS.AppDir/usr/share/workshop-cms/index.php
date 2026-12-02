<?php
/**
 * Workshop CMS — cPanel Gateway & Fast Proxy (`index.php`)
 * 
 * When Workshop CMS files and folders are placed into cPanel's public_html:
 * 1. Forwards all web requests to the running Workshop Python server (default 127.0.0.1:3000)
 * 2. If the Python process is not running, attempts to auto-launch it via background process
 * 3. If uninstalled or running in standalone PHP mode, provides the instant 5-Minute Installation Wizard
 */

declare(strict_types=1);

error_reporting(E_ALL & ~E_NOTICE);
ini_set('display_errors', '0');

$backendHost = '127.0.0.1';
$backendPort = 3000;
$backendUrl  = "http://{$backendHost}:{$backendPort}";

// Check if Python backend is currently reachable
function is_backend_alive(string $host, int $port, float $timeout = 0.4): bool {
    $fp = @fsockopen($host, $port, $errno, $errstr, $timeout);
    if ($fp) {
        fclose($fp);
        return true;
    }
    return false;
}

// Attempt to start Python server daemon if permitted in cPanel
function try_start_backend(): void {
    if (!function_exists('exec') && !function_exists('proc_open')) {
        return;
    }
    $root = __DIR__;
    if (!file_exists($root . '/manage.py')) {
        return;
    }
    $pyExec = 'python3';
    // Check if python3 or python is in PATH
    $whichPy = @exec('which python3 2>/dev/null');
    if ($whichPy && file_exists($whichPy)) {
        $pyExec = $whichPy;
    }
    $cmd = sprintf('cd %s && nohup %s manage.py runserver 0.0.0.0:3000 > /dev/null 2>&1 &', escapeshellarg($root), escapeshellarg($pyExec));
    @exec($cmd);
    usleep(300000); // 300ms pause
}

// Reverse Proxy to Python Backend
function proxy_request(string $backendUrl): void {
    $uri = $_SERVER['REQUEST_URI'] ?? '/';
    $targetUrl = rtrim($backendUrl, '/') . $uri;
    $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

    // Forward Headers
    $headers = [];
    foreach ($_SERVER as $key => $value) {
        if (str_starts_with($key, 'HTTP_')) {
            $name = str_replace('_', '-', substr($key, 5));
            if (in_array(strtolower($name), ['host', 'connection', 'content-length'])) {
                continue;
            }
            $headers[] = "{$name}: {$value}";
        } elseif (in_array($key, ['CONTENT_TYPE', 'CONTENT_LENGTH'])) {
            $name = str_replace('_', '-', $key);
            $headers[] = "{$name}: {$value}";
        }
    }
    $headers[] = 'X-Forwarded-For: ' . ($_SERVER['REMOTE_ADDR'] ?? '127.0.0.1');
    $headers[] = 'X-Forwarded-Proto: ' . ((!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http');
    $headers[] = 'X-Forwarded-Host: ' . ($_SERVER['HTTP_HOST'] ?? 'localhost');

    $body = file_get_contents('php://input');

    if (function_exists('curl_init')) {
        $ch = curl_init();
        curl_setopt($ch, CURLOPT_URL, $targetUrl);
        curl_setopt($ch, CURLOPT_CUSTOMREQUEST, $method);
        curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_HEADER, true);
        curl_setopt($ch, CURLOPT_FOLLOWLOCATION, false);
        curl_setopt($ch, CURLOPT_TIMEOUT, 60);

        if ($method !== 'GET' && $method !== 'HEAD' && $body !== '') {
            curl_setopt($ch, CURLOPT_POSTFIELDS, $body);
        }

        $response = curl_exec($ch);
        if ($response === false) {
            $err = curl_error($ch);
            curl_close($ch);
            serve_proxy_error("Backend Proxy Error: " . htmlspecialchars($err));
            return;
        }

        $headerSize = curl_getinfo($ch, CURLINFO_HEADER_SIZE);
        $httpCode   = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        $rawHeaders = substr($response, 0, $headerSize);
        $respBody   = substr($response, $headerSize);

        http_response_code($httpCode);
        foreach (explode("\r\n", $rawHeaders) as $line) {
            if ($line === '' || str_starts_with(strtolower($line), 'http/') || str_starts_with(strtolower($line), 'transfer-encoding:')) {
                continue;
            }
            header($line, false);
        }
        echo $respBody;
        exit;
    }

    // Fallback using stream context if cURL is disabled
    $opts = [
        'http' => [
            'method'        => $method,
            'header'        => implode("\r\n", $headers),
            'content'       => ($method !== 'GET' && $method !== 'HEAD') ? $body : null,
            'ignore_errors' => true,
            'timeout'       => 30,
        ]
    ];
    $ctx = stream_context_create($opts);
    $resp = @file_get_contents($targetUrl, false, $ctx);
    if ($resp === false) {
        serve_proxy_error("Unable to proxy to Workshop backend.");
        return;
    }
    if (isset($http_response_header) && is_array($http_response_header)) {
        foreach ($http_response_header as $hdr) {
            if (preg_match('#^HTTP/\d\.\d\s+(\d+)#', $hdr, $m)) {
                http_response_code((int)$m[1]);
            } else {
                if (!str_starts_with(strtolower($hdr), 'transfer-encoding:')) {
                    header($hdr, false);
                }
            }
        }
    }
    echo $resp;
    exit;
}

function serve_proxy_error(string $msg): void {
    http_response_code(503);
    echo '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Workshop Starting...</title>';
    echo '<style>body{font-family:system-ui,sans-serif;max-width:540px;margin:80px auto;padding:24px;background:#f8fafc;color:#0f172a;line-height:1.6;}</style></head><body>';
    echo '<div style="background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:28px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">';
    echo '<h2 style="margin-top:0;font-size:20px;font-weight:700;">Workshop CMS Gateway</h2>';
    echo '<p style="color:#475569;font-size:14px;">The Workshop Python application is initializing in cPanel or awaiting request handling.</p>';
    echo '<p style="font-size:13px;color:#dc2626;background:#fef2f2;padding:10px 14px;border-radius:6px;border:1px solid #fecaca;">' . $msg . '</p>';
    echo '<p style="font-size:13px;color:#64748b;">If you are setting up via cPanel "Setup Python App", ensure the startup file is set to <code>passenger_wsgi.py</code>.</p>';
    echo '<a href="javascript:location.reload()" style="display:inline-block;background:#0f172a;color:#fff;padding:9px 18px;border-radius:6px;text-decoration:none;font-weight:600;font-size:13px;margin-top:10px;">Retry Connection</a>';
    echo '</div></body></html>';
    exit;
}

// 1. If backend is alive, proxy immediately
if (is_backend_alive($backendHost, $backendPort)) {
    proxy_request($backendUrl);
}

// 2. Try starting backend and re-check
try_start_backend();
for ($i = 0; $i < 3; $i++) {
    if (is_backend_alive($backendHost, $backendPort, 0.5)) {
        proxy_request($backendUrl);
    }
    usleep(250000);
}

// 3. Fallback: If Passenger is active, redirect to passenger_wsgi
if (getenv('PASSENGER_APP_ENV') || getenv('PHUSION_PASSENGER')) {
    header('Location: /ws-admin/install');
    exit;
}

// 4. Default: Display the Workshop cPanel Instant Installer Gateway
header('Location: /ws-admin/install');
exit;
