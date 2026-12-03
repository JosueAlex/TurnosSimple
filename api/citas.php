<?php
require_once __DIR__ . '/config.php';

function parse_min($hhmm) {
    $p = explode(':', $hhmm);
    return intval($p[0]) * 60 + intval($p[1]);
}
function fmt_min($m) {
    return sprintf('%02d:%02d', intdiv($m, 60), $m % 60);
}

$method = $_SERVER['REQUEST_METHOD'];

if ($method === 'GET') {
    if (isset($_GET['dashboard'])) {
        $nid = intval($_GET['negocio_id'] ?? 0);
        $neg = $pdo->query("SELECT n.*, c.nombre AS categoria_nombre FROM negocios n JOIN categorias_negocio c ON c.id = n.categoria_id WHERE n.id = {$nid}")->fetch();
        if (!$neg) json_response(['ok' => false, 'error' => 'Negocio no encontrado'], 404);

        $citas = $pdo->query("
            SELECT ci.*, s.nombre AS servicio_nombre, s.precio AS servicio_precio, s.duracion_minutos,
                   cl.nombre AS cliente_nombre, cl.telefono AS cliente_telefono, cl.email AS cliente_email
            FROM citas ci
            JOIN servicios s ON s.id = ci.servicio_id
            JOIN clientes cl ON cl.id = ci.cliente_id
            WHERE ci.negocio_id = {$nid}
            ORDER BY ci.fecha DESC, ci.hora_inicio ASC
        ")->fetchAll();
        $servicios = $pdo->query("SELECT * FROM servicios WHERE negocio_id = {$nid} ORDER BY id")->fetchAll();
        $horarios = $pdo->query("SELECT * FROM horarios WHERE negocio_id = {$nid} ORDER BY dia_semana")->fetchAll();

        $hoy = date('Y-m-d');
        $stats = [
            'total_citas' => count($citas),
            'citas_hoy' => count(array_filter($citas, fn($c) => $c['fecha'] === $hoy && $c['estado'] !== 'cancelada')),
            'pendientes' => count(array_filter($citas, fn($c) => $c['estado'] === 'pendiente')),
            'confirmadas' => count(array_filter($citas, fn($c) => $c['estado'] === 'confirmada')),
            'ingresos_estimados' => array_sum(array_map(fn($c) => in_array($c['estado'], ['confirmada', 'completada']) ? floatval($c['servicio_precio']) : 0, $citas))
        ];
        json_response(['ok' => true, 'negocio' => $neg, 'stats' => $stats, 'citas' => $citas, 'servicios' => $servicios, 'horarios' => $horarios]);
    }

    if (isset($_GET['codigo'])) {
        $cod = strtoupper(trim($_GET['codigo']));
        $stmt = $pdo->prepare("
            SELECT ci.*, n.nombre AS negocio_nombre, n.direccion AS negocio_direccion, n.telefono AS negocio_telefono,
                   s.nombre AS servicio_nombre, s.precio AS servicio_precio, cl.nombre AS cliente_nombre
            FROM citas ci
            JOIN negocios n ON n.id = ci.negocio_id
            JOIN servicios s ON s.id = ci.servicio_id
            JOIN clientes cl ON cl.id = ci.cliente_id
            WHERE UPPER(ci.codigo_reserva) = ?
        ");
        $stmt->execute([$cod]);
        $c = $stmt->fetch();
        if (!$c) json_response(['ok' => false, 'error' => 'Código no encontrado'], 404);
        json_response(['ok' => true, 'cita' => $c]);
    }

    // Slots disponibles
    $slug = $_GET['slug'] ?? '';
    $fecha = $_GET['fecha'] ?? '';
    $srvId = intval($_GET['servicio_id'] ?? 0);
    $neg = $pdo->prepare('SELECT id FROM negocios WHERE slug = ?');
    $neg->execute([$slug]);
    $negRow = $neg->fetch();
    $srv = $pdo->prepare('SELECT duracion_minutos FROM servicios WHERE id = ?');
    $srv->execute([$srvId]);
    $srvRow = $srv->fetch();
    if (!$negRow || !$srvRow || !$fecha) json_response(['ok' => false, 'error' => 'Parámetros inválidos'], 400);

    $diaSemana = intval(date('w', strtotime($fecha)));
    $hor = $pdo->prepare('SELECT * FROM horarios WHERE negocio_id = ? AND dia_semana = ?');
    $hor->execute([$negRow['id'], $diaSemana]);
    $hRow = $hor->fetch();
    if (!$hRow || !$hRow['activo']) json_response(['ok' => true, 'fecha' => $fecha, 'slots' => []]);

    $citasDia = $pdo->prepare("SELECT hora_inicio, hora_fin FROM citas WHERE negocio_id = ? AND fecha = ? AND estado != 'cancelada'");
    $citasDia->execute([$negRow['id'], $fecha]);
    $ocupados = array_map(fn($r) => [parse_min($r['hora_inicio']), parse_min($r['hora_fin'])], $citasDia->fetchAll());

    $dur = intval($srvRow['duracion_minutos']);
    $step = $dur <= 20 ? 15 : 30;
    $start = parse_min($hRow['hora_inicio']);
    $end = parse_min($hRow['hora_fin']);
    $slots = [];
    for ($cur = $start; $cur + $dur <= $end; $cur += $step) {
        $sEnd = $cur + $dur;
        $conflict = false;
        foreach ($ocupados as $o) {
            if ($cur < $o[1] && $sEnd > $o[0]) { $conflict = true; break; }
        }
        $slots[] = ['hora_inicio' => fmt_min($cur), 'hora_fin' => fmt_min($sEnd), 'disponible' => !$conflict];
    }
    json_response(['ok' => true, 'fecha' => $fecha, 'slots' => $slots]);
}

if ($method === 'POST') {
    $data = get_json_body();
    if (($data['action'] ?? '') === 'estado') {
        $stmt = $pdo->prepare('UPDATE citas SET estado = ? WHERE id = ?');
        $stmt->execute([$data['estado'], intval($data['cita_id'])]);
        json_response(['ok' => true]);
    }

    $slug = trim($data['slug'] ?? '');
    $srvId = intval($data['servicio_id'] ?? 0);
    $fecha = trim($data['fecha'] ?? '');
    $hora = trim($data['hora_inicio'] ?? '');
    $cNombre = trim($data['cliente_nombre'] ?? '');
    $cTel = trim($data['cliente_telefono'] ?? '');
    $cEmail = trim($data['cliente_email'] ?? '');
    $notas = trim($data['notas'] ?? '');

    $neg = $pdo->prepare('SELECT * FROM negocios WHERE slug = ?');
    $neg->execute([$slug]);
    $negRow = $neg->fetch();
    $srv = $pdo->prepare('SELECT * FROM servicios WHERE id = ?');
    $srv->execute([$srvId]);
    $srvRow = $srv->fetch();
    if (!$negRow || !$srvRow) json_response(['ok' => false, 'error' => 'Datos inválidos'], 400);

    $horaFin = fmt_min(parse_min($hora) + intval($srvRow['duracion_minutos']));
    $stmtC = $pdo->prepare('INSERT INTO clientes (negocio_id, nombre, telefono, email) VALUES (?, ?, ?, ?)');
    $stmtC->execute([$negRow['id'], $cNombre, $cTel, $cEmail]);
    $cid = $pdo->lastInsertId();

    $codigo = 'TS-' . random_int(1000, 9999);
    $stmtCita = $pdo->prepare("INSERT INTO citas (negocio_id, servicio_id, cliente_id, fecha, hora_inicio, hora_fin, estado, codigo_reserva, notas) VALUES (?, ?, ?, ?, ?, ?, 'confirmada', ?, ?)");
    $stmtCita->execute([$negRow['id'], $srvId, $cid, $fecha, $hora, $horaFin, $codigo, $notas]);

    json_response([
        'ok' => true,
        'reserva' => [
            'codigo_reserva' => $codigo,
            'negocio_nombre' => $negRow['nombre'],
            'negocio_direccion' => $negRow['direccion'],
            'servicio_nombre' => $srvRow['nombre'],
            'servicio_precio' => $srvRow['precio'],
            'duracion_minutos' => $srvRow['duracion_minutos'],
            'fecha' => $fecha,
            'hora_inicio' => $hora,
            'hora_fin' => $horaFin,
            'cliente_nombre' => $cNombre,
            'cliente_telefono' => $cTel,
            'estado' => 'confirmada'
        ]
    ], 201);
}
