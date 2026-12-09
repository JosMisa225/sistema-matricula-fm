# Sistema de Control de Matrícula y Pagos
Centro Educativo Privado "Francisco Morazán" (Choluteca) · ISC-341 Sistemas de Información · III PAC 2026 · UNAH Campus Choluteca

Prototipo en **Python 3.11+ puro** (`http.server`, sin frameworks web) + **MySQL 8 (InnoDB, utf8mb4_unicode_ci)** + Bootstrap 5 (CDN).
Librerías: `PyMySQL`, `bcrypt`, `openpyxl`.

## Credenciales
| Rol | Usuario | Contraseña |
|---|---|---|
| Administrador | `admin.morazan` | `AdminFM2026!` |
| Cajero | `caja.morazan` | `CajaFM2026!` |

Si cambias la contraseña de un usuario por consola: `python cambiar_clave.py admin.morazan NuevaClave123*`

## Formato de datos
- **DNI: 13 dígitos, sin guiones** (`VARCHAR(13)`). Se puede escribir con guiones (`0601-2005-00123`); se guarda `0601200500123`.
- **Teléfono: 8 dígitos** (se acepta `+504` y guiones; se guarda `98112233`).

## Instalación paso a paso (Windows 11 + VS Code)
1. Tener instalados **Python 3.11+** y **MySQL 8** (servicio activo).
2. Abrir la carpeta del proyecto en VS Code y una terminal (PowerShell) en ella.
3. Crear el entorno virtual e instalar dependencias:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   (Si PowerShell bloquea el script: `Set-ExecutionPolicy -Scope Process Bypass`.)
4. Importar la base de datos (pedirá la contraseña de `root`; ajuste el usuario si usa otro):
   ```powershell
   mysql -u root -p < sql\01_ddl_v2.sql
   mysql -u root -p < sql\02_dml_v2.sql
   ```
   También puede abrir los dos `.sql` en MySQL Workbench y ejecutarlos en orden (primero el 01, luego el 02).
5. Editar `config.py` (contraseña y puerto de MySQL) o definir variables de entorno. Ejemplo con MySQL en Docker (puerto 3307):
   ```powershell
   $env:FM_DB_HOST="127.0.0.1"; $env:FM_DB_PORT="3307"; $env:FM_DB_PASSWORD="su_clave"
   ```
   Puerto web por defecto: 8000 (`$env:FM_PORT="8080"` para cambiarlo).
6. Ejecutar:
   ```powershell
   python app.py
   ```
7. Abrir <http://127.0.0.1:8000> e iniciar sesión.

> Reiniciar los datos de prueba: `DROP DATABASE sistema_matricula_fm_v2;` y repetir el paso 4.
> Credenciales: `admin.morazan` / `AdminFM2026!` (Administrador) y `caja.morazan` / `CajaFM2026!` (Cajero).
> El DML no trae cobros ni pagos: programe cobros desde *Programación de cobros* (tipo + descripción) y cobre en caja.
> **Reglas de matrícula y cobros (v3):**
> - Primero se busca o registra al **tutor** y luego al estudiante (vinculado a ese tutor en la misma transacción). Todo estudiante debe tener al menos un tutor.
> - Un estudiante nuevo queda **registrado** con una fila en la tabla `Matricula` (año escolar, aula, fecha y estado *Pendiente*) y recibe automáticamente los cobros vigentes de su aula según su **fecha de ingreso**: la matrícula más reciente, las mensualidades del mes de ingreso en adelante (no las de meses anteriores) y los cobros puntuales que no hayan vencido.
> - Su matrícula pasa a **Activa** (matriculado) al pagar la matrícula en caja. En *Administración → Año escolar* se cierra el año: las matrículas quedan **Finalizadas** (historial) y para el año siguiente se usa **Matricular** en el expediente (nueva fila en `Matricula`, nuevo grado si pasó de año). Un estudiante no puede tener dos matrículas del mismo año.
> - Cada vínculo tutor–estudiante guarda el **parentesco** y cada cobro guarda la **forma de pago** (Efectivo, Transferencia, Tarjeta, Cheque) y un **número de recibo** único (REC-000001).
> - Los cargos tienen estado Pendiente / Pagado / Anulado (el Administrador anula o reactiva desde Caja; el historial no se borra). El monto de caja lo calcula el servidor y no se edita.
> - Grados con formato «Primer Grado» y secciones «SEC-A»; el recibo muestra solo el nombre de la persona y se descarga en PDF. Las tablas de más de 15 filas se paginan.

