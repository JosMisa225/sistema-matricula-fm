"""Consultas y fragmentos reutilizados por varios módulos."""
from datetime import date

from db.conexion import consultar, escalar, una_fila
import datetime
from modulos.base import ErrorNoEncontrado, ErrorValidacion
import uuid
import json
import unicodedata

from views.layout import e, opciones

NOMBRE_SQL = "CONCAT_WS(' ', {a}.Primer_nombre, {a}.Segundo_nombre, {a}.Primer_apellido, {a}.Segundo_apellido)"


PARENTESCOS = ("Padre", "Madre", "Abuelo(a)", "Tío(a)", "Hermano(a)", "Tutor legal", "Otro")
FORMAS_PAGO = ("Efectivo", "Transferencia", "Tarjeta", "Cheque")   # el sistema solo cobra en efectivo; la columna conserva el ENUM del modelo
NOTA_MINIMA = 70        # nota/promedio mínimo para aprobar (70 aprueba)
MAX_RETRASADAS = 3      # máximo de asignaturas retrasadas con las que se puede pasar de grado
RESULTADOS = ("En curso", "Aprobado", "Aprobado con retrasadas", "Reprobado", "Egresado", "No cursado")


def combo_parentesco(seleccionado=None, vacio="Seleccione..."):
    return opciones([(p, p) for p in PARENTESCOS], seleccionado, vacio)


def combo_forma_pago(seleccionada="Efectivo"):
    return opciones([(f, f) for f in FORMAS_PAGO], seleccionada, None)


def anio_escolar():
    """Año escolar en curso: el de la matrícula más reciente mientras siga abierta; si todas están finalizadas (año cerrado), el siguiente."""
    mx = escalar("SELECT MAX(Anio) FROM Matricula")
    if not mx:
        return datetime.date.today().year
    abiertas = escalar("SELECT COUNT(*) FROM Matricula WHERE Anio=%s AND Estado<>'Finalizada'", (mx,))
    return int(mx) if abiertas else int(mx) + 1


def nuevo_numero_recibo(cur, id_transaccion):
    """Número de recibo legible a partir del identificador: REC-000123."""
    numero = f"REC-{id_transaccion:06d}"
    cur.execute("UPDATE Transaccion_pago SET Numero_recibo=%s WHERE Id_transaccion=%s", (numero, id_transaccion))
    return numero


def nombre_sql(alias="p"):
    return NOMBRE_SQL.format(a=alias)


def aulas():
    return consultar(
        """SELECT gs.Id_grado_seccion, g.Num_grado, s.Cod_seccion,
                  CONCAT(g.Num_grado, ' - ', s.Cod_seccion) AS aula
           FROM Grado_seccion gs JOIN Grado g ON g.Id_grado = gs.Id_grado
           JOIN Seccion s ON s.Id_seccion = gs.Id_seccion
           ORDER BY g.Id_grado, s.Cod_seccion""")


def opciones_aulas(seleccionada=None, vacio=None):
    return opciones([(a["Id_grado_seccion"], a["aula"]) for a in aulas()], seleccionada, vacio)


def obtener_o_404(sql, params, nombre="registro"):
    fila = una_fila(sql, params)
    if not fila:
        raise ErrorNoEncontrado(f"El {nombre} solicitado no existe o fue eliminado.")
    return fila


def hoy_iso():
    return date.today().isoformat()


def contar(sql, params=()):
    return int(escalar(sql, params) or 0)


def telefonos_de(id_persona):
    return consultar("SELECT Id_telefono, Num_telefono FROM Telefono WHERE Id_persona=%s ORDER BY Id_telefono", (id_persona,))


# ----------------------------------------------------------- grado / sección separados
def grados():
    return [(r["Id_grado"], r["Num_grado"]) for r in consultar("SELECT Id_grado, Num_grado FROM Grado ORDER BY Id_grado")]


def secciones():
    return [(r["Id_seccion"], r["Cod_seccion"]) for r in consultar("SELECT Id_seccion, Cod_seccion FROM Seccion ORDER BY Cod_seccion")]


