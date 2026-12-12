<?php
/**
 * ÁUREA Centro Histórico: solicitudes del dossier.
 *
 * Por cada solicitud del formulario (nombre, WhatsApp y correo):
 *   1. Avisa a info@aureacentrohistorico.mx con los datos (Reply-To: la persona).
 *   2. Envía a la persona un correo con el enlace de descarga del dossier.
 *
 * Envío: SMTP autenticado de Hostinger con PHPMailer (api/lib/PHPMailer).
 * Las credenciales NUNCA van en este repositorio. Se leen, en este orden, de:
 *   a) variables de entorno SMTP_USERNAME y SMTP_PASSWORD, o
 *   b) el archivo privado /home/<usuario>/domains/aureacentrohistorico.mx/private/smtp.php
 *      (fuera de public_html; ver SMTP_CONFIG_FILE más abajo), que devuelve:
 *        <?php return ['username' => 'info@aureacentrohistorico.mx', 'password' => '...'];
 * Si no hay credenciales, usa mail() del hosting como respaldo y lo anota en el
 * registro de errores, para no perder solicitudes mientras se configura.
 *
 * Anti-spam: campo trampa ("empresa"), solo desde el propio sitio, máximo 5
 * envíos por hora por IP y máximo 2 dossieres por día al mismo correo.
 */

use PHPMailer\PHPMailer\PHPMailer;
use PHPMailer\PHPMailer\Exception as MailException;

require __DIR__ . '/lib/PHPMailer/Exception.php';
require __DIR__ . '/lib/PHPMailer/PHPMailer.php';
require __DIR__ . '/lib/PHPMailer/SMTP.php';

const SITE_HOST   = 'aureacentrohistorico.mx';
const INFO_EMAIL  = 'info@aureacentrohistorico.mx';
const FROM_NAME   = 'ÁUREA Centro Histórico';
const SMTP_HOST   = 'smtp.hostinger.com';
const SMTP_PORT   = 465;
const DOSSIER_URL = 'https://aureacentrohistorico.mx/assets/dossier/Dossier-AUREA-Centro-Historico.pdf';
const WHATSAPP    = '+52 669 249 4147';
const MAX_PER_IP_HOUR    = 5;
const MAX_PER_EMAIL_DAY  = 2;

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function reply(int $code, array $body): void {
    http_response_code($code);
    echo json_encode($body, JSON_UNESCAPED_UNICODE);
    exit;
}

/** Contador simple en el directorio temporal del servidor; true si ya se alcanzó el límite. */
function over_limit(string $key, int $max): bool {
    $file = sys_get_temp_dir() . '/aurea_' . hash('sha256', $key);
    $count = (int)@file_get_contents($file);
    if ($count >= $max) return true;
    @file_put_contents($file, (string)($count + 1), LOCK_EX);
    return false;
}

/** Credenciales SMTP desde variables de entorno o desde el archivo privado fuera de public_html. */
function smtp_credentials(): ?array {
    $user = getenv('SMTP_USERNAME') ?: '';
    $pass = getenv('SMTP_PASSWORD') ?: '';
    if ($user !== '' && $pass !== '') return ['username' => $user, 'password' => $pass];
    $file = dirname(rtrim($_SERVER['DOCUMENT_ROOT'] ?? __DIR__ . '/..', '/')) . '/private/smtp.php';
    if (is_readable($file)) {
        $cfg = include $file;
        if (is_array($cfg) && !empty($cfg['username']) && !empty($cfg['password'])) return $cfg;
    }
    return null;
}

/** Crea un mensaje listo para enviar por SMTP (o por mail() si aún no hay credenciales). */
function new_mail(?array $cred): PHPMailer {
    $m = new PHPMailer(true);
    $m->CharSet = PHPMailer::CHARSET_UTF8;
    $m->Encoding = PHPMailer::ENCODING_BASE64;
    if ($cred) {
        $m->isSMTP();
        $m->Host = SMTP_HOST;
        $m->Port = SMTP_PORT;
        $m->SMTPSecure = PHPMailer::ENCRYPTION_SMTPS;
        $m->SMTPAuth = true;
        $m->Username = $cred['username'];
        $m->Password = $cred['password'];
        $m->Timeout = 15;
    } else {
        $m->isMail();
    }
    $m->setFrom(INFO_EMAIL, FROM_NAME);
    $m->Sender = INFO_EMAIL;
    return $m;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    reply(405, ['ok' => false, 'error' => 'metodo']);
}

