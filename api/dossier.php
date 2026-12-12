<?php
/**
 * ÁUREA Centro Histórico: solicitudes del dossier.
 *
 * Recibe el formulario del dossier (nombre, WhatsApp y correo) y manda un aviso
 * a info@aureacentrohistorico.mx con los datos. Usa mail() del hosting de
 * Hostinger, así que no guarda contraseñas en el código.
 *
 * Protección contra spam: campo trampa ("empresa"), origen del sitio y un
 * límite de envíos por IP.
 */

const TO_EMAIL   = 'info@aureacentrohistorico.mx';
const FROM_EMAIL = 'info@aureacentrohistorico.mx';
const SITE_HOST  = 'aureacentrohistorico.mx';
const MAX_PER_HOUR = 5;

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function reply(int $code, array $body): void {
    http_response_code($code);
    echo json_encode($body, JSON_UNESCAPED_UNICODE);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    reply(405, ['ok' => false, 'error' => 'metodo']);
}

// Solo desde el propio sitio (el navegador manda Origin en los POST con fetch).
$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
if ($origin !== '' && parse_url($origin, PHP_URL_HOST) !== SITE_HOST && parse_url($origin, PHP_URL_HOST) !== 'www.' . SITE_HOST) {
    reply(403, ['ok' => false, 'error' => 'origen']);
}

$raw = file_get_contents('php://input', false, null, 0, 4096);
$data = json_decode($raw ?: '', true);
if (!is_array($data)) reply(400, ['ok' => false, 'error' => 'datos_invalidos']);

// Campo trampa: las personas no lo ven; los bots lo llenan. Se responde "ok" sin enviar nada.
if (trim((string)($data['empresa'] ?? '')) !== '') reply(200, ['ok' => true]);

$clean = fn($v, $max) => mb_substr(trim(preg_replace('/[\r\n\t]+/', ' ', (string)$v)), 0, $max);
$nombre = $clean($data['nombre'] ?? '', 80);
$tel    = preg_replace('/\D/', '', (string)($data['whatsapp'] ?? ''));
$correo = $clean($data['email'] ?? '', 120);
$origen = $clean($data['origen'] ?? 'dossier', 60);

if (mb_strlen($nombre) < 2 || strlen($tel) < 10 || strlen($tel) > 15 || !filter_var($correo, FILTER_VALIDATE_EMAIL)) {
    reply(422, ['ok' => false, 'error' => 'datos_invalidos']);
}

// Límite por IP: máximo MAX_PER_HOUR envíos por hora (contador en el directorio temporal del servidor).
$ip = $_SERVER['REMOTE_ADDR'] ?? '0';
$bucket = sys_get_temp_dir() . '/aurea_dossier_' . hash('sha256', $ip . date('YmdH'));
$count = (int)@file_get_contents($bucket);
if ($count >= MAX_PER_HOUR) reply(429, ['ok' => false, 'error' => 'demasiados_envios']);
@file_put_contents($bucket, (string)($count + 1), LOCK_EX);

$fecha = (new DateTime('now', new DateTimeZone('America/Mazatlan')))->format('d/m/Y H:i');
$wa = 'https://wa.me/' . (strlen($tel) === 10 ? '52' . $tel : $tel);

$subject = '=?UTF-8?B?' . base64_encode("Nueva solicitud de dossier: $nombre") . '?=';
$body = "Nueva solicitud del dossier de ÁUREA Centro Histórico\n\n"
      . "Nombre:   $nombre\n"
      . "WhatsApp: $tel  ($wa)\n"
      . "Correo:   $correo\n"
      . "Fecha:    $fecha (hora de Mazatlán)\n"
      . "Origen:   $origen\n\n"
      . "Responde a este correo para escribirle directamente a $correo.\n";

$headers = implode("\r\n", [
    'From: =?UTF-8?B?' . base64_encode('Sitio ÁUREA') . '?= <' . FROM_EMAIL . '>',
    'Reply-To: ' . $correo,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
]);

$sent = mail(TO_EMAIL, $subject, $body, $headers, '-f' . FROM_EMAIL);
if (!$sent) {
    error_log('dossier.php: mail() devolvió false');
    reply(502, ['ok' => false, 'error' => 'envio']);
}
reply(200, ['ok' => true]);
