<?php
require_once __DIR__ . '/config.php';

$data = get_json_body();
$action = $data['action'] ?? 'create';

if ($action === 'toggle') {
    $stmt = $pdo->prepare('UPDATE servicios SET activo = 1 - activo WHERE id = ?');
    $stmt->execute([intval($data['servicio_id'])]);
    json_response(['ok' => true]);
} elseif ($action === 'horarios') {
    $nid = intval($data['negocio_id'] ?? 0);
    $stmt = $pdo->prepare('UPDATE horarios SET hora_inicio = ?, hora_fin = ?, activo = ? WHERE negocio_id = ? AND dia_semana = ?');
    foreach (($data['horarios'] ?? []) as $h) {
        $stmt->execute([$h['hora_inicio'], $h['hora_fin'], intval($h['activo']), $nid, intval($h['dia_semana'])]);
    }
    json_response(['ok' => true]);
} else {
    $stmt = $pdo->prepare('INSERT INTO servicios (negocio_id, nombre, descripcion, duracion_minutos, precio) VALUES (?, ?, ?, ?, ?)');
    $stmt->execute([
        intval($data['negocio_id']),
        trim($data['nombre']),
        trim($data['descripcion'] ?? ''),
        intval($data['duracion_minutos'] ?? 30),
        floatval($data['precio'] ?? 0)
    ]);
    json_response(['ok' => true], 201);
}