def combos_filtro(grado="", seccion="", col="col-md-3", todos_g="Todos los grados", todas_s="Todas las secciones"):
    """Dos combos independientes para filtrar listados (grado y sección)."""
    return (f'<div class="{col}"><select class="form-select" name="grado" aria-label="Grado">{opciones(grados(), grado, todos_g)}</select></div>'
            f'<div class="{col}"><select class="form-select" name="seccion" aria-label="Sección">{opciones(secciones(), seccion, todas_s)}</select></div>')


def where_aula(req, where, params, alias="gs"):
    """Agrega al WHERE los filtros grado/seccion de la petición (alias = Grado_seccion)."""
    g, s = req.p("grado"), req.p("seccion")
    if g.isdigit():
        where.append(f"{alias}.Id_grado=%s"); params.append(int(g))
    if s.isdigit():
        where.append(f"{alias}.Id_seccion=%s"); params.append(int(s))


def combos_aula(grado="", seccion="", col="col-md-3", requerido=True):
    """Combos grado -> sección para formularios: la sección solo muestra las habilitadas para el grado elegido."""
    por_seccion = {}
    for r in consultar("SELECT Id_grado, Id_seccion FROM Grado_seccion"):
        por_seccion.setdefault(r["Id_seccion"], []).append(str(r["Id_grado"]))
    s_sel = str(seccion) if seccion not in (None, "") else ""
    ops = ['<option value="">Seleccione la sección...</option>']
    for sid, cod in secciones():
        sel = " selected" if s_sel == str(sid) else ""
        ops.append(f'<option value="{sid}" data-g="{" ".join(por_seccion.get(sid, []))}"{sel}>{e(cod)}</option>')
    req_attr = "required" if requerido else ""
    return (f'<div data-aula class="contents" style="display:contents">'
            f'<div class="{col}"><label class="form-label">Grado{" *" if requerido else ""}</label>'
            f'<select class="form-select" name="id_grado" data-aula-g {req_attr}>{opciones(grados(), grado, "Seleccione el grado...")}</select></div>'
            f'<div class="{col}"><label class="form-label">Sección{" *" if requerido else ""}</label>'
            f'<select class="form-select" name="id_seccion" data-aula-s {req_attr}>{"".join(ops)}</select></div></div>')


def aula_de(id_grado_seccion):
    """(id_grado, id_seccion) de un Grado_seccion, o ('', '')."""
    f = una_fila("SELECT Id_grado, Id_seccion FROM Grado_seccion WHERE Id_grado_seccion=%s", (id_grado_seccion,)) if id_grado_seccion else None
    return (f["Id_grado"], f["Id_seccion"]) if f else ("", "")


def resolver_aula(v, req):
    """Lee id_grado + id_seccion del formulario y devuelve el Id_grado_seccion (o None con error)."""
    g = v.id(req.p("id_grado"), "el grado")
    s = v.id(req.p("id_seccion"), "la sección")
    if g and s:
        fila = una_fila("SELECT Id_grado_seccion FROM Grado_seccion WHERE Id_grado=%s AND Id_seccion=%s", (g, s))
        if not fila:
            v.error("Esa sección no está habilitada para el grado seleccionado.")
            return None
        return fila["Id_grado_seccion"]
    return None


def mapa_secciones_json():
    """{id_grado: [{id: Id_grado_seccion, cod: 'A'}, ...]} para el selector múltiple de secciones."""
    mapa = {}
    for r in consultar("""SELECT gs.Id_grado, gs.Id_grado_seccion, s.Cod_seccion FROM Grado_seccion gs
                          JOIN Seccion s ON s.Id_seccion=gs.Id_seccion ORDER BY gs.Id_grado, s.Cod_seccion"""):
        mapa.setdefault(str(r["Id_grado"]), []).append({"id": r["Id_grado_seccion"], "cod": r["Cod_seccion"]})
    por_cod = {}                       # "todos": una casilla por sección con las aulas de todos los grados que la tienen
    for lista in mapa.values():
        for a in lista:
            por_cod.setdefault(a["cod"], []).append(str(a["id"]))
    mapa["todos"] = [{"id": ",".join(ids), "cod": cod} for cod, ids in sorted(por_cod.items())]
    return e(json.dumps(mapa))


