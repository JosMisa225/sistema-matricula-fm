-- ============================================================================
-- DML v2 · Centro Educativo Privado "Francisco Morazán" (datos ficticios)
-- Ejecutar DESPUÉS de 01_ddl_v2.sql, una sola vez, en la base nueva y vacía.
-- Incluye: roles, usuarios, grados Primero a Sexto, secciones SEC-A y SEC-B (12 aulas),
-- tutores, 10 estudiantes de prueba (1.º a 6.º grado, todos con al menos un tutor) y tipos de pago.
-- Usuarios:  admin.morazan / AdminFM2026!    caja.morazan / CajaFM2026!
-- ============================================================================
USE sistema_matricula_fm_v2;
SET NAMES utf8mb4;
START TRANSACTION;

INSERT INTO Rol (Tipo_rol, Descripcion) VALUES
('Administrador', 'Control total del sistema, catálogos, cobros, reportes y usuarios'),
('Cajero', 'Consulta de estudiantes, registro de pagos en caja y reportes básicos');

-- Personas: 1-2 usuarios del sistema, luego tutores y estudiantes (24 en total)
INSERT INTO Persona (DNI, Primer_nombre, Segundo_nombre, Primer_apellido, Segundo_apellido, Sexo, Fecha_nacimiento, Direccion) VALUES
('0601199001234', 'Carlos', 'Alberto', 'Mendoza', 'Reyes', 'Masculino', '1990-04-15', 'Barrio La Merced, Choluteca'),
('0601199504567', 'Elena', 'María', 'Salgado', 'Pineda', 'Femenino', '1995-08-22', 'Colonia El Centro, Choluteca'),
('0601198745580', 'Nelson', 'Ernesto', 'Ordoñez', 'Torres', 'Masculino', '1987-10-06', 'Barrio San Francisco, Choluteca'),
('0601198355743', 'Nora', 'Patricia', 'Lagos', 'Aguilar', 'Femenino', '1983-09-08', 'Barrio San Francisco, Choluteca'),
('0601197808105', 'Mario', 'Eduardo', 'Mejía', 'Torres', 'Masculino', '1978-06-16', 'Colonia Las Américas, Choluteca'),
('0601197735763', 'Suyapa', 'Cecilia', 'Euceda', 'Salgado', 'Femenino', '1977-10-03', 'Colonia Las Américas, Choluteca'),
('0601199276713', 'Josué', 'Antonio', 'Hernández', 'Martínez', 'Masculino', '1992-11-04', 'Colonia El Centro, Choluteca'),
('0607199026918', 'Josué', 'David', 'Cáceres', 'Aguilar', 'Masculino', '1990-07-15', 'Barrio Los Dolores, Choluteca'),
('0610198373109', 'María', 'Esperanza', 'Espinal', 'Maradiaga', 'Femenino', '1983-03-07', 'Barrio Los Dolores, Choluteca'),
('0610198356134', 'Daniel', 'Ernesto', 'Cruz', 'Cortés', 'Masculino', '1983-05-12', 'Barrio San Francisco, Choluteca'),
('0601197922481', 'Sandra', 'Esperanza', 'Pacheco', 'Reyes', 'Femenino', '1979-03-13', 'Barrio San Francisco, Choluteca'),
('0601198253993', 'Marvin', 'Antonio', 'Rodríguez', 'Euceda', 'Masculino', '1982-02-01', 'Colonia El Centro, Choluteca'),
('0601198174797', 'Suyapa', 'Cecilia', 'Zelaya', 'Banegas', 'Femenino', '1981-05-18', 'Colonia El Centro, Choluteca'),
('0611198065687', 'Ana', 'Beatriz', 'Zelaya', 'Torres', 'Femenino', '1980-04-20', 'Colonia Las Américas, Choluteca'),
('0601201919783', 'Mario', 'Ernesto', 'Ordoñez', 'Lagos', 'Masculino', '2019-04-15', 'Barrio San Francisco, Choluteca'),
('0601201848946', 'Mirian', 'Patricia', 'Ordoñez', 'Lagos', 'Femenino', '2018-04-02', 'Barrio San Francisco, Choluteca'),
('0601201468772', 'Wendy', 'Yamileth', 'Mejía', 'Euceda', 'Femenino', '2014-07-17', 'Colonia Las Américas, Choluteca'),
('0607201618313', 'María', 'Esperanza', 'Mejía', 'Euceda', 'Femenino', '2016-07-22', 'Colonia Las Américas, Choluteca'),
('0601201792297', 'Marvin', 'Alberto', 'Hernández', 'Flores', 'Masculino', '2017-10-08', 'Colonia El Centro, Choluteca'),
('0601201542072', 'Suyapa', 'Marcela', 'Cáceres', 'Espinal', 'Femenino', '2015-09-18', 'Barrio Los Dolores, Choluteca'),
('0601201837747', 'Reina', 'Yamileth', 'Cáceres', 'Espinal', 'Femenino', '2018-02-12', 'Barrio Los Dolores, Choluteca'),
('0601201665691', 'Karla', 'Yamileth', 'Cruz', 'Pacheco', 'Femenino', '2016-10-24', 'Barrio San Francisco, Choluteca'),
('0610201424368', 'Kevin', 'David', 'Rodríguez', 'Zelaya', 'Masculino', '2014-12-17', 'Colonia El Centro, Choluteca'),
('0601201998949', 'Lesly', 'Lucía', 'Paz', 'Zelaya', 'Femenino', '2019-10-13', 'Colonia Las Américas, Choluteca');

