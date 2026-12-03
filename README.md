# TurnoSimple — Plataforma de Gestión de Citas y Códigos QR

Sistema modular de agendamiento de turnos diseñado para funcionar **sin dependencias externas** en **Python 3 + SQLite** (ejecutable directamente con `F5` en Visual Studio Code / Antigravity) o en un stack tradicional **PHP + MySQL (XAMPP)**.

---

## Estructura del Proyecto

```text
TurnoSimple/
├── .vscode/
│   └── launch.json         # Configuración F5 para VS Code / Antigravity
├── api/                    # Backend alternativo en PHP + PDO MySQL (XAMPP)
│   ├── config.php
│   ├── auth.php
│   ├── negocios.php
│   ├── citas.php
│   └── servicios.php
├── database/
│   ├── turnos.sql          # Esquema MySQL completo (7 tablas + datos demo)
│   └── turnos.db           # Base de datos SQLite autogenerada por server.py
├── public/                 # Interfaz web responsiva (HTML5 + CSS3 + JS + QR)
│   ├── index.html          # Landing page y directorio de negocios
│   ├── registro.html       # Registro de nuevos negocios
│   ├── reservar.html       # Portal de reservas para clientes (vía enlace o QR)
│   ├── admin.html          # Panel administrativo del dueño + descarga de QR
│   ├── css/styles.css
│   └── js/
│       ├── qr.js           # Generador de códigos QR offline (Canvas / PNG)
│       └── app.js          # Cliente API unificado (detecta Python o PHP)
├── server.py               # Servidor web autónomo en Python 3 + SQLite
├── iniciar.bat             # Ejecutable rápido para Windows
├── iniciar.sh              # Ejecutable rápido para Linux / macOS
└── README.md
```

---

## Opción 1: Ejecución Rápida con Python + SQLite (Recomendada)

1. Abre la carpeta `TurnoSimple` en **Visual Studio Code** o **Antigravity**.
2. Presiona **`F5`** (o ejecuta `iniciar.bat` en Windows / `./iniciar.sh` en Linux).
3. El servidor creará automáticamente `database/turnos.db` con datos de prueba y abrirá `http://127.0.0.1:8000` en tu navegador.

### Cuentas de demostración incluidas:
- **Barbería El Estilo:** `carlos@elestilo.com` / contraseña: `123456`
- **Clínica Dental Sonrisa:** `sofia@clinicasonrisa.com` / contraseña: `123456`

---

## Opción 2: Ejecución en XAMPP (PHP + MySQL)

1. Copia la carpeta `TurnoSimple` dentro de `C:\xampp\htdocs\TurnoSimple`.
2. Abre **phpMyAdmin** (`http://localhost/phpmyadmin`) e importa `database/turnos.sql`.
3. Abre `http://localhost/TurnoSimple/public/index.html` en tu navegador.

---

## Modelo de Base de Datos (7 Tablas)

1. **`categorias_negocio`**: Rubros comerciales (Barbería, Salud, Spa, Taller, Asesoría).
2. **`usuarios`**: Cuentas de dueños y administradores.
3. **`negocios`**: Perfil comercial, `slug` único, dirección y color de marca.
4. **`servicios`**: Catálogo de servicios por negocio con duración en minutos y precio.
5. **`horarios`**: Disponibilidad semanal (Domingo a Sábado) por negocio.
6. **`clientes`**: Directorio de clientes por negocio.
7. **`citas`**: Reservas con fecha, bloque horario, estado (`pendiente`, `confirmada`, `completada`, `cancelada`) y `codigo_reserva` único (`TS-XXXX`).