// Solo desde el propio sitio (el navegador manda Origin en los POST con fetch).
$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
$originHost = $origin === '' ? '' : (string)parse_url($origin, PHP_URL_HOST);
if ($origin !== '' && $originHost !== SITE_HOST && $originHost !== 'www.' . SITE_HOST) {
    reply(403, ['ok' => false, 'error' => 'origen']);
}

$data = json_decode(file_get_contents('php://input', false, null, 0, 4096) ?: '', true);
if (!is_array($data)) reply(400, ['ok' => false, 'error' => 'datos_invalidos']);

// Campo trampa: las personas no lo ven; los bots lo llenan. Se responde "ok" sin enviar nada.
if (trim((string)($data['empresa'] ?? '')) !== '') reply(200, ['ok' => true]);

// Limpieza: sin saltos de línea ni caracteres de control (evita inyección de encabezados).
$clean = fn($v, int $max): string => mb_substr(trim(preg_replace('/[\x00-\x1F\x7F]+/u', ' ', (string)$v)), 0, $max);
$nombre = $clean($data['nombre'] ?? '', 80);
$tel    = preg_replace('/\D/', '', (string)($data['whatsapp'] ?? ''));
$correo = mb_strtolower($clean($data['email'] ?? '', 120));
$origen = $clean($data['origen'] ?? 'dossier', 60);
$lang   = ($data['lang'] ?? 'es') === 'en' ? 'en' : 'es';

// Textos del correo en inglés: api/i18n-en.json, generado con DeepL por tools/translate.py.
$I18N = $lang === 'en' ? (json_decode((string)@file_get_contents(__DIR__ . '/i18n-en.json'), true) ?: []) : [];
$T = fn(string $s, array $v = []): string => strtr($I18N[$s] ?? $s, array_combine(array_map(fn($k) => '{' . $k . '}', array_keys($v)), array_values($v)) ?: []);

$nombreOk = mb_strlen($nombre) >= 2 && !preg_match('#https?://|www\.|[<>]#i', $nombre);
if (!$nombreOk || strlen($tel) < 10 || strlen($tel) > 15 || !PHPMailer::validateAddress($correo)) {
    reply(422, ['ok' => false, 'error' => 'datos_invalidos']);
}

if (over_limit('ip' . ($_SERVER['REMOTE_ADDR'] ?? '0') . date('YmdH'), MAX_PER_IP_HOUR)) {
    reply(429, ['ok' => false, 'error' => 'demasiados_envios']);
}
// El dossier a un mismo correo, máximo MAX_PER_EMAIL_DAY veces al día (el aviso a info@ siempre sale).
$enviarDossier = !over_limit('mail' . $correo . date('Ymd'), MAX_PER_EMAIL_DAY);

$cred = smtp_credentials();
if (!$cred) error_log('dossier.php: sin credenciales SMTP; usando mail() como respaldo');

$fecha = (new DateTime('now', new DateTimeZone('America/Mazatlan')))->format('d/m/Y H:i');
$wa = 'https://wa.me/' . (strlen($tel) === 10 ? '52' . $tel : $tel);
$h = fn(string $s): string => htmlspecialchars($s, ENT_QUOTES, 'UTF-8');

