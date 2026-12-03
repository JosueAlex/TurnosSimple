<?php
require_once __DIR__ . '/config.php';

$method = $_SERVER['REQUEST_METHOD'];

if ($method === 'GET') {
    if (isset($_GET['categorias'])) {
        $cats = $pdo->query('SELECT * FROM categorias_negocio ORDER BY id')->fetchAll();
        json_response(['ok' => true, 'categorias' => $cats]);
    }

    if (!empty($_GET['slug'])) {
        $stmt = $pdo->prepare("
            SELECT n.*, c.nombre AS categoria_nombre
            FROM negocios n
            JOIN categorias_negocio c ON c.id = n.categoria_id
            WHERE n.slug = ? AND n.activo = 1
        ");
        $stmt->execute([$_GET['slug']]);
        $neg = $stmt->fetch();
        if (!$neg) {
            json_response(['ok' => false, 'error' => 'Negocio no encontrado'], 404);
        }
        $srvs = $pdo->prepare('SELECT * FROM servicios WHERE negocio_id = ? AND activo = 1 ORDER BY id');
        $srvs->execute([$neg['id']]);
        $hors = $pdo->prepare('SELECT * FROM horarios WHERE negocio_id = ? ORDER BY dia_semana');
        $hors->execute([$neg['id']]);
        json_response([
            'ok' => true,
            'negocio' => $neg,
            'servicios' => $srvs->fetchAll(),
            'horarios' => $hors->fetchAll()
        ]);
    }

    $rows = $pdo->query("
        SELECT n.*, c.nombre AS categoria_nombre, c.icono AS categoria_icono,
               (SELECT COUNT(*) FROM servicios s WHERE s.negocio_id = n.id AND s.activo = 1) AS total_servicios
        FROM negocios n
        JOIN categorias_negocio c ON c.id = n.categoria_id
        WHERE n.activo = 1
        ORDER BY n.id ASC
    ")->fetchAll();
    json_response(['ok' => true, 'negocios' => $rows]);
}

if ($method === 'POST') {
    $data = get_json_body();
    $dueno = trim($data['dueno_nombre'] ?? '');
    $email = strtolower(trim($data['email'] ?? ''));
    $pass = $data['password'] ?? '123456';
    $nombre = trim($data['negocio_nombre'] ?? '');
    $catId = intval($data['categoria_id'] ?? 1);
    $desc = trim($data['descripcion'] ?? '');
    $dir = trim($data['direccion'] ?? '');
    $tel = trim($data['telefono'] ?? '');
    $color = trim($data['color_primario'] ?? '#2563eb');
    $servicios = $data['servicios'] ?? [];

    if (!$dueno || !$email || !$nombre) {
        json_response(['ok' => false, 'error' => 'Completa los campos obligatorios'], 400);
    }

    $check = $pdo->prepare('SELECT id FROM usuarios WHERE LOWER(email) = ?');
    $check->execute([$email]);
    if ($check->fetch()) {
        json_response(['ok' => false, 'error' => 'Ese correo ya está registrado'], 409);
    }

    $slug = trim(preg_replace('/[^a-z0-9]+/', '-', strtolower($nombre)), '-');
    $pdo->beginTransaction();
    try {
        $stmtU = $pdo->prepare("INSERT INTO usuarios (nombre, email, password_hash, rol) VALUES (?, ?, ?, 'dueno')");
        $stmtU->execute([$dueno, $email, hash('sha256', $pass)]);
        $uid = $pdo->lastInsertId();

        $stmtN = $pdo->prepare("INSERT INTO negocios (usuario_id, categoria_id, nombre, slug, descripcion, direccion, telefono, color_primario) VALUES (?, ?, ?, ?, ?, ?, ?, ?)");
        $stmtN->execute([$uid, $catId, $nombre, $slug, $desc, $dir, $tel, $color]);
        $nid = $pdo->lastInsertId();

        $stmtH = $pdo->prepare('INSERT INTO horarios (negocio_id, dia_semana, hora_inicio, hora_fin, activo) VALUES (?, ?, ?, ?, ?)');
        for ($d = 0; $d <= 6; $d++) {
            $stmtH->execute([$nid, $d, '09:00:00', $d === 6 ? '14:00:00' : '18:00:00', $d === 0 ? 0 : 1]);
        }

        $stmtS = $pdo->prepare('INSERT INTO servicios (negocio_id, nombre, descripcion, duracion_minutos, precio) VALUES (?, ?, ?, ?, ?)');
        foreach ($servicios as $s) {
            if (!empty(trim($s['nombre'] ?? ''))) {
                $stmtS->execute([$nid, trim($s['nombre']), trim($s['descripcion'] ?? ''), intval($s['duracion_minutos'] ?? 30), floatval($s['precio'] ?? 0)]);
            }
        }
        $pdo->commit();
        $neg = $pdo->query("SELECT * FROM negocios WHERE id = {$nid}")->fetch();
        json_response(['ok' => true, 'token' => bin2hex(random_bytes(16)), 'usuario' => ['id' => $uid, 'nombre' => $dueno, 'email' => $email], 'negocio' => $neg], 201);
    } catch (Exception $e) {
        $pdo->rollBack();
        json_response(['ok' => false, 'error' => $e->getMessage()], 500);
    }
}
