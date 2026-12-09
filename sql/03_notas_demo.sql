-- 03_notas_demo.sql · OPCIONAL, solo para probar: genera notas aleatorias (60-100) para las matrículas ACTIVAS que aún no tengan nota.
-- Sirve para ver cómo el cierre del año calcula Aprobado / Aprobado con retrasadas / Reprobado. No lo use con datos reales.
USE sistema_matricula_fm_v2;
INSERT INTO Calificacion (Id_matricula, Id_asignatura, Nota)
SELECT m.Id_matricula, ga.Id_asignatura, ROUND(60 + RAND() * 40, 0)
FROM Matricula m JOIN Grado_seccion gs ON gs.Id_grado_seccion = m.Id_grado_seccion JOIN Grado_asignatura ga ON ga.Id_grado = gs.Id_grado
WHERE m.Estado = 'Activa'
  AND NOT EXISTS (SELECT 1 FROM Calificacion c WHERE c.Id_matricula = m.Id_matricula AND c.Id_asignatura = ga.Id_asignatura);
SELECT COUNT(*) AS notas_generadas FROM Calificacion;