// 1. Aviso interno a info@
try {
    $m = new_mail($cred);
    $m->addAddress(INFO_EMAIL);
    $m->addReplyTo($correo, $nombre);
    $m->Subject = "Nueva solicitud de dossier: $nombre";
    $m->Body = "Nueva solicitud del dossier de ÁUREA Centro Histórico\n\n"
             . "Nombre:   $nombre\n"
             . "WhatsApp: $tel  ($wa)\n"
             . "Correo:   $correo\n"
             . "Fecha:    $fecha (hora de Mazatlán)\n"
             . "Origen:   $origen\n"
             . 'Idioma:   ' . ($lang === 'en' ? 'inglés' : 'español') . "\n"
             . "Dossier enviado a la persona: " . ($enviarDossier ? 'sí' : 'no (ya lo pidió hoy)') . "\n\n"
             . "Responde a este correo para escribirle directamente a $correo.\n";
    $m->send();
} catch (MailException $e) {
    error_log('dossier.php aviso: ' . $e->getMessage());
    reply(502, ['ok' => false, 'error' => 'envio']);
}

// 2. Dossier para la persona (texto fijo: no incluye datos escritos por el visitante)
if ($enviarDossier) {
    try {
        $d = new_mail($cred);
        $d->addAddress($correo);
        $d->addReplyTo(INFO_EMAIL, FROM_NAME);
        $d->Subject = $T('Tu dossier de ÁUREA Centro Histórico');
        $d->isHTML(true);
        $d->Body = '<div style="font-family:Georgia,serif;color:#2A2420;max-width:560px;margin:0 auto;padding:24px;background:#FFF5EA">'
                 . '<p style="font-size:13px;letter-spacing:.2em;text-transform:uppercase;color:#B4530F;margin:0 0 12px">ÁUREA Centro Histórico</p>'
                 . '<p style="font-size:18px;line-height:1.5">' . $T('Gracias por tu interés en <b><i>ÁUREA Centro Histórico</i></b>, residencias boutique dentro de una joya Art Déco en el corazón de Mazatlán.') . '</p>'
                 . '<p style="font-size:18px;line-height:1.5">' . $T('Aquí tienes el dossier con los planos, las amenidades y todo el proyecto:') . '</p>'
                 . '<p style="text-align:center;margin:28px 0"><a href="' . $h(DOSSIER_URL) . '" style="background:#2A2A2A;color:#FFF5EA;text-decoration:none;padding:14px 28px;border-radius:99px;font-family:Arial,sans-serif;font-size:13px;letter-spacing:.15em;text-transform:uppercase">' . $h($T('Descargar dossier (PDF)')) . '</a></p>'
                 . ($lang === 'en' ? '<p style="font-size:16px;line-height:1.5;font-style:italic">' . $h($T('El dossier está en español; con gusto resolvemos tus dudas en inglés.')) . '</p>' : '')
                 . '<p style="font-size:16px;line-height:1.5">' . $h($T('¿Quieres agendar una visita o resolver dudas? Escríbenos por WhatsApp al {whatsapp} o responde a este correo.', ['whatsapp' => WHATSAPP])) . '</p>'
                 . '<p style="font-size:13px;color:#8F6A66;margin-top:28px">' . $h($T('Recibiste este correo porque solicitaste el dossier en aureacentrohistorico.mx.')) . '</p>'
                 . '</div>';
        $d->AltBody = strip_tags($T('Gracias por tu interés en <b><i>ÁUREA Centro Histórico</i></b>, residencias boutique dentro de una joya Art Déco en el corazón de Mazatlán.')) . "\n\n"
                    . $T('Aquí tienes el dossier con los planos, las amenidades y todo el proyecto:') . "\n" . DOSSIER_URL . "\n\n"
                    . ($lang === 'en' ? $T('El dossier está en español; con gusto resolvemos tus dudas en inglés.') . "\n\n" : '')
                    . $T('¿Quieres agendar una visita o resolver dudas? Escríbenos por WhatsApp al {whatsapp} o responde a este correo.', ['whatsapp' => WHATSAPP]) . "\n\n"
                    . $T('Recibiste este correo porque solicitaste el dossier en aureacentrohistorico.mx.');
        $d->send();
    } catch (MailException $e) {
        // El aviso a info@ ya salió: el equipo puede mandar el dossier a mano.
        error_log('dossier.php dossier: ' . $e->getMessage());
    }
}

reply(200, ['ok' => true]);
