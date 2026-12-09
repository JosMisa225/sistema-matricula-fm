-- ============================================================================
-- Sistema de Control de Matrícula y Pagos · Centro Educativo Privado "Francisco Morazán" (Choluteca)
-- Esquema completo (15+4 = 19 tablas y 1 vista). Crea la base DESDE CERO: si ya existe una llamada
-- sistema_matricula_fm_v2 la BORRA y la vuelve a crear vacía. Ejecutar completo (Alt+X en DBeaver) y luego 02_dml_v2.sql.
-- Resumen del modelo: Persona (datos comunes) -> Estudiante / Tutor / Usuario; Matricula (historial por año, una por estudiante y año);
-- Asignatura, Grado_asignatura, Calificacion y Asignatura_retrasada (módulo académico); Pago -> Detalle_pago -> Transaccion_pago (cobros, solo efectivo).
-- ============================================================================
DROP DATABASE IF EXISTS sistema_matricula_fm_v2;
CREATE DATABASE IF NOT EXISTS sistema_matricula_fm_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE sistema_matricula_fm_v2;

CREATE TABLE IF NOT EXISTS `Persona` (
  `Id_persona` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `DNI` VARCHAR(13) NOT NULL UNIQUE,
  `Primer_nombre` VARCHAR(50) NOT NULL,
  `Segundo_nombre` VARCHAR(50) NULL,
  `Primer_apellido` VARCHAR(50) NOT NULL,
  `Segundo_apellido` VARCHAR(50) NULL,
  `Sexo` ENUM('Masculino','Femenino') NOT NULL,
  `Fecha_nacimiento` DATE NOT NULL,
  `Direccion` VARCHAR(200) NOT NULL,
  CHECK (DNI REGEXP '^[0-9]{13}$')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Telefono` (
  `Id_telefono` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Num_telefono` VARCHAR(20) NOT NULL,
  `Id_persona` INT NOT NULL,
  FOREIGN KEY (`Id_persona`) REFERENCES `Persona` (`Id_persona`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_persona, Num_telefono)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Grado` (
  `Id_grado` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Num_grado` VARCHAR(40) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Seccion` (
  `Id_seccion` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Cod_seccion` VARCHAR(15) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Grado_seccion` (
  `Id_grado_seccion` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_grado` INT NOT NULL,
  `Id_seccion` INT NOT NULL,
  FOREIGN KEY (`Id_grado`) REFERENCES `Grado` (`Id_grado`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_grado, Id_seccion),
  FOREIGN KEY (`Id_seccion`) REFERENCES `Seccion` (`Id_seccion`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Estudiante` (
  `Id_estudiante` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_persona` INT NOT NULL UNIQUE,
  `Fecha_ingreso` DATE NOT NULL DEFAULT (CURRENT_DATE),   -- define desde qué mes se le cobran mensualidades
  FOREIGN KEY (`Id_persona`) REFERENCES `Persona` (`Id_persona`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Matrícula por año escolar: conserva en qué aula estuvo cada alumno cada año (historial).
-- Estado: Pendiente = registrado, aún no paga la matrícula · Activa = matrícula pagada · Finalizada = año cerrado.
CREATE TABLE IF NOT EXISTS `Matricula` (
  `Id_matricula` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_estudiante` INT NOT NULL,
  `Id_grado_seccion` INT NOT NULL,
  `Anio` SMALLINT NOT NULL,
  `Fecha_matricula` DATE NOT NULL DEFAULT (CURRENT_DATE),
  `Estado` ENUM('Pendiente','Activa','Finalizada') NOT NULL DEFAULT 'Pendiente',
  `Resultado` ENUM('En curso','Aprobado','Aprobado con retrasadas','Reprobado','Egresado','No cursado') NOT NULL DEFAULT 'En curso',   -- se fija al cerrar el año
  `Promedio` DECIMAL(5,2) NULL,
  FOREIGN KEY (`Id_estudiante`) REFERENCES `Estudiante` (`Id_estudiante`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_grado_seccion`) REFERENCES `Grado_seccion` (`Id_grado_seccion`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_estudiante, Anio),                           -- una sola matrícula por estudiante y año
  CHECK (Anio BETWEEN 2000 AND 2100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Matrícula más reciente de cada estudiante (su aula actual); Matriculado = tiene la matrícula pagada y el año no se ha cerrado.
CREATE OR REPLACE VIEW `Matricula_actual` AS
SELECT m.Id_matricula, m.Id_estudiante, m.Id_grado_seccion, m.Anio, m.Fecha_matricula, m.Estado, m.Resultado, m.Promedio, (m.Estado = 'Activa') AS Matriculado
FROM Matricula m
WHERE m.Anio = (SELECT MAX(m2.Anio) FROM Matricula m2 WHERE m2.Id_estudiante = m.Id_estudiante);

-- ---------------------------------------------------------------------------
-- Módulo académico: asignaturas por grado, calificaciones por matrícula y asignaturas retrasadas.
-- Regla de promoción (se aplica al cerrar el año escolar): promedio >= 70 y todas aprobadas -> Aprobado;
-- promedio >= 70 con hasta 3 asignaturas < 70 -> Aprobado con retrasadas; en otro caso -> Reprobado (repite el grado).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `Asignatura` (
  `Id_asignatura` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Nombre` VARCHAR(60) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Grado_asignatura` (
  `Id_grado` INT NOT NULL,
  `Id_asignatura` INT NOT NULL,
  PRIMARY KEY (`Id_grado`, `Id_asignatura`),
  FOREIGN KEY (`Id_grado`) REFERENCES `Grado` (`Id_grado`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_asignatura`) REFERENCES `Asignatura` (`Id_asignatura`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Calificacion` (
  `Id_calificacion` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_matricula` INT NOT NULL,
  `Id_asignatura` INT NOT NULL,
  `Nota` DECIMAL(5,2) NOT NULL,
  FOREIGN KEY (`Id_matricula`) REFERENCES `Matricula` (`Id_matricula`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_asignatura`) REFERENCES `Asignatura` (`Id_asignatura`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_matricula, Id_asignatura),                   -- una nota final por asignatura y matrícula
  CHECK (Nota BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Asignatura_retrasada` (
  `Id_retrasada` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_estudiante` INT NOT NULL,
  `Id_asignatura` INT NOT NULL,
  `Anio_origen` SMALLINT NOT NULL,                        -- año en que se reprobó la asignatura
  `Estado` ENUM('Pendiente','Aprobada') NOT NULL DEFAULT 'Pendiente',
  `Nota_recuperacion` DECIMAL(5,2) NULL,
  FOREIGN KEY (`Id_estudiante`) REFERENCES `Estudiante` (`Id_estudiante`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_asignatura`) REFERENCES `Asignatura` (`Id_asignatura`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_estudiante, Id_asignatura, Anio_origen),
  CHECK (Nota_recuperacion IS NULL OR Nota_recuperacion BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE IF NOT EXISTS `Tutor` (
  `Id_tutor` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_persona` INT NOT NULL UNIQUE,
  `Direccion_trabajo` VARCHAR(200) NULL,
  FOREIGN KEY (`Id_persona`) REFERENCES `Persona` (`Id_persona`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Tutor_estudiante` (
  `Id_tutor_estudiante` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_tutor` INT NOT NULL,
  `Id_estudiante` INT NOT NULL,
  `Parentesco` ENUM('Padre','Madre','Abuelo(a)','Tío(a)','Hermano(a)','Tutor legal','Otro') NOT NULL,
  FOREIGN KEY (`Id_tutor`) REFERENCES `Tutor` (`Id_tutor`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_tutor, Id_estudiante),
  FOREIGN KEY (`Id_estudiante`) REFERENCES `Estudiante` (`Id_estudiante`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Rol` (
  `Id_rol` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Tipo_rol` VARCHAR(40) NOT NULL UNIQUE,
  `Descripcion` VARCHAR(150) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Usuario` (
  `Id_usuario` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Nombre_usuario` VARCHAR(50) NOT NULL UNIQUE,
  `Password` VARCHAR(255) NOT NULL,
  `Id_persona` INT NOT NULL UNIQUE,
  `Id_rol` INT NOT NULL,
  FOREIGN KEY (`Id_persona`) REFERENCES `Persona` (`Id_persona`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_rol`) REFERENCES `Rol` (`Id_rol`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Tipos_pago` (
  `Id_tipo` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Descripcion` VARCHAR(80) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Pago` (
  `Id_pago` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_tipo` INT NOT NULL,
  `Descripcion` VARCHAR(150) NOT NULL,
  `Id_grado_seccion` INT NOT NULL,
  `Monto` DECIMAL(10,2) NOT NULL,
  `Cargo_adicional` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  `Fecha_inicial` DATE NOT NULL,
  `Fecha_limite` DATE NOT NULL,
  FOREIGN KEY (`Id_tipo`) REFERENCES `Tipos_pago` (`Id_tipo`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_grado_seccion`) REFERENCES `Grado_seccion` (`Id_grado_seccion`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CHECK (Monto > 0 AND Cargo_adicional >= 0 AND Monto + Cargo_adicional <= 99999999.99),
  CHECK (Fecha_limite >= Fecha_inicial),
  CHECK (CHAR_LENGTH(TRIM(Descripcion)) >= 3)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Detalle_pago` (
  `Id_detalle_pago` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_pago` INT NOT NULL,
  `Id_estudiante` INT NOT NULL,
  `Monto_asignado` DECIMAL(10,2) NOT NULL,
  `Fecha_cancelacion` DATE NULL,
  `Estado` ENUM('Pendiente','Pagado','Anulado') NOT NULL DEFAULT 'Pendiente',
  FOREIGN KEY (`Id_pago`) REFERENCES `Pago` (`Id_pago`) ON DELETE RESTRICT ON UPDATE CASCADE,
  UNIQUE (Id_pago, Id_estudiante),
  FOREIGN KEY (`Id_estudiante`) REFERENCES `Estudiante` (`Id_estudiante`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CHECK (Monto_asignado > 0),
  CHECK ((Estado = 'Pendiente' AND Fecha_cancelacion IS NULL) OR (Estado = 'Pagado' AND Fecha_cancelacion IS NOT NULL) OR (Estado = 'Anulado' AND Fecha_cancelacion IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `Transaccion_pago` (
  `Id_transaccion` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Id_detalle_pago` INT NOT NULL,
  `Id_usuario` INT NOT NULL,
  `Numero_recibo` VARCHAR(20) NOT NULL UNIQUE,            -- REC-000001 ...
  `Forma_pago` ENUM('Efectivo','Transferencia','Tarjeta','Cheque') NOT NULL DEFAULT 'Efectivo',
  `Monto_abonado` DECIMAL(10,2) NOT NULL,
  `Fecha_pago` DATETIME NOT NULL,
  FOREIGN KEY (`Id_detalle_pago`) REFERENCES `Detalle_pago` (`Id_detalle_pago`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_usuario`) REFERENCES `Usuario` (`Id_usuario`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CHECK (Monto_abonado > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
