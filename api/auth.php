<?php
require_once __DIR__ . '/config.php';

$body = get_json_body();
$email = strtolower(trim($body['email'] ?? ''));
$password = $body['password'] ?? '';

$stmt = $pdo->prepare('SELECT * FROM usuarios WHERE LOWER(email) = ? LIMIT 1');
$stmt->execute([$email]);
$user = $stmt->fetch();

if (!$user || $user['password_hash'] !== hash('sha256', $password)) {
    json_response(['ok' => false, 'error' => 'Correo o contraseña incorrectos'], 401);
}

$stmtNeg = $pdo->prepare('SELECT * FROM negocios WHERE usuario_id = ? LIMIT 1');
$stmtNeg->execute([$user['id']]);
$negocio = $stmtNeg->fetch();

json_response([
    'ok' => true,
    'token' => bin2hex(random_bytes(16)),
    'usuario' => ['id' => $user['id'], 'nombre' => $user['nombre'], 'email' => $user['email']],
    'negocio' => $negocio ?: null
]);
