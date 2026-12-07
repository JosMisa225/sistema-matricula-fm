-- ============================================================================
-- Sistema de Control de Matrícula y Pagos · Centro Educativo Privado "Francisco Morazán"
-- Base de datos v2: idéntica a sistema_matricula_fm, salvo que Pago incorpora la columna
-- Descripcion (detalle libre del cobro, p. ej. «Mensualidad de enero 2027»), además del tipo.
-- v2.1: Estudiante.Fecha_ingreso, Matriculado nace en FALSE y Detalle_pago.Estado admite 'Anulado'.
-- ============================================================================
CREATE DATABASE IF NOT EXISTS sistema_matricula_fm_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE sistema_matricula_fm_v2;

CREATE TABLE IF NOT EXISTS `Persona` (
  `Id_persona` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `DNI` VARCHAR(13) NOT NULL UNIQUE,
  `Primer_nombre` VARCHAR(50) NOT NULL,
  `Segundo_nombre` VARCHAR(50) NULL,
  `Primer_apellido` VARCHAR(50) NOT NULL,
  `Segundo_apellido` VARCHAR(50) NULL,
  `Sexo` VARCHAR(15) NOT NULL,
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
  `Id_grado_seccion` INT NOT NULL,
  `Fecha_ingreso` DATE NOT NULL DEFAULT (CURRENT_DATE),   -- define desde qué mes se le cobran mensualidades
  `Matriculado` BOOLEAN NOT NULL DEFAULT FALSE,           -- pasa a TRUE solo cuando paga la matrícula
  FOREIGN KEY (`Id_persona`) REFERENCES `Persona` (`Id_persona`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_grado_seccion`) REFERENCES `Grado_seccion` (`Id_grado_seccion`) ON DELETE RESTRICT ON UPDATE CASCADE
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
  `Estado` VARCHAR(20) NOT NULL DEFAULT 'Pendiente',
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
  `Monto_abonado` DECIMAL(10,2) NOT NULL,
  `Fecha_pago` DATETIME NOT NULL,
  FOREIGN KEY (`Id_detalle_pago`) REFERENCES `Detalle_pago` (`Id_detalle_pago`) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (`Id_usuario`) REFERENCES `Usuario` (`Id_usuario`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CHECK (Monto_abonado > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
