<?php
// PADUA. Install at public_html/padua/YYYY/index.php on lstarnes.com.
// Put ReadingClub.html in padua-private/YYYY beside (outside) public_html.
// Delete the private invite.txt to revoke access. Reload to generate a new link.
ini_set('display_errors', '0');
header('Cache-Control: private, no-store, max-age=0');
header('Referrer-Policy: no-referrer');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('X-Content-Type-Options: nosniff');
header('Content-Type: text/html; charset=utf-8');

function stopPadua($code, $message) {
    http_response_code($code);
    exit($message);
}
$year = basename(__DIR__);
$root = dirname(__DIR__, 2);
$path = "/padua/$year/";
if (!preg_match('/^[0-9]{4}$/D', $year) ||
    basename($root) !== 'public_html' || __DIR__ !== "$root/padua/$year" ||
    realpath($_SERVER['DOCUMENT_ROOT'] ?? '') !== $root) {
    stopPadua(503, 'Check the installation path and document root.');
}
if (empty($_SERVER['HTTPS']) || strtolower($_SERVER['HTTPS']) === 'off') {
    stopPadua(403, 'Please use HTTPS to open the club link.');
}
$dir = dirname($root) . "/padua-private/$year";
$report = "$dir/ReadingClub.html";
$file = "$dir/invite.txt";
if (realpath($dir) !== $dir || !is_file($report) || is_link($report) || !is_readable($report)) {
    stopPadua(503, 'Check the private report folder and ReadingClub.html.');
}
$prefix = 'https://lstarnes.com' . $path . 'index.php#key=';
if (!file_exists($file)) {
    umask(0077);
    $fp = fopen($file, 'x');
    if ($fp) {
        fwrite($fp, $prefix . bin2hex(random_bytes(32)) . PHP_EOL);
        fclose($fp);
    }
}
$link = is_link($file) ? '' : trim((string)file_get_contents($file));
$key = substr($link, strlen($prefix));
if (strpos($link, $prefix) !== 0 || !preg_match('/^[0-9a-f]{64}$/D', (string)$key)) {
    stopPadua(503, 'Check invite.txt and private folder permissions.');
}
session_name('PADUA' . $year);
session_cache_limiter('');
session_set_cookie_params(['lifetime'=>0, 'path'=>$path, 'secure'=>true,
                           'httponly'=>true, 'samesite'=>'Lax']);
if (!session_start(['use_strict_mode'=>1, 'use_only_cookies'=>1])) {
    stopPadua(503, 'Session unavailable.');
}
$version = hash('sha256', $key);
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $provided = $_POST['key'] ?? '';
    if (!is_string($provided) || !hash_equals($key, $provided)) {
        stopPadua(403, 'Invalid or expired invitation. Ask for the latest club link.');
    }
    if (!session_regenerate_id(true)) stopPadua(503, 'Session unavailable.');
    $_SESSION = ['version'=>$version, 'until'=>time()+43200];
    session_write_close();
    header('Location: ' . $path . 'index.php', true, 303);
    exit;
}
$allowed = ($_SESSION['until'] ?? 0) > time() && ($_SESSION['version'] ?? '') === $version;
session_write_close();
if ($allowed) {
    $clean = '<script>if(location.hash.startsWith("#key="))history.replaceState(null,"",location.pathname)</script>';
    $html = file_get_contents($report);
    $pos = stripos($html, '<title');
    echo $pos === false ? $html . $clean : substr_replace($html, $clean, $pos, 0);
    exit;
}
?>
<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PADUA · Private report</title>
<style>body{background:#f8f5ec;color:#183633;max-width:32rem;margin:16vh auto;padding:1.5rem;font:1.15rem/1.6 system-ui}h1{font:2.5rem Georgia}</style>
<h1>PADUA · <?= $year ?></h1>
<p id="note">Open the full invitation link from the book club to view this report.</p>
<noscript>Please enable JavaScript to open the invitation.</noscript>
<form method="post" action="index.php"><input type="hidden" name="key"></form>
<script>
if (location.hash.startsWith('#key=')) {
  const key = location.hash.slice(5);
  history.replaceState(null, '', location.pathname);
  document.getElementById('note').textContent = 'Opening your report…';
  const form = document.forms[0];
  form.elements.key.value = key;
  form.submit();
}
</script></html>