# --------------------------------------------------- monto vigente de un cargo pendiente
# El cargo adicional solo se suma cuando ya pasó la fecha límite.
def monto_vigente(monto, cargo, fecha_limite, hoy=None):
    hoy = hoy or date.today()
    return monto + (cargo if fecha_limite < hoy else 0)


def selector_tutor(id_tutor=None, excluir_estudiante=0):
    """Buscador de tutor por nombre o DNI (reemplaza al combo). Envía el campo oculto 'id_tutor'."""
    sel, valor = "", ""
    if id_tutor:
        t = una_fila(f"""SELECT t.Id_tutor, {nombre_sql('p')} AS nombre, p.DNI FROM Tutor t JOIN Persona p ON p.Id_persona=t.Id_persona WHERE t.Id_tutor=%s""", (id_tutor,))
        if t:
            valor = str(t["Id_tutor"])
            sel = f'Tutor seleccionado: {e(t["nombre"])} (DNI {e(t["DNI"])})'
    return (f'<div class="sel-tutor" data-api="/api/tutores" data-excluir="{int(excluir_estudiante)}">'
            f'<input type="hidden" name="id_tutor" class="st-id" value="{e(valor)}">'
            '<div class="input-group"><span class="input-group-text"><i class="bi bi-search"></i></span>'
            '<input class="form-control st-buscar" type="search" autocomplete="off" placeholder="Buscar tutor por nombre o DNI..."></div>'
            '<div class="lista-busqueda st-lista mt-2" hidden></div>'
            f'<div class="st-sel small mt-2 {"text-primary" if sel else "text-muted"}">{sel}</div></div>')


def concepto(tipo, desc):
    """Texto de concepto: «Tipo — Descripción» (solo el tipo si la descripción es igual)."""
    tipo, desc = (tipo or "").strip(), (desc or "").strip()
    return tipo if not desc or desc.lower() == tipo.lower() else f"{tipo} — {desc}"


# --------------------------------------------------- cargos automáticos filtrados por fecha de ingreso
def es_tipo_matricula(descripcion):
    """¿El tipo de pago es una matrícula/inscripción? (sin importar tildes ni mayúsculas)."""
    t = "".join(ch for ch in unicodedata.normalize("NFD", (descripcion or "").strip().lower()) if unicodedata.category(ch) != "Mn")
    return t.startswith(("matricula", "inscripcion"))


# Regla de qué cobros de un aula le corresponden a un estudiante, según su fecha de ingreso ({ref}):
#  - matrícula/inscripción: la más reciente programada para el aula;
#  - mensualidades: las cuyo vencimiento cae en el mes de ingreso o después (no las de meses anteriores);
#  - cualquier otro cobro (actividades puntuales): solo si todavía no venció al ingresar.
_REGLA = """((tp.Descripcion LIKE 'matricula%%' OR tp.Descripcion LIKE 'inscripcion%%')
              AND pg.Id_pago = (SELECT p2.Id_pago FROM Pago p2 WHERE p2.Id_grado_seccion = pg.Id_grado_seccion AND p2.Id_tipo = pg.Id_tipo
                                ORDER BY p2.Fecha_limite DESC, p2.Id_pago DESC LIMIT 1))
          OR (tp.Descripcion LIKE 'mensualidad%%' AND pg.Fecha_limite >= DATE_FORMAT({ref}, '%%Y-%%m-01'))
          OR (tp.Descripcion NOT LIKE 'matricula%%' AND tp.Descripcion NOT LIKE 'inscripcion%%' AND tp.Descripcion NOT LIKE 'mensualidad%%'
              AND pg.Fecha_limite >= {ref})"""


