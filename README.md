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
> **Reglas de matrícula y cobros (v2.1):**
> - Primero se busca o registra al **tutor** y luego al estudiante (vinculado a ese tutor en la misma transacción). Todo estudiante debe tener al menos un tutor.
> - Un estudiante nuevo queda **registrado, sin matrícula** y recibe automáticamente los cobros vigentes de su aula según su **fecha de ingreso**: la matrícula más reciente, las mensualidades del mes de ingreso en adelante (no las de meses anteriores) y los cobros puntuales que no hayan vencido.
> - Pasa a **matriculado** al pagar la matrícula en caja. En *Administración → Año escolar* se cierra el año y todos vuelven a "sin matrícula".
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
sql/01_ddl_v2.sql       Tablas en 3FN (BD sistema_matricula_fm_v2; Pago incluye Descripcion)
sql/02_dml_v2.sql       Datos: 34 estudiantes, 27 tutores, Primer–Sexto Grado, SEC-A/SEC-B
sql/03_poblar_masivo.sql Carga opcional: +350 estudiantes y +340 tutores (hermanos comparten tutores); requiere grados 1-9 y secciones A-D
sql/04_migracion_v2_1.sql  SOLO si su base ya estaba cargada antes de esta versión (agrega Fecha_ingreso y el estado 'Anulado')
sql/05_asignar_cargos_filtrados.sql  Consulta de referencia: asigna cobros por fecha de ingreso
```

## Permisos por rol
- **Administrador:** todo (usuarios, estudiantes y tutores con sus datos personales y teléfonos, grados/secciones/aulas, estudiantes, tutores, tipos de pago, programación de cobros, caja, historial, reportes).
- **Cajero:** consulta de estudiantes, caja, historial y reportes. Cualquier otra URL responde **403 Acceso denegado**.

## Procesos TO-BE implementados
- **Programación de cobros:** al crear un `Pago`, en una sola transacción se genera un `Detalle_pago` *Pendiente* (monto base) para cada estudiante con `Matriculado = TRUE` de cada sección elegida (una o varias secciones de un grado). El `Cargo_adicional` solo se suma si el pago se hace después de la `Fecha_limite`.
- **Cobro en caja:** transacción atómica con bloqueo de fila (`FOR UPDATE`): inserta `Transaccion_pago` (usuario de la sesión, `NOW()`) y marca `Detalle_pago` como *Pagado* con `Fecha_cancelacion = CURDATE()`. El monto debe coincidir con el total a pagar (monto + cargo por mora si ya venció) y no se cobra dos veces. Genera recibo imprimible.
- **Reportes** (pantalla + `.xlsx` con formato y totales + `.csv`): ingresos por rango de fechas, morosidad y nómina de matrícula.

## Seguridad (para la sección de la rúbrica)
Contraseñas con bcrypt · cookies HttpOnly + SameSite · token CSRF en todo POST · consultas 100 % parametrizadas · escape `html.escape` en toda salida · bloqueo temporal tras 5 intentos fallidos · integridad referencial `ON DELETE RESTRICT` + mensajes amigables · respaldo recomendado: `mysqldump -u root -p sistema_matricula_fm_v2 > respaldo.sql` (programarlo diario con el Programador de tareas de Windows).
