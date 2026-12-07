-- ============================================================================
-- 04_migracion_v2_1.sql · Migración de una base YA CARGADA (sistema_matricula_fm_v2)
-- Cambios mínimos para la nueva lógica de matrícula y cobros:
--   1) Estudiante.Fecha_ingreso  -> desde qué mes se le cobran mensualidades (alumnos tardíos o de traslado)
--   2) Detalle_pago.Estado       -> además de Pendiente/Pagado admite 'Anulado' (ajustes sin borrar historial)
--   3) Estudiante.Matriculado    -> ahora significa "ya pagó la matrícula"; empieza en FALSE
-- Ejecutar UNA sola vez (en DBeaver: Alt+X). Si la base se crea desde 01_ddl_v2.sql actualizado, NO hace falta.
-- No se agregan mes_cobro/anio_cobro: el periodo de un cobro ya se conoce por Pago.Fecha_limite.
-- ============================================================================
USE sistema_matricula_fm_v2;

-- 1) Fecha de ingreso (los alumnos existentes quedan con la fecha de hoy)
ALTER TABLE Estudiante ADD COLUMN Fecha_ingreso DATE NOT NULL DEFAULT (CURRENT_DATE) AFTER Id_grado_seccion;

-- 2) El CHECK del estado se reemplaza (su nombre se busca solo porque MySQL y MariaDB lo nombran distinto)
SET @chk = (SELECT cc.CONSTRAINT_NAME FROM information_schema.CHECK_CONSTRAINTS cc
            WHERE cc.CONSTRAINT_SCHEMA = DATABASE() AND cc.CHECK_CLAUSE LIKE '%Pagado%' LIMIT 1);
SET @sql = IF(@chk IS NULL, 'SELECT 1', CONCAT('ALTER TABLE Detalle_pago DROP CONSTRAINT `', @chk, '`'));
PREPARE s1 FROM @sql; EXECUTE s1; DEALLOCATE PREPARE s1;

ALTER TABLE Detalle_pago ADD CONSTRAINT chk_detalle_estado CHECK (
  (Estado = 'Pendiente' AND Fecha_cancelacion IS NULL) OR
  (Estado = 'Pagado'    AND Fecha_cancelacion IS NOT NULL) OR
  (Estado = 'Anulado'   AND Fecha_cancelacion IS NULL));

-- 3) Matriculado = tiene pagada una matrícula/inscripción; el resto queda como "registrado, sin matrícula"
ALTER TABLE Estudiante ALTER COLUMN Matriculado SET DEFAULT FALSE;
UPDATE Estudiante e SET e.Matriculado = EXISTS (
  SELECT 1 FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago = d.Id_pago JOIN Tipos_pago tp ON tp.Id_tipo = pg.Id_tipo
  WHERE d.Id_estudiante = e.Id_estudiante AND d.Estado = 'Pagado'
    AND (tp.Descripcion LIKE 'matricula%' OR tp.Descripcion LIKE 'inscripcion%'));

-- Comprobación
SELECT SUM(Matriculado) AS matriculados, SUM(NOT Matriculado) AS registrados_sin_matricula FROM Estudiante;