def asignar_cargos_estudiante(cur, id_estudiante, id_aula, fecha_ingreso):
    """Crea (sin duplicar) los cargos Pendientes del aula que le corresponden desde su fecha de ingreso. Devuelve cuántos creó.
    Debe llamarse dentro de una transacción abierta."""
    cur.execute(
        f"""INSERT INTO Detalle_pago (Id_pago, Id_estudiante, Monto_asignado, Fecha_cancelacion, Estado)
            SELECT pg.Id_pago, %s, pg.Monto, NULL, 'Pendiente' FROM Pago pg JOIN Tipos_pago tp ON tp.Id_tipo = pg.Id_tipo
            WHERE pg.Id_grado_seccion = %s
              AND NOT EXISTS (SELECT 1 FROM Detalle_pago d WHERE d.Id_pago = pg.Id_pago AND d.Id_estudiante = %s)
              AND ({_REGLA.format(ref='%s')})""",
        (id_estudiante, id_aula, id_estudiante, fecha_ingreso, fecha_ingreso))
    return cur.rowcount


def asignar_cargos_pago(cur, id_pago):
    """Crea los cargos de un cobro recién programado para todos los estudiantes del aula a quienes les corresponde por su fecha de ingreso."""
    cur.execute(
        f"""INSERT INTO Detalle_pago (Id_pago, Id_estudiante, Monto_asignado, Fecha_cancelacion, Estado)
            SELECT pg.Id_pago, e.Id_estudiante, pg.Monto, NULL, 'Pendiente'
            FROM Pago pg JOIN Tipos_pago tp ON tp.Id_tipo = pg.Id_tipo JOIN Matricula_actual ma ON ma.Id_grado_seccion = pg.Id_grado_seccion AND ma.Estado <> 'Finalizada'
            JOIN Estudiante e ON e.Id_estudiante = ma.Id_estudiante
            WHERE pg.Id_pago = %s
              AND NOT EXISTS (SELECT 1 FROM Detalle_pago d WHERE d.Id_pago = pg.Id_pago AND d.Id_estudiante = e.Id_estudiante)
              AND ({_REGLA.format(ref='e.Fecha_ingreso')})""", (id_pago,))
    return cur.rowcount


def registrar_cobro(cur, id_detalle_pago, id_usuario):
    """Cobra un cargo en efectivo dentro de la transacción abierta: bloquea el cargo, lo marca Pagado, crea la transacción con su
    número de recibo y, si es la matrícula, activa la matrícula vigente. Devuelve (id_transaccion, era_matricula)."""
    cur.execute("""SELECT d.Estado, d.Id_estudiante, pg.Monto, pg.Cargo_adicional, pg.Fecha_limite, tp.Descripcion AS Tipo
                   FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo
                   WHERE d.Id_detalle_pago=%s FOR UPDATE""", (id_detalle_pago,))
    d = cur.fetchone()
    if not d:
        raise ErrorValidacion("El cargo no existe.")
    if d["Estado"] == "Pagado":
        raise ErrorValidacion("Este cargo ya fue pagado; no se puede cobrar dos veces.")
    if d["Estado"] == "Anulado":
        raise ErrorValidacion("Este cargo está anulado; reactívelo antes de cobrarlo.")
    ahora = datetime.datetime.now()
    monto = monto_vigente(d["Monto"], d["Cargo_adicional"], d["Fecha_limite"], ahora.date())   # lo calcula el servidor; la mora solo si ya venció
    # el número de recibo se completa con el identificador de la transacción (REC-000123) dentro de la misma transacción SQL
    cur.execute("INSERT INTO Transaccion_pago (Id_detalle_pago, Id_usuario, Numero_recibo, Forma_pago, Monto_abonado, Fecha_pago) VALUES (%s,%s,%s,'Efectivo',%s,%s)",
                (id_detalle_pago, id_usuario, "TMP-" + uuid.uuid4().hex[:16], monto, ahora))
    tx = cur.lastrowid
    nuevo_numero_recibo(cur, tx)
    cur.execute("UPDATE Detalle_pago SET Estado='Pagado', Fecha_cancelacion=%s, Monto_asignado=%s WHERE Id_detalle_pago=%s AND Estado='Pendiente'",
                (ahora.date(), monto, id_detalle_pago))
    if cur.rowcount != 1:
        raise ErrorValidacion("No se pudo actualizar el cargo; la operación fue cancelada.")
    matricula = es_tipo_matricula(d["Tipo"])
    if matricula:   # pagar la matrícula activa la matrícula vigente del estudiante (Pendiente -> Activa); en dos pasos por la restricción 1093 de MySQL
        cur.execute("SELECT Id_matricula FROM Matricula_actual WHERE Id_estudiante=%s", (d["Id_estudiante"],))
        m = cur.fetchone()
        if m:
            cur.execute("UPDATE Matricula SET Estado='Activa' WHERE Id_matricula=%s AND Estado='Pendiente'", (m["Id_matricula"],))
    return tx, matricula