## Estructura
```
app.py                  Servidor HTTP, enrutador, CSRF y manejo global de excepciones
config.py               Conexión MySQL, puerto, sesiones
db/conexion.py          Pool PyMySQL y transacciones atómicas (begin/commit/rollback)
auth/seguridad.py       bcrypt, sesiones con cookie HttpOnly, @requiere_roles, bloqueo por intentos
modulos/                inicio · catalogo (grados, secciones, aulas, tipos de pago) · estudiantes · tutores
                        usuarios · cobros · caja · reportes · personas (datos de Persona/Teléfono compartidos)
views/                  base.html + layout.py (menú lateral por rol, flash, helpers, escape HTML)
static/                 app.css (tema oscuro), app.js (menú, filtros automáticos, widgets), logo
cambiar_clave.py        Utilidad para fijar la contraseña de un usuario
sql/01_ddl_v2.sql       Crea la BD desde cero (la borra si existe): 19 tablas en 3FN + vista, con ENUM y CHECK
sql/02_dml_v2.sql       Datos: 10 estudiantes de prueba (1.º a 6.º), 12 tutores, asignaturas, Primer–Sexto Grado, SEC-A/SEC-B
sql/03_notas_demo.sql   Opcional, solo para probar: notas aleatorias para las matrículas activas (para ver el cierre de año)
```

## Permisos por rol
- **Administrador:** todo (usuarios, estudiantes y tutores con sus datos personales y teléfonos, grados/secciones/aulas, estudiantes, tutores, tipos de pago, programación de cobros, caja, historial, reportes).
- **Cajero:** consulta de estudiantes, caja, historial y reportes. Cualquier otra URL responde **403 Acceso denegado**.

## Procesos TO-BE implementados
- **Programación de cobros:** al crear un `Pago`, en una sola transacción se genera un `Detalle_pago` *Pendiente* (monto base) para cada estudiante con matrícula vigente (no finalizada) en cada sección elegida y que le corresponda por su fecha de ingreso (una o varias secciones de un grado). El `Cargo_adicional` solo se suma si el pago se hace después de la `Fecha_limite`.
- **Cobro en caja:** transacción atómica con bloqueo de fila (`FOR UPDATE`): inserta `Transaccion_pago` (usuario de la sesión, `NOW()`) y marca `Detalle_pago` como *Pagado* con `Fecha_cancelacion = CURDATE()`. El monto debe coincidir con el total a pagar (monto + cargo por mora si ya venció) y no se cobra dos veces. Genera recibo imprimible.
- **Reportes** (pantalla + `.xlsx` con formato y totales + `.csv`): ingresos por rango de fechas, morosidad y nómina de matrícula.

## Seguridad (para la sección de la rúbrica)
Contraseñas con bcrypt · cookies HttpOnly + SameSite · token CSRF en todo POST · consultas 100 % parametrizadas · escape `html.escape` en toda salida · bloqueo temporal tras 5 intentos fallidos · integridad referencial `ON DELETE RESTRICT` + mensajes amigables · respaldo recomendado: `mysqldump -u root -p sistema_matricula_fm_v2 > respaldo.sql` (programarlo diario con el Programador de tareas de Windows).


## Cambios recientes (v4)
- **Solo efectivo**: Caja ya no pide forma de pago; `Transaccion_pago.Forma_pago` queda siempre en «Efectivo».
- **Módulo académico**: tablas `Asignatura`, `Grado_asignatura`, `Calificacion` y `Asignatura_retrasada`; `Matricula` guarda `Resultado` y `Promedio`.
  Pantallas **Calificaciones** (nota final 0-100 por asignatura de cada aula) y **Asignaturas retrasadas** (menú Académico, solo Administrador).
- **Regla de promoción** (constantes `NOTA_MINIMA = 70` y `MAX_RETRASADAS = 3` en `modulos/comun.py`): promedio >= 70 y todo aprobado -> Aprobado (Egresado en el último grado);
  promedio >= 70 con hasta 3 asignaturas < 70 -> Aprobado con retrasadas; en otro caso Reprobado (repite). En el último grado, con asignaturas reprobadas, repite.
- **Cerrar año escolar**: exige notas completas de todas las matrículas activas, fija Resultado/Promedio, registra las retrasadas, finaliza las matrículas
  y VACÍA transacciones, cargos de estudiantes y cobros programados (irreversible; exporte los reportes antes). Se conservan notas y matrículas.
- **Matricular y cobrar** (botón en el expediente, Administrador y Cajero): matricula al estudiante en el año en curso (grado sugerido según su resultado),
  cobra solo la matrícula en efectivo y abre el recibo, sin pasar por Caja. Requiere el cobro de matrícula programado para el aula.
- Base de datos: se crea siempre desde cero con `01_ddl_v2.sql` + `02_dml_v2.sql` (no hay migraciones).
- **Reporte de Calificaciones** (Reportes, cuarto reporte; Administrador y Cajero): notas de los estudiantes con matrícula activa por grado y sección, resumen por asignatura (promedio y % de aprobación), situación proyectada de cada estudiante y asignaturas retrasadas pendientes. Exporta a Excel y CSV.
