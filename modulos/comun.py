"""Consultas y fragmentos reutilizados por varios módulos."""
from datetime import date

from db.conexion import consultar, escalar, una_fila
from modulos.base import ErrorNoEncontrado
import json
import unicodedata

from views.layout import e, opciones

NOMBRE_SQL = "CONCAT_WS(' ', {a}.Primer_nombre, {a}.Segundo_nombre, {a}.Primer_apellido, {a}.Segundo_apellido)"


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
            FROM Pago pg JOIN Tipos_pago tp ON tp.Id_tipo = pg.Id_tipo JOIN Estudiante e ON e.Id_grado_seccion = pg.Id_grado_seccion
            WHERE pg.Id_pago = %s
              AND NOT EXISTS (SELECT 1 FROM Detalle_pago d WHERE d.Id_pago = pg.Id_pago AND d.Id_estudiante = e.Id_estudiante)
              AND ({_REGLA.format(ref='e.Fecha_ingreso')})""", (id_pago,))
    return cur.rowcount
