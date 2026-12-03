#!/usr/bin/env python3
"""
TurnoSimple - Servidor Web Autónomo (Python 3 + SQLite)
Sin dependencias externas. Listo para ejecutar con F5 en VS Code / Antigravity
o mediante iniciar.bat / iniciar.sh.
"""

import hashlib
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import sys
import threading
import webbrowser
from datetime import date, datetime, time, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
DB_DIR = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_DIR, "turnos.db")

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))


def hash_password(plain: str) -> str:
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def slugify(text: str) -> str:
    text = text.lower().strip()
    replacements = {
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u",
        "ñ": "n", "ü": "u"
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or f"negocio-{secrets.token_hex(3)}"


def get_db() -> sqlite3.Connection:
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS categorias_negocio (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        icono TEXT DEFAULT 'store',
        descripcion TEXT
    );

    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        rol TEXT DEFAULT 'dueno',
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS negocios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL,
        categoria_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        slug TEXT NOT NULL UNIQUE,
        descripcion TEXT,
        direccion TEXT,
        telefono TEXT,
        color_primario TEXT DEFAULT '#2563eb',
        activo INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
        FOREIGN KEY (categoria_id) REFERENCES categorias_negocio(id)
    );

    CREATE TABLE IF NOT EXISTS servicios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        negocio_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        descripcion TEXT,
        duracion_minutos INTEGER NOT NULL DEFAULT 30,
        precio REAL NOT NULL DEFAULT 0.0,
        activo INTEGER DEFAULT 1,
        FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS horarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        negocio_id INTEGER NOT NULL,
        dia_semana INTEGER NOT NULL,
        hora_inicio TEXT NOT NULL,
        hora_fin TEXT NOT NULL,
        activo INTEGER DEFAULT 1,
        UNIQUE(negocio_id, dia_semana),
        FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS clientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        negocio_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        telefono TEXT NOT NULL,
        email TEXT,
        notas TEXT,
        created_at TEXT DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS citas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        negocio_id INTEGER NOT NULL,
        servicio_id INTEGER NOT NULL,
        cliente_id INTEGER NOT NULL,
        fecha TEXT NOT NULL,
        hora_inicio TEXT NOT NULL,
        hora_fin TEXT NOT NULL,
        estado TEXT DEFAULT 'pendiente',
        codigo_reserva TEXT NOT NULL UNIQUE,
        notas TEXT,
        created_at TEXT DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE,
        FOREIGN KEY (servicio_id) REFERENCES servicios(id),
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    );
    """)

    # Seed initial data if empty
    count = cur.execute("SELECT COUNT(*) FROM categorias_negocio").fetchone()[0]
    if count == 0:
        categorias = [
            (1, "Barbería y Estética", "scissors", "Cortes de cabello, arreglo de barba y cuidado personal"),
            (2, "Salud y Odontología", "heart-pulse", "Consultorios médicos, clínicas dentales y fisioterapia"),
            (3, "Salón de Belleza y Spa", "sparkles", "Manicure, pedicure, tratamientos faciales y masajes"),
            (4, "Taller y Automotriz", "wrench", "Mantenimiento preventivo, diagnóstico y lavado"),
            (5, "Asesoría y Servicios", "briefcase", "Consultoría legal, contable y tutorías personalizadas"),
        ]
        cur.executemany(
            "INSERT INTO categorias_negocio (id, nombre, icono, descripcion) VALUES (?, ?, ?, ?)",
            categorias,
        )

        demo_hash = hash_password("123456")
        cur.executemany(
            "INSERT INTO usuarios (id, nombre, email, password_hash, rol) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "Carlos Mendoza", "carlos@elestilo.com", demo_hash, "dueno"),
                (2, "Dra. Sofía Ramírez", "sofia@clinicasonrisa.com", demo_hash, "dueno"),
            ],
        )

        cur.executemany(
            """INSERT INTO negocios
               (id, usuario_id, categoria_id, nombre, slug, descripcion, direccion, telefono, color_primario)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    1, 1, 1, "Barbería El Estilo", "barberia-el-estilo",
                    "Cortes clásicos y modernos, perfilado de barba con ritual de toalla caliente.",
                    "Av. Roosevelt Sur #104, San Miguel", "+503 2661-4400", "#1d4ed8"
                ),
                (
                    2, 2, 2, "Clínica Dental Sonrisa", "clinica-sonrisa",
                    "Odontología general, limpieza ultrasónica y ortodoncia sin largas esperas.",
                    "Colonia Médica, Local 12, San Miguel", "+503 2665-8820", "#0f766e"
                ),
            ],
        )

        cur.executemany(
            "INSERT INTO servicios (id, negocio_id, nombre, descripcion, duracion_minutos, precio) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, 1, "Corte Clásico / Degradado", "Corte personalizado con lavado incluido", 30, 8.00),
                (2, 1, "Corte + Arreglo de Barba", "Servicio completo con toalla caliente", 45, 13.50),
                (3, 1, "Perfilado de Barba y Cejas", "Definición con navaja y bálsamo hidratante", 20, 5.00),
                (4, 2, "Consulta y Diagnóstico General", "Evaluación clínica completa y plan de tratamiento", 30, 15.00),
                (5, 2, "Limpieza Dental Ultrasónica", "Profilaxis profunda y pulido dental", 45, 30.00),
                (6, 2, "Blanqueamiento Express", "Sesión aclaradora en consultorio", 60, 65.00),
            ],
        )

        horarios_seed = []
        # Negocio 1: Lunes(1) a Sábado(6)
        for dia in range(0, 7):
            if dia == 0:
                horarios_seed.append((1, dia, "09:00", "14:00", 0))
            elif dia == 6:
                horarios_seed.append((1, dia, "09:00", "16:00", 1))
            else:
                horarios_seed.append((1, dia, "09:00", "18:00", 1))
        # Negocio 2: Lunes(1) a Sábado(6)
        for dia in range(0, 7):
            if dia == 0:
                horarios_seed.append((2, dia, "08:00", "12:00", 0))
            elif dia == 6:
                horarios_seed.append((2, dia, "08:30", "12:30", 1))
            else:
                horarios_seed.append((2, dia, "08:00", "17:00", 1))

        cur.executemany(
            "INSERT INTO horarios (negocio_id, dia_semana, hora_inicio, hora_fin, activo) VALUES (?, ?, ?, ?, ?)",
            horarios_seed,
        )

        cur.executemany(
            "INSERT INTO clientes (id, negocio_id, nombre, telefono, email) VALUES (?, ?, ?, ?, ?)",
            [
                (1, 1, "Mateo Hernández", "7845-1122", "mateo@correo.com"),
                (2, 1, "Diego Alvarado", "7210-3344", "diego@correo.com"),
                (3, 2, "Valeria Castillo", "7901-5566", "valeria@correo.com"),
            ],
        )

        hoy = date.today().isoformat()
        manana = (date.today() + timedelta(days=1)).isoformat()
        cur.executemany(
            """INSERT INTO citas
               (negocio_id, servicio_id, cliente_id, fecha, hora_inicio, hora_fin, estado, codigo_reserva, notas)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (1, 2, 1, hoy, "10:00", "10:45", "confirmada", "TS-1001", "Cliente frecuente"),
                (1, 1, 2, hoy, "11:00", "11:30", "pendiente", "TS-1002", "Corte degradado medio"),
                (1, 1, 1, manana, "15:00", "15:30", "pendiente", "TS-1003", ""),
                (2, 5, 3, hoy, "09:30", "10:15", "confirmada", "TS-2001", "Control semestral"),
            ],
        )

    conn.commit()
    conn.close()


def parse_hhmm(hhmm: str) -> int:
    parts = hhmm.strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def format_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def calcular_slots_disponibles(conn: sqlite3.Connection, negocio_id: int, fecha_str: str, duracion_min: int):
    try:
        target_date = datetime.strptime(fecha_str, "%Y-%m-%d").date()
    except ValueError:
        return []

    # Python weekday(): Mon=0..Sun=6 -> DB dia_semana: Sun=0, Mon=1..Sat=6
    dia_semana = (target_date.weekday() + 1) % 7
    horario = conn.execute(
        "SELECT hora_inicio, hora_fin, activo FROM horarios WHERE negocio_id = ? AND dia_semana = ?",
        (negocio_id, dia_semana),
    ).fetchone()

    if not horario or not horario["activo"]:
        return []

    start_min = parse_hhmm(horario["hora_inicio"])
    end_min = parse_hhmm(horario["hora_fin"])

    citas = conn.execute(
        """SELECT hora_inicio, hora_fin FROM citas
           WHERE negocio_id = ? AND fecha = ? AND estado != 'cancelada'""",
        (negocio_id, fecha_str),
    ).fetchall()

    ocupados = [(parse_hhmm(c["hora_inicio"]), parse_hhmm(c["hora_fin"])) for c in citas]

    now = datetime.now()
    is_today = target_date == now.date()
    now_min = now.hour * 60 + now.minute

    slots = []
    step = 15 if duracion_min <= 20 else 30
    cursor = start_min
    while cursor + duracion_min <= end_min:
        slot_end = cursor + duracion_min
        if is_today and cursor <= now_min + 10:
            cursor += step
            continue

        conflict = False
        for occ_start, occ_end in ocupados:
            if cursor < occ_end and slot_end > occ_start:
                conflict = True
                break

        slots.append({
            "hora_inicio": format_hhmm(cursor),
            "hora_fin": format_hhmm(slot_end),
            "disponible": not conflict
        })
        cursor += step

    return slots


class TurnoSimpleHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        sys.stdout.write(f"[TurnoSimple] {self.address_string()} - {format % args}\n")

    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path.startswith("/api/"):
            self.handle_api_get(path, qs)
        else:
            self.serve_static(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/"):
            self.handle_api_post(path)
        else:
            self.send_json({"error": "Ruta no encontrada"}, 404)

    def handle_api_get(self, path: str, qs: dict) -> None:
        conn = get_db()
        try:
            if path == "/api/categorias":
                rows = conn.execute("SELECT * FROM categorias_negocio ORDER BY id").fetchall()
                self.send_json({"ok": True, "categorias": [dict(r) for r in rows]})

            elif path == "/api/negocios":
                rows = conn.execute("""
                    SELECT n.*, c.nombre AS categoria_nombre, c.icono AS categoria_icono,
                           (SELECT COUNT(*) FROM servicios s WHERE s.negocio_id = n.id AND s.activo = 1) AS total_servicios
                    FROM negocios n
                    JOIN categorias_negocio c ON c.id = n.categoria_id
                    WHERE n.activo = 1
                    ORDER BY n.id ASC
                """).fetchall()
                self.send_json({"ok": True, "negocios": [dict(r) for r in rows]})

            elif path.startswith("/api/negocios/"):
                slug = path.split("/api/negocios/", 1)[1].strip("/")
                neg = conn.execute("""
                    SELECT n.*, c.nombre AS categoria_nombre
                    FROM negocios n
                    JOIN categorias_negocio c ON c.id = n.categoria_id
                    WHERE n.slug = ? AND n.activo = 1
                """, (slug,)).fetchone()
                if not neg:
                    self.send_json({"ok": False, "error": "Negocio no encontrado"}, 404)
                    return
                servicios = conn.execute(
                    "SELECT * FROM servicios WHERE negocio_id = ? AND activo = 1 ORDER BY id",
                    (neg["id"],),
                ).fetchall()
                horarios = conn.execute(
                    "SELECT * FROM horarios WHERE negocio_id = ? ORDER BY dia_semana",
                    (neg["id"],),
                ).fetchall()
                self.send_json({
                    "ok": True,
                    "negocio": dict(neg),
                    "servicios": [dict(s) for s in servicios],
                    "horarios": [dict(h) for h in horarios],
                })

            elif path == "/api/horarios-disponibles":
                slug = qs.get("slug", [""])[0]
                fecha_str = qs.get("fecha", [""])[0]
                servicio_id = int(qs.get("servicio_id", [0])[0] or 0)

                neg = conn.execute("SELECT id FROM negocios WHERE slug = ?", (slug,)).fetchone()
                srv = conn.execute("SELECT duracion_minutos FROM servicios WHERE id = ?", (servicio_id,)).fetchone()
                if not neg or not srv or not fecha_str:
                    self.send_json({"ok": False, "error": "Parámetros inválidos"}, 400)
                    return

                slots = calcular_slots_disponibles(conn, neg["id"], fecha_str, srv["duracion_minutos"])
                self.send_json({"ok": True, "fecha": fecha_str, "slots": slots})

            elif path == "/api/citas/consultar":
                codigo = qs.get("codigo", [""])[0].strip().upper()
                cita = conn.execute("""
                    SELECT ci.*, n.nombre AS negocio_nombre, n.direccion AS negocio_direccion,
                           n.telefono AS negocio_telefono, s.nombre AS servicio_nombre,
                           s.precio AS servicio_precio, cl.nombre AS cliente_nombre
                    FROM citas ci
                    JOIN negocios n ON n.id = ci.negocio_id
                    JOIN servicios s ON s.id = ci.servicio_id
                    JOIN clientes cl ON cl.id = ci.cliente_id
                    WHERE UPPER(ci.codigo_reserva) = ?
                """, (codigo,)).fetchone()
                if not cita:
                    self.send_json({"ok": False, "error": "Código de reserva no encontrado"}, 404)
                    return
                self.send_json({"ok": True, "cita": dict(cita)})

            elif path == "/api/admin/dashboard":
                negocio_id = int(qs.get("negocio_id", [0])[0] or 0)
                neg = conn.execute("""
                    SELECT n.*, c.nombre AS categoria_nombre
                    FROM negocios n
                    JOIN categorias_negocio c ON c.id = n.categoria_id
                    WHERE n.id = ?
                """, (negocio_id,)).fetchone()
                if not neg:
                    self.send_json({"ok": False, "error": "Negocio no encontrado"}, 404)
                    return

                citas = conn.execute("""
                    SELECT ci.*, s.nombre AS servicio_nombre, s.precio AS servicio_precio,
                           s.duracion_minutos, cl.nombre AS cliente_nombre,
                           cl.telefono AS cliente_telefono, cl.email AS cliente_email
                    FROM citas ci
                    JOIN servicios s ON s.id = ci.servicio_id
                    JOIN clientes cl ON cl.id = ci.cliente_id
                    WHERE ci.negocio_id = ?
                    ORDER BY ci.fecha DESC, ci.hora_inicio ASC
                """, (negocio_id,)).fetchall()

                servicios = conn.execute(
                    "SELECT * FROM servicios WHERE negocio_id = ? ORDER BY id",
                    (negocio_id,),
                ).fetchall()
                horarios = conn.execute(
                    "SELECT * FROM horarios WHERE negocio_id = ? ORDER BY dia_semana",
                    (negocio_id,),
                ).fetchall()

                hoy = date.today().isoformat()
                citas_list = [dict(c) for c in citas]
                stats = {
                    "total_citas": len(citas_list),
                    "citas_hoy": sum(1 for c in citas_list if c["fecha"] == hoy and c["estado"] != "cancelada"),
                    "pendientes": sum(1 for c in citas_list if c["estado"] == "pendiente"),
                    "confirmadas": sum(1 for c in citas_list if c["estado"] == "confirmada"),
                    "ingresos_estimados": round(
                        sum(float(c["servicio_precio"]) for c in citas_list if c["estado"] in ("confirmada", "completada")),
                        2
                    ),
                }

                self.send_json({
                    "ok": True,
                    "negocio": dict(neg),
                    "stats": stats,
                    "citas": citas_list,
                    "servicios": [dict(s) for s in servicios],
                    "horarios": [dict(h) for h in horarios],
                })

            else:
                self.send_json({"ok": False, "error": "Endpoint no encontrado"}, 404)
        finally:
            conn.close()

    def handle_api_post(self, path: str) -> None:
        conn = get_db()
        try:
            data = self.read_json()

            if path == "/api/auth/login":
                email = (data.get("email") or "").strip().lower()
                password = data.get("password") or ""
                user = conn.execute("SELECT * FROM usuarios WHERE LOWER(email) = ?", (email,)).fetchone()
                if not user or user["password_hash"] != hash_password(password):
                    self.send_json({"ok": False, "error": "Correo o contraseña incorrectos"}, 401)
                    return
                negocio = conn.execute("SELECT * FROM negocios WHERE usuario_id = ? LIMIT 1", (user["id"],)).fetchone()
                self.send_json({
                    "ok": True,
                    "token": secrets.token_hex(16),
                    "usuario": {"id": user["id"], "nombre": user["nombre"], "email": user["email"]},
                    "negocio": dict(negocio) if negocio else None,
                })

            elif path == "/api/negocios/registro":
                dueno_nombre = (data.get("dueno_nombre") or "").strip()
                email = (data.get("email") or "").strip().lower()
                password = data.get("password") or "123456"
                negocio_nombre = (data.get("negocio_nombre") or "").strip()
                categoria_id = int(data.get("categoria_id") or 1)
                descripcion = (data.get("descripcion") or "").strip()
                direccion = (data.get("direccion") or "").strip()
                telefono = (data.get("telefono") or "").strip()
                color_primario = (data.get("color_primario") or "#2563eb").strip()
                servicios_in = data.get("servicios") or []

                if not dueno_nombre or not email or not negocio_nombre:
                    self.send_json({"ok": False, "error": "Completa los campos obligatorios"}, 400)
                    return

                exists = conn.execute("SELECT id FROM usuarios WHERE LOWER(email) = ?", (email,)).fetchone()
                if exists:
                    self.send_json({"ok": False, "error": "Ese correo electrónico ya está registrado"}, 409)
                    return

                base_slug = slugify(negocio_nombre)
                slug = base_slug
                suffix = 2
                while conn.execute("SELECT id FROM negocios WHERE slug = ?", (slug,)).fetchone():
                    slug = f"{base_slug}-{suffix}"
                    suffix += 1

                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO usuarios (nombre, email, password_hash, rol) VALUES (?, ?, ?, 'dueno')",
                    (dueno_nombre, email, hash_password(password)),
                )
                usuario_id = cur.lastrowid

                cur.execute(
                    """INSERT INTO negocios
                       (usuario_id, categoria_id, nombre, slug, descripcion, direccion, telefono, color_primario)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (usuario_id, categoria_id, negocio_nombre, slug, descripcion, direccion, telefono, color_primario),
                )
                negocio_id = cur.lastrowid

                # Horario estándar Lunes a Sábado
                for dia in range(0, 7):
                    activo = 0 if dia == 0 else 1
                    h_fin = "14:00" if dia == 6 else "18:00"
                    cur.execute(
                        "INSERT INTO horarios (negocio_id, dia_semana, hora_inicio, hora_fin, activo) VALUES (?, ?, '09:00', ?, ?)",
                        (negocio_id, dia, h_fin, activo),
                    )

                if not servicios_in:
                    servicios_in = [
                        {"nombre": "Servicio General", "descripcion": "Atención personalizada", "duracion_minutos": 30, "precio": 10.0}
                    ]

                for srv in servicios_in:
                    if (srv.get("nombre") or "").strip():
                        cur.execute(
                            "INSERT INTO servicios (negocio_id, nombre, descripcion, duracion_minutos, precio) VALUES (?, ?, ?, ?, ?)",
                            (
                                negocio_id,
                                srv["nombre"].strip(),
                                (srv.get("descripcion") or "").strip(),
                                int(srv.get("duracion_minutos") or 30),
                                float(srv.get("precio") or 0),
                            ),
                        )

                conn.commit()
                neg = conn.execute("SELECT * FROM negocios WHERE id = ?", (negocio_id,)).fetchone()
                self.send_json({
                    "ok": True,
                    "token": secrets.token_hex(16),
                    "usuario": {"id": usuario_id, "nombre": dueno_nombre, "email": email},
                    "negocio": dict(neg),
                }, 201)

            elif path == "/api/citas":
                slug = (data.get("slug") or "").strip()
                servicio_id = int(data.get("servicio_id") or 0)
                fecha_str = (data.get("fecha") or "").strip()
                hora_inicio = (data.get("hora_inicio") or "").strip()
                cliente_nombre = (data.get("cliente_nombre") or "").strip()
                cliente_telefono = (data.get("cliente_telefono") or "").strip()
                cliente_email = (data.get("cliente_email") or "").strip()
                notas = (data.get("notas") or "").strip()

                if not (slug and servicio_id and fecha_str and hora_inicio and cliente_nombre and cliente_telefono):
                    self.send_json({"ok": False, "error": "Todos los datos de la cita son obligatorios"}, 400)
                    return

                neg = conn.execute("SELECT * FROM negocios WHERE slug = ?", (slug,)).fetchone()
                srv = conn.execute(
                    "SELECT * FROM servicios WHERE id = ? AND negocio_id = ?",
                    (servicio_id, neg["id"] if neg else 0),
                ).fetchone()
                if not neg or not srv:
                    self.send_json({"ok": False, "error": "Negocio o servicio no válido"}, 404)
                    return

                start_min = parse_hhmm(hora_inicio)
                end_min = start_min + int(srv["duracion_minutos"])
                hora_fin = format_hhmm(end_min)

                # Verify slot is still free
                slots = calcular_slots_disponibles(conn, neg["id"], fecha_str, srv["duracion_minutos"])
                if not any(s["hora_inicio"] == hora_inicio and s["disponible"] for s in slots):
                    self.send_json({"ok": False, "error": "Ese horario ya no está disponible. Elige otro."}, 409)
                    return

                cur = conn.cursor()
                cliente = cur.execute(
                    "SELECT id FROM clientes WHERE negocio_id = ? AND telefono = ?",
                    (neg["id"], cliente_telefono),
                ).fetchone()
                if cliente:
                    cliente_id = cliente["id"]
                    cur.execute(
                        "UPDATE clientes SET nombre = ?, email = ? WHERE id = ?",
                        (cliente_nombre, cliente_email, cliente_id),
                    )
                else:
                    cur.execute(
                        "INSERT INTO clientes (negocio_id, nombre, telefono, email) VALUES (?, ?, ?, ?)",
                        (neg["id"], cliente_nombre, cliente_telefono, cliente_email),
                    )
                    cliente_id = cur.lastrowid

                codigo = f"TS-{secrets.randbelow(9000) + 1000}"
                while cur.execute("SELECT id FROM citas WHERE codigo_reserva = ?", (codigo,)).fetchone():
                    codigo = f"TS-{secrets.randbelow(9000) + 1000}"

                cur.execute(
                    """INSERT INTO citas
                       (negocio_id, servicio_id, cliente_id, fecha, hora_inicio, hora_fin, estado, codigo_reserva, notas)
                       VALUES (?, ?, ?, ?, ?, ?, 'confirmada', ?, ?)""",
                    (neg["id"], srv["id"], cliente_id, fecha_str, hora_inicio, hora_fin, codigo, notas),
                )
                conn.commit()

                self.send_json({
                    "ok": True,
                    "reserva": {
                        "codigo_reserva": codigo,
                        "negocio_nombre": neg["nombre"],
                        "negocio_direccion": neg["direccion"],
                        "servicio_nombre": srv["nombre"],
                        "servicio_precio": srv["precio"],
                        "duracion_minutos": srv["duracion_minutos"],
                        "fecha": fecha_str,
                        "hora_inicio": hora_inicio,
                        "hora_fin": hora_fin,
                        "cliente_nombre": cliente_nombre,
                        "cliente_telefono": cliente_telefono,
                        "estado": "confirmada",
                    },
                }, 201)

            elif path == "/api/admin/citas/estado":
                cita_id = int(data.get("cita_id") or 0)
                estado = (data.get("estado") or "").strip()
                if estado not in ("pendiente", "confirmada", "completada", "cancelada"):
                    self.send_json({"ok": False, "error": "Estado no válido"}, 400)
                    return
                conn.execute("UPDATE citas SET estado = ? WHERE id = ?", (estado, cita_id))
                conn.commit()
                self.send_json({"ok": True})

            elif path == "/api/admin/servicios":
                action = data.get("action") or "create"
                if action == "toggle":
                    servicio_id = int(data.get("servicio_id") or 0)
                    conn.execute("UPDATE servicios SET activo = CASE WHEN activo = 1 THEN 0 ELSE 1 END WHERE id = ?", (servicio_id,))
                    conn.commit()
                    self.send_json({"ok": True})
                else:
                    negocio_id = int(data.get("negocio_id") or 0)
                    nombre = (data.get("nombre") or "").strip()
                    descripcion = (data.get("descripcion") or "").strip()
                    duracion = int(data.get("duracion_minutos") or 30)
                    precio = float(data.get("precio") or 0)
                    if not negocio_id or not nombre:
                        self.send_json({"ok": False, "error": "Nombre del servicio requerido"}, 400)
                        return
                    conn.execute(
                        "INSERT INTO servicios (negocio_id, nombre, descripcion, duracion_minutos, precio) VALUES (?, ?, ?, ?, ?)",
                        (negocio_id, nombre, descripcion, duracion, precio),
                    )
                    conn.commit()
                    self.send_json({"ok": True}, 201)

            elif path == "/api/admin/horarios":
                negocio_id = int(data.get("negocio_id") or 0)
                horarios = data.get("horarios") or []
                for h in horarios:
                    conn.execute(
                        """UPDATE horarios SET hora_inicio = ?, hora_fin = ?, activo = ?
                           WHERE negocio_id = ? AND dia_semana = ?""",
                        (h["hora_inicio"], h["hora_fin"], int(h["activo"]), negocio_id, int(h["dia_semana"])),
                    )
                conn.commit()
                self.send_json({"ok": True})

            else:
                self.send_json({"ok": False, "error": "Endpoint no encontrado"}, 404)
        finally:
            conn.close()

    def serve_static(self, req_path: str) -> None:
        if req_path == "/" or req_path == "":
            req_path = "/index.html"

        safe_rel = os.path.normpath(req_path.lstrip("/"))
        if safe_rel.startswith(".."):
            self.send_response(403)
            self.end_headers()
            return

        file_path = os.path.join(PUBLIC_DIR, safe_rel)
        if os.path.isdir(file_path):
            file_path = os.path.join(file_path, "index.html")

        if not os.path.isfile(file_path):
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"404 - Archivo no encontrado")
            return

        mime, _ = mimetypes.guess_type(file_path)
        mime = mime or "application/octet-stream"
        if mime.startswith("text/") or mime in ("application/javascript", "application/json"):
            mime += "; charset=utf-8"

        with open(file_path, "rb") as f:
            content = f.read()

        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main():
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), TurnoSimpleHandler)
    url = f"http://{HOST}:{PORT}"
    print("=" * 60)
    print("  TurnoSimple - Sistema de Gestión de Citas y Códigos QR")
    print(f"  Servidor activo en: {url}")
    print("  Presiona Ctrl+C para detener el servidor.")
    print("=" * 60)

    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido correctamente.")
        server.server_close()


if __name__ == "__main__":
    main()