def aula_sugerida(id_grado_seccion, resultado):
    """(id_grado, id_seccion) sugeridos para la nueva matrícula: grado siguiente con la misma sección si aprobó; el mismo aula si reprobó."""
    g, sec = aula_de(id_grado_seccion)
    if resultado in ("Aprobado", "Aprobado con retrasadas") and g:
        sig = escalar("SELECT MIN(Id_grado) FROM Grado WHERE Id_grado > %s", (g,))
        if sig:
            existe = contar("SELECT COUNT(*) FROM Grado_seccion WHERE Id_grado=%s AND Id_seccion=%s", (sig, sec))
            return sig, (sec if existe else "")
    return g, sec


def resumen_academico(cur, anio=None):
    """Para cada matrícula ACTIVA (del año indicado o de cualquiera): promedio, asignaturas reprobadas y notas faltantes.
    Se calcula con las asignaturas que el grado tiene configuradas en Grado_asignatura."""
    cur.execute(
        """SELECT m.Id_matricula, m.Id_estudiante, m.Anio, gs.Id_grado, CONCAT_WS(' ', p.Primer_nombre, p.Primer_apellido) AS nombre,
                  COUNT(ga.Id_asignatura) AS requeridas, COUNT(c.Id_calificacion) AS con_nota, AVG(c.Nota) AS promedio,
                  COALESCE(SUM(c.Nota < %s), 0) AS reprobadas
           FROM Matricula m JOIN Grado_seccion gs ON gs.Id_grado_seccion = m.Id_grado_seccion
           JOIN Estudiante e ON e.Id_estudiante = m.Id_estudiante JOIN Persona p ON p.Id_persona = e.Id_persona
           LEFT JOIN Grado_asignatura ga ON ga.Id_grado = gs.Id_grado
           LEFT JOIN Calificacion c ON c.Id_matricula = m.Id_matricula AND c.Id_asignatura = ga.Id_asignatura
           WHERE m.Estado = 'Activa'
           GROUP BY m.Id_matricula, m.Id_estudiante, m.Anio, gs.Id_grado, p.Primer_nombre, p.Primer_apellido""", (NOTA_MINIMA,))
    return cur.fetchall()


def decidir_resultado(promedio, reprobadas, id_grado, ultimo_grado):
    """Regla de promoción: promedio >= 70 y sin reprobadas -> Aprobado (Egresado en el último grado); promedio >= 70 con hasta MAX_RETRASADAS
    reprobadas -> Aprobado con retrasadas (en el último grado no se egresa con asignaturas pendientes: repite); en otro caso Reprobado."""
    if promedio is None or promedio < NOTA_MINIMA or reprobadas > MAX_RETRASADAS:
        return "Reprobado"
    if reprobadas == 0:
        return "Egresado" if id_grado == ultimo_grado else "Aprobado"
    return "Reprobado" if id_grado == ultimo_grado else "Aprobado con retrasadas"
