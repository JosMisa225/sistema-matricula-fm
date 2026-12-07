-- ============================================================================
-- 05_asignar_cargos_filtrados.sql · Consulta de referencia (la app ya hace esto sola al registrar
-- un estudiante, cambiarlo de aula o programar un cobro). Sirve para repararlo/ejecutarlo a mano.
-- Asigna al estudiante los cobros de su aula que le corresponden según su fecha de ingreso, sin duplicar:
--   * Matrícula/inscripción : la más reciente programada para el aula
--   * Mensualidades         : solo las que vencen en el mes de ingreso o después (no las de meses anteriores)
--   * Otros cobros puntuales: solo si no habían vencido al ingresar
-- Cambie @id_estudiante y ejecute con Alt+X.
-- ============================================================================
USE sistema_matricula_fm_v2;
SET @id_estudiante = 1;

START TRANSACTION;
INSERT INTO Detalle_pago (Id_pago, Id_estudiante, Monto_asignado, Fecha_cancelacion, Estado)
SELECT pg.Id_pago, e.Id_estudiante, pg.Monto, NULL, 'Pendiente'
FROM Estudiante e
JOIN Pago pg ON pg.Id_grado_seccion = e.Id_grado_seccion
JOIN Tipos_pago tp ON tp.Id_tipo = pg.Id_tipo
WHERE e.Id_estudiante = @id_estudiante
  AND NOT EXISTS (SELECT 1 FROM Detalle_pago d WHERE d.Id_pago = pg.Id_pago AND d.Id_estudiante = e.Id_estudiante)   -- sin duplicados (incluye anulados)
  AND (
        ((tp.Descripcion LIKE 'matricula%' OR tp.Descripcion LIKE 'inscripcion%')
          AND pg.Id_pago = (SELECT p2.Id_pago FROM Pago p2 WHERE p2.Id_grado_seccion = pg.Id_grado_seccion AND p2.Id_tipo = pg.Id_tipo
                            ORDER BY p2.Fecha_limite DESC, p2.Id_pago DESC LIMIT 1))
     OR (tp.Descripcion LIKE 'mensualidad%' AND pg.Fecha_limite >= DATE_FORMAT(e.Fecha_ingreso, '%Y-%m-01'))
     OR (tp.Descripcion NOT LIKE 'matricula%' AND tp.Descripcion NOT LIKE 'inscripcion%' AND tp.Descripcion NOT LIKE 'mensualidad%'
         AND pg.Fecha_limite >= e.Fecha_ingreso)
  );
SELECT ROW_COUNT() AS cargos_creados;
COMMIT;