INSERT INTO Telefono (Num_telefono, Id_persona) VALUES
('98112233', 1),
('99445566', 2),
('81285492', 3),
('85807023', 4),
('94588323', 5),
('91144995', 6),
('35653323', 7),
('90233133', 7),
('94512210', 8),
('31621320', 9),
('98743065', 10),
('83444176', 11),
('86008551', 11),
('92335407', 12),
('91407934', 13),
('95953027', 14);

INSERT INTO Usuario (Nombre_usuario, Password, Id_persona, Id_rol) VALUES
('admin.morazan', '$2b$12$yx59eiClz7.IvI1wwvkaFOO4vVtBfrNWVZyUfMu6KHncHXF6U/Xyi', 1, 1),
('caja.morazan', '$2b$12$LMZl/oub7HutuNBLM/.aZO.G.porxTOYv0S13YHwqYWGfIuhYv/5C', 2, 2);

-- Grados de Primero a Sexto
INSERT INTO Grado (Num_grado) VALUES
('Primer Grado'), ('Segundo Grado'), ('Tercer Grado'), ('Cuarto Grado'), ('Quinto Grado'), ('Sexto Grado');

-- Asignaturas (módulo académico)
INSERT INTO Asignatura (Nombre) VALUES ('Español'), ('Matemáticas'), ('Ciencias Naturales'), ('Estudios Sociales'), ('Inglés'), ('Educación Física'), ('Informática');
INSERT INTO Grado_asignatura (Id_grado, Id_asignatura) SELECT g.Id_grado, a.Id_asignatura FROM Grado g CROSS JOIN Asignatura a;   -- las 7 asignaturas en todos los grados

-- Secciones
INSERT INTO Seccion (Cod_seccion) VALUES ('SEC-A'), ('SEC-B');

-- Aulas: cada grado con SEC-A y SEC-B  (Id = (grado-1)*2 + sección)
INSERT INTO Grado_seccion (Id_grado, Id_seccion) VALUES
(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (3, 2), (4, 1), (4, 2), (5, 1), (5, 2), (6, 1), (6, 2);

-- Tutores (12)
INSERT INTO Tutor (Id_persona, Direccion_trabajo) VALUES
(3, 'Escuela Pública, Choluteca'),
(4, 'Banco, Barrio El Centro, Choluteca'),
(5, 'Finca agrícola, carretera a Pespire'),
(6, 'Mercado Municipal, Choluteca'),
(7, 'Hospital del Sur, Choluteca'),
(8, 'Banco, Barrio El Centro, Choluteca'),
(9, 'Alcaldía Municipal de Choluteca'),
(10, 'Centro de Choluteca, Comercio Local'),
(11, 'Ferretería, Colonia Las Américas'),
(12, 'Centro de Choluteca, Comercio Local'),
(13, 'Clínica privada, Choluteca'),
(14, 'Mercado Municipal, Choluteca');

-- Estudiantes (10): solo la persona; su aula vive en Matricula
INSERT INTO Estudiante (Id_persona) VALUES
(15),
(16),
(17),
(18),
(19),
(20),
(21),
(22),
(23),
(24);

-- Matrícula del año en curso de cada estudiante (Id_estudiante 1..10 en el orden de arriba): queda Pendiente hasta que pague la matrícula en caja
INSERT INTO Matricula (Id_estudiante, Id_grado_seccion, Anio, Fecha_matricula, Estado) VALUES
(1, 1, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(2, 3, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(3, 11, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(4, 7, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(5, 5, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(6, 9, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(7, 4, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(8, 8, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(9, 12, YEAR(CURDATE()), CURDATE(), 'Pendiente'),
(10, 2, YEAR(CURDATE()), CURDATE(), 'Pendiente');

-- Tutor_estudiante (N:M): cada estudiante tiene al menos un tutor
CREATE TEMPORARY TABLE tmp_te (Id_tutor INT, Id_estudiante INT);
INSERT INTO tmp_te (Id_tutor, Id_estudiante) VALUES
(1, 1),
(2, 1),
(1, 2),
(2, 2),
(3, 3),
(4, 3),
(3, 4),
(4, 4),
(5, 5),
(6, 6),
(7, 6),
(6, 7),
(7, 7),
(8, 8),
(9, 8),
(10, 9),
(11, 9),
(12, 10);
-- Parentesco: según el sexo del tutor (Padre/Madre); si tiene 60 años o más se registra como Abuelo(a)
INSERT INTO Tutor_estudiante (Id_tutor, Id_estudiante, Parentesco)
SELECT tm.Id_tutor, tm.Id_estudiante,
       CASE WHEN TIMESTAMPDIFF(YEAR, p.Fecha_nacimiento, CURDATE()) >= 60 THEN 'Abuelo(a)'
            WHEN p.Sexo = 'Masculino' THEN 'Padre' ELSE 'Madre' END
FROM tmp_te tm JOIN Tutor t ON t.Id_tutor = tm.Id_tutor JOIN Persona p ON p.Id_persona = t.Id_persona;
DROP TEMPORARY TABLE tmp_te;

INSERT INTO Tipos_pago (Descripcion) VALUES ('Matrícula'), ('Mensualidad'), ('Laboratorio'), ('Excursión');

COMMIT;
