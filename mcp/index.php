<?php
/**
 * ÁUREA Centro Histórico: servidor MCP mínimo (Streamable HTTP, sin estado).
 *
 * Endpoint: https://aureacentrohistorico.mx/mcp/
 * Solo herramientas de lectura con información pública del sitio. No guarda
 * datos, no usa sesiones y no recibe datos personales.
 */

const PROTOCOL_VERSIONS = ['2025-06-18', '2025-03-26', '2024-11-05'];
const SERVER_INFO = ['name' => 'aurea-centro-historico', 'title' => 'ÁUREA Centro Histórico', 'version' => '1.0.0'];

header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: POST, GET, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Accept, Mcp-Protocol-Version, Mcp-Session-Id');
header('Access-Control-Expose-Headers: Mcp-Protocol-Version');
header('Cache-Control: no-store');

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
if ($method === 'OPTIONS') { http_response_code(204); exit; }
if ($method !== 'POST') {
    // Sin flujo SSE: GET informa cómo usar el endpoint.
    http_response_code(405);
    header('Allow: POST, OPTIONS');
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['error' => 'Use POST con JSON-RPC 2.0 (MCP Streamable HTTP).', 'serverCard' => 'https://aureacentrohistorico.mx/.well-known/mcp/server-card.json'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function tools(): array {
    $empty = ['type' => 'object', 'properties' => new stdClass(), 'additionalProperties' => false];
    $ro = ['readOnlyHint' => true, 'openWorldHint' => false];
    return [
        ['name' => 'get_contact_info', 'title' => 'Contacto', 'description' => 'Teléfono, WhatsApp, redes y dirección de ÁUREA Centro Histórico en Mazatlán.', 'inputSchema' => $empty, 'annotations' => $ro],
        ['name' => 'get_project_overview', 'title' => 'Resumen del proyecto', 'description' => 'Resumen de ÁUREA Centro Histórico: residencias, plantas, amenidades y páginas del sitio.', 'inputSchema' => $empty, 'annotations' => $ro],
    ];
}

function tool_data(string $name): ?array {
    $base = 'https://aureacentrohistorico.mx/';
    switch ($name) {
        case 'get_contact_info':
            return [
                'name' => 'ÁUREA Centro Histórico',
                'telephone' => '+52 669 249 4147',
                'whatsapp' => 'https://wa.me/526692494147',
                'instagram' => 'https://www.instagram.com/aureacentrohistorico/',
                'facebook' => 'https://www.facebook.com/aureacentrohistorico',
                'address' => 'Niños Héroes y Sixto Osuna, Centro Histórico, Mazatlán, Sinaloa, México',
                'operator' => 'R+G (constructora, desarrollos y real estate)',
                'contactPage' => $base . 'contacto.html',
            ];
        case 'get_project_overview':
            return [
                'summary' => '31 residencias boutique dentro de una joya Art Déco en el Centro Histórico de Mazatlán, Sinaloa.',
                'tagline' => 'More than a home, a story.',
                'residences' => ['count' => 31, 'floorPlanDesigns' => 13, 'bedrooms' => '1 a 2', 'maxAreaM2' => 95],
                'amenities' => ['Access & Concierge', 'Outdoor & Social Zone', 'Coffee Station', 'Roof & Experiences'],
                'dossier' => 'Se solicita en ' . $base . '#dossier con nombre, WhatsApp y correo; el usuario envía el formulario.',
                'pages' => [
                    'home' => $base, 'markdown' => $base . 'index.md', 'llms' => $base . 'llms.txt',
                    'about' => $base . 'nosotros.html', 'contact' => $base . 'contacto.html',
                    'terms' => $base . 'terminos.html', 'privacy' => $base . 'aviso-de-privacidad.html',
                ],
                'note' => 'Imágenes ilustrativas; superficies, acabados y especificaciones sujetos a cambio.',
            ];
    }
    return null;
}

function result($id, $result): array { return ['jsonrpc' => '2.0', 'id' => $id, 'result' => $result]; }
function error_resp($id, int $code, string $msg): array { return ['jsonrpc' => '2.0', 'id' => $id, 'error' => ['code' => $code, 'message' => $msg]]; }

function handle($msg): ?array {
    if (!is_array($msg) || ($msg['jsonrpc'] ?? null) !== '2.0' || !isset($msg['method'])) {
        return error_resp($msg['id'] ?? null, -32600, 'Invalid Request');
    }
    $id = $msg['id'] ?? null;
    $isNotification = !array_key_exists('id', $msg);
    $params = $msg['params'] ?? [];

    switch ($msg['method']) {
        case 'initialize':
            $requested = $params['protocolVersion'] ?? '';
            $version = in_array($requested, PROTOCOL_VERSIONS, true) ? $requested : PROTOCOL_VERSIONS[0];
            return result($id, [
                'protocolVersion' => $version,
                'capabilities' => ['tools' => ['listChanged' => false]],
                'serverInfo' => SERVER_INFO,
                'instructions' => 'Información pública de ÁUREA Centro Histórico (Mazatlán). Herramientas de solo lectura.',
            ]);
        case 'ping':
            return $isNotification ? null : result($id, new stdClass());
        case 'tools/list':
            return result($id, ['tools' => tools()]);
        case 'tools/call':
            $data = tool_data((string)($params['name'] ?? ''));
            if ($data === null) return error_resp($id, -32602, 'Unknown tool');
            return result($id, [
                'content' => [['type' => 'text', 'text' => json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT)]],
                'structuredContent' => $data,
                'isError' => false,
            ]);
    }
    if ($isNotification) return null; // notifications/initialized, etc.
    return error_resp($id, -32601, 'Method not found');
}

if (!function_exists('array_is_list')) { // PHP < 8.1
    function array_is_list(array $a): bool { return $a === [] || array_keys($a) === range(0, count($a) - 1); }
}

$body = json_decode(file_get_contents('php://input'), true);
header('Content-Type: application/json; charset=utf-8');
header('Mcp-Protocol-Version: ' . PROTOCOL_VERSIONS[0]);

if ($body === null) {
    http_response_code(400);
    echo json_encode(error_resp(null, -32700, 'Parse error'));
    exit;
}

$isBatch = is_array($body) && array_is_list($body);
$responses = array_values(array_filter(array_map('handle', $isBatch ? $body : [$body])));

if (!$responses) { http_response_code(202); exit; }
echo json_encode($isBatch ? $responses : $responses[0], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
