-- ============================================================================
-- TurnoSimple - Esquema de Base de Datos (MySQL / MariaDB)
-- 7 Tablas Fundamentales:
--   1. categorias_negocio
--   2. usuarios
--   3. negocios
--   4. servicios
--   5. horarios
--   6. clientes
--   7. citas
-- ============================================================================

CREATE DATABASE IF NOT EXISTS turnosimple CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE turnosimple;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS citas;
DROP TABLE IF EXISTS clientes;
DROP TABLE IF EXISTS horarios;
DROP TABLE IF EXISTS servicios;
DROP TABLE IF EXISTS negocios;
DROP TABLE IF EXISTS usuarios;
DROP TABLE IF EXISTS categorias_negocio;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Categorías de negocio
CREATE TABLE categorias_negocio (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    icono VARCHAR(50) DEFAULT 'store',
    descripcion VARCHAR(255)
) ENGINE=InnoDB;

-- 2. Usuarios (Dueños / Administradores de negocios)
CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    rol ENUM('admin', 'dueno') DEFAULT 'dueno',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 3. Negocios
CREATE TABLE negocios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    categoria_id INT NOT NULL,
    nombre VARCHAR(150) NOT NULL,
    slug VARCHAR(160) NOT NULL UNIQUE,
    descripcion TEXT,
    direccion VARCHAR(255),
    telefono VARCHAR(40),
    color_primario VARCHAR(20) DEFAULT '#2563eb',
    activo TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    FOREIGN KEY (categoria_id) REFERENCES categorias_negocio(id)
) ENGINE=InnoDB;

-- 4. Servicios ofrecidos por cada negocio
CREATE TABLE servicios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    negocio_id INT NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    descripcion VARCHAR(255),
    duracion_minutos INT NOT NULL DEFAULT 30,
    precio DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    activo TINYINT(1) DEFAULT 1,
    FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 5. Horarios de atención por día de la semana (0 = Domingo, 1 = Lunes ... 6 = Sábado)
CREATE TABLE horarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    negocio_id INT NOT NULL,
    dia_semana TINYINT NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL,
    activo TINYINT(1) DEFAULT 1,
    UNIQUE KEY uk_negocio_dia (negocio_id, dia_semana),
    FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 6. Clientes que reservan turnos
CREATE TABLE clientes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    negocio_id INT NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    telefono VARCHAR(40) NOT NULL,
    email VARCHAR(150),
    notas VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 7. Citas / Turnos agendados
CREATE TABLE citas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    negocio_id INT NOT NULL,
    servicio_id INT NOT NULL,
    cliente_id INT NOT NULL,
    fecha DATE NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL,
    estado ENUM('pendiente', 'confirmada', 'completada', 'cancelada') DEFAULT 'pendiente',
    codigo_reserva VARCHAR(20) NOT NULL UNIQUE,
    notas TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (negocio_id) REFERENCES negocios(id) ON DELETE CASCADE,
    FOREIGN KEY (servicio_id) REFERENCES servicios(id),
    FOREIGN KEY (cliente_id) REFERENCES clientes(id)
) ENGINE=InnoDB;

-- ============================================================================
-- Datos iniciales de demostración
-- ============================================================================

INSERT INTO categorias_negocio (id, nombre, icono, descripcion) VALUES
(1, 'Barbería y Estética', 'scissors', 'Cortes de cabello, arreglo de barba y cuidado personal'),
(2, 'Salud y Odontología', 'heart-pulse', 'Consultorios médicos, clínicas dentales y fisioterapia'),
(3, 'Salón de Belleza y Spa', 'sparkles', 'Manicure, pedicure, tratamientos faciales y masajes'),
(4, 'Taller y Automotriz', 'wrench', 'Mantenimiento preventivo, diagnóstico y lavado'),
(5, 'Asesoría y Servicios', 'briefcase', 'Consultoría legal, contable y tutorías personalizadas');

-- Contraseña demo para ambos usuarios: 123456 (SHA-256)
INSERT INTO usuarios (id, nombre, email, password_hash, rol) VALUES
(1, 'Carlos Mendoza', 'carlos@elestilo.com', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', 'dueno'),
(2, 'Dra. Sofía Ramírez', 'sofia@clinicasonrisa.com', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', 'dueno');

INSERT INTO negocios (id, usuario_id, categoria_id, nombre, slug, descripcion, direccion, telefono, color_primario) VALUES
(1, 1, 1, 'Barbería El Estilo', 'barberia-el-estilo', 'Cortes clásicos y modernos, perfilado de barba con toalla caliente.', 'Av. Roosevelt Sur #104, San Miguel', '+503 2661-4400', '#1d4ed8'),
(2, 2, 2, 'Clínica Dental Sonrisa', 'clinica-sonrisa', 'Odontología general, limpieza ultrasónica y ortodoncia sin esperas.', 'Colonia Médica, Local 12, San Miguel', '+503 2665-8820', '#0f766e');

INSERT INTO servicios (negocio_id, nombre, descripcion, duracion_minutos, precio) VALUES
(1, 'Corte Clásico / Degradado', 'Corte personalizado con lavado incluido', 30, 8.00),
(1, 'Corte + Arreglo de Barba', 'Servicio completo con ritual de toalla caliente', 45, 13.50),
(1, 'Perfilado de Barba y Cejas', 'Definición con navaja y bálsamo hidratante', 20, 5.00),
(2, 'Consulta y Diagnóstico General', 'Evaluación clínica completa y plan de tratamiento', 30, 15.00),
(2, 'Limpieza Dental Ultrasónica', 'Profilaxis profunda y pulido dental', 45, 30.00),
(2, 'Blanqueamiento Express', 'Sesión aclaradora en consultorio', 60, 65.00);

-- Horarios Lunes (1) a Sábado (6)
INSERT INTO horarios (negocio_id, dia_semana, hora_inicio, hora_fin, activo) VALUES
(1, 1, '09:00:00', '18:00:00', 1),
(1, 2, '09:00:00', '18:00:00', 1),
(1, 3, '09:00:00', '18:00:00', 1),
(1, 4, '09:00:00', '18:00:00', 1),
(1, 5, '09:00:00', '19:00:00', 1),
(1, 6, '09:00:00', '16:00:00', 1),
(2, 1, '08:00:00', '17:00:00', 1),
(2, 2, '08:00:00', '17:00:00', 1),
(2, 3, '08:00:00', '17:00:00', 1),
(2, 4, '08:00:00', '17:00:00', 1),
(2, 5, '08:00:00', '17:00:00', 1),
(2, 6, '08:30:00', '12:30:00', 1);

INSERT INTO clientes (id, negocio_id, nombre, telefono, email) VALUES
(1, 1, 'Mateo Hernández', '7845-1122', 'mateo@correo.com'),
(2, 1, 'Diego Alvarado', '7210-3344', 'diego@correo.com'),
(3, 2, 'Valeria Castillo', '7901-5566', 'valeria@correo.com');

INSERT INTO citas (negocio_id, servicio_id, cliente_id, fecha, hora_inicio, hora_fin, estado, codigo_reserva, notas) VALUES
(1, 2, 1, CURDATE(), '10:00:00', '10:45:00', 'confirmada', 'TS-1001', 'Cliente frecuente'),
(1, 1, 2, CURDATE(), '11:00:00', '11:30:00', 'pendiente', 'TS-1002', ''),
(2, 5, 3, CURDATE(), '09:30:00', '10:15:00', 'confirmada', 'TS-2001', 'Control semestral');
