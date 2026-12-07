"""Programación de cobros (Pago) y generación automática de Detalle_pago."""
import datetime
from decimal import Decimal

from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import ErrorValidacion, redirigir
from modulos.comun import (asignar_cargos_pago, combos_filtro, contar, grados, hoy_iso, mapa_secciones_json, monto_vigente, nombre_sql,
                           obtener_o_404, where_aula)
from modulos.util import Validador, rango_fechas
from views.layout import (badge_estado, boton, csrf, e, errores_html, fmt_fecha, form_eliminar, form_filtros, lps, opciones,
                          pagina, resultados, tabla, tarjeta, volver)

PAT_MONTO = "[0-9]{1,8}(\\.[0-9]{1,2})?"


def _tipos():
    return [(t["Id_tipo"], t["Descripcion"]) for t in consultar("SELECT Id_tipo, Descripcion FROM Tipos_pago ORDER BY Descripcion")]


@requiere_roles(ADMIN)
def listar(req):
    tipo = req.p("tipo")
    where, params = [], []
    where_aula(req, where, params)
    if tipo.isdigit(): where.append("pg.Id_tipo=%s"); params.append(int(tipo))
    filas = consultar(
        f"""SELECT pg.*, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago, g.Num_grado, s.Cod_seccion,
                   (SELECT COUNT(*) FROM Detalle_pago d WHERE d.Id_pago=pg.Id_pago) AS generados,
                   (SELECT COUNT(*) FROM Detalle_pago d WHERE d.Id_pago=pg.Id_pago AND d.Estado='Pagado') AS pagados
            FROM Pago pg JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo JOIN Grado_seccion gs ON gs.Id_grado_seccion=pg.Id_grado_seccion
            JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY pg.Fecha_limite DESC, g.Id_grado, s.Cod_seccion LIMIT 300""", params)
    rows = [[e(f["Id_pago"]), e(f["Tipo"]), e(f["Desc_pago"]), e(f["Num_grado"]), e(f["Cod_seccion"]), lps(f["Monto"]), lps(f["Cargo_adicional"]),
             fmt_fecha(f["Fecha_inicial"]), fmt_fecha(f["Fecha_limite"]), f'{f["pagados"]} / {f["generados"]}',
             boton(f"/cobros/ver?id={f['Id_pago']}", "Ver", "outline-primary", extra=" btn-sm") + " "
             + boton(f"/cobros/editar?id={f['Id_pago']}", "Editar", "outline-secondary", extra=" btn-sm") + " "
             + form_eliminar(req, "/cobros/eliminar", {"id": f["Id_pago"]}, "¿Eliminar este cobro programado y sus cargos pendientes?")] for f in filas]
    filtro = form_filtros(combos_filtro(req.p("grado"), req.p("seccion"), "col-md-3")
                          + f'<div class="col-md-3"><select class="form-select" name="tipo" aria-label="Concepto">{opciones(_tipos(), tipo, "Todos los conceptos")}</select></div>')
    cuerpo = resultados(tabla(["#", "Tipo", "Descripción", "Grado", "Sección", "Monto", "Cargo por mora", "Desde", "Fecha límite", "Pagados / generados", ""], rows,
                              "No hay cobros programados."))
    return pagina(req, "Programación de cobros", tarjeta("Cobros programados", filtro + cuerpo, boton("/cobros/nuevo", "Programar cobro", "primary", "bi-plus-lg")))


def _campos(val, editando=False, aula_txt=None):
    if editando:
        bloque_aula = (f'<div class="col-md-8"><label class="form-label">Grado y sección</label><input class="form-control" value="{e(aula_txt)}" disabled>'
                       '<div class="form-text">No puede cambiarse una vez generados los cargos.</div></div>')
    else:
        bloque_aula = (f'<div class="col-12" id="cobro-aulas" data-mapa="{mapa_secciones_json()}" data-sel="{e(val.get("aulas", ""))}">'
                       '<div class="row g-3"><div class="col-md-4"><label class="form-label">Grado *</label>'
                       f'<select class="form-select" name="id_grado" id="cg" required>{opciones([("todos", "Todos los grados")] + grados(), val.get("id_grado"), "Seleccione el grado...")}</select></div>'
                       '<div class="col-md-8" id="cs-wrap" hidden><label class="form-label">Secciones *</label><div class="chips" id="cs-chips"></div>'
                       '<input type="hidden" name="aulas" id="cs-aulas"><div class="form-text" id="cs-resumen"></div></div></div></div>')
    return f"""<div class="row g-3">
      <div class="col-md-4"><label class="form-label">Concepto (tipo de pago) *</label><select class="form-select" name="id_tipo" required>{opciones(_tipos(), val.get('id_tipo'), 'Seleccione...')}</select></div>
      <div class="col-md-8"><label class="form-label">Descripción *</label><input class="form-control" name="descripcion" value="{e(val.get('descripcion', ''))}" required minlength="3" maxlength="150" placeholder="Ej. Mensualidad de marzo 2027">
        <div class="form-text">Detalle del cobro; aparece en caja, recibos y reportes.</div></div>
      {bloque_aula}
      <div class="col-md-3"><label class="form-label">Monto (L.) *</label><input class="form-control" name="monto" value="{e(val.get('monto', ''))}" required inputmode="decimal" pattern="{PAT_MONTO}" placeholder="950.00" title="Número mayor que cero, hasta 2 decimales"></div>
      <div class="col-md-3"><label class="form-label">Cargo adicional por mora (L.)</label><input class="form-control" name="cargo_adicional" value="{e(val.get('cargo_adicional', '0.00'))}" required inputmode="decimal" pattern="{PAT_MONTO}" title="Cero o mayor, hasta 2 decimales">
        <div class="form-text">Solo se suma si el pago se realiza después de la fecha límite.</div></div>
      <div class="col-md-3"><label class="form-label">Fecha inicial *</label><input type="date" class="form-control" name="fecha_inicial" value="{e(val.get('fecha_inicial', hoy_iso()))}" required></div>
      <div class="col-md-3"><label class="form-label">Fecha límite *</label><input type="date" class="form-control" name="fecha_limite" value="{e(val.get('fecha_limite', ''))}" required></div></div>"""


def _leer(req, v):
    tipo = v.id(req.p("id_tipo"), "el concepto de cobro")
    if tipo and not contar("SELECT COUNT(*) FROM Tipos_pago WHERE Id_tipo=%s", (tipo,)):
        v.error("El tipo de pago seleccionado no existe.")
    desc = v.texto(req.p("descripcion"), "La descripción", True, 150)
    if desc and (len(desc) < 3 or not any(ch.isalpha() for ch in desc)):
        v.error("La descripción debe tener al menos 3 caracteres e incluir letras (ej. «Mensualidad de marzo 2027»).")
    monto = v.monto(req.p("monto"), "El monto")
    cargo = v.monto(req.p("cargo_adicional"), "El cargo adicional", permitir_cero=True)
    fi = v.fecha(req.p("fecha_inicial"), "La fecha inicial", permitir_futura=True)
    fl = v.fecha(req.p("fecha_limite"), "La fecha límite", permitir_futura=True)
    rango_fechas(v, fi, fl, "la fecha inicial", "La fecha límite")
    if monto is not None and cargo is not None and monto + cargo > Decimal("99999999.99"):
        v.error("El monto más el cargo adicional no puede superar L. 99,999,999.99.")
    return tipo, desc, monto, cargo, fi, fl


def _leer_aulas(req, v):
    """Grado + una o varias secciones (ids de Grado_seccion separados por coma) -> lista validada de aulas."""
    todos = req.p("id_grado") == "todos"
    g = None if todos else v.id(req.p("id_grado"), "el grado")
    crudo = [x for x in req.p("aulas").split(",") if x]
    if not crudo:
        v.error("Seleccione al menos una sección.")
        return []
    if any(not x.isdigit() or len(x) > 9 for x in crudo):
        v.error("La selección de secciones no es válida.")
        return []
    ids = sorted({int(x) for x in crudo})
    if not g and not todos:
        return []
    marcas = ",".join(["%s"] * len(ids))
    validas = consultar(f"SELECT gs.Id_grado_seccion, CONCAT(gr.Num_grado, ' ', s.Cod_seccion) AS Cod_seccion FROM Grado_seccion gs "
                        f"JOIN Seccion s ON s.Id_seccion=gs.Id_seccion JOIN Grado gr ON gr.Id_grado=gs.Id_grado "
                        f"WHERE {'1=1' if todos else 'gs.Id_grado=%s'} AND gs.Id_grado_seccion IN ({marcas}) ORDER BY gr.Id_grado, s.Cod_seccion",
                        ([] if todos else [g]) + ids)
    if len(validas) != len(ids):
        v.error("Alguna de las secciones seleccionadas no pertenece al grado elegido.")
        return []
    return [(x["Id_grado_seccion"], x["Cod_seccion"]) for x in validas]


def _form(req, titulo, accion, val, errores=None, editando=False, extra="", aula_txt=None):
    aviso = "" if editando else ('<div class="alert alert-info mt-3 mb-0 small">Al guardar, el sistema genera automáticamente un cargo <strong>Pendiente</strong> '
                                 'para cada estudiante registrado en las aulas elegidas. Un estudiante que ingresó tarde no recibe las mensualidades de meses anteriores a su ingreso. El cargo adicional solo se aplica si el pago se hace después de la fecha límite.</div>')
    cuerpo = (f'{errores_html(errores)}<form method="post" action="{accion}">{csrf(req)}{extra}{_campos(val, editando, aula_txt)}{aviso}'
              f'<div class="mt-3"><button class="btn btn-primary">Guardar</button> {boton("/cobros", "Cancelar")}</div></form>')
    return pagina(req, titulo, tarjeta(titulo, cuerpo))


@requiere_roles(ADMIN)
def nuevo(req):
    if req.metodo == "GET":
        return _form(req, "Programar cobro", "/cobros/nuevo", {})
    try:
        v = Validador()
        tipo, desc, monto, cargo, fi, fl = _leer(req, v)
        aulas = _leer_aulas(req, v)
        if tipo and fi and fl:
            for aid, cod in aulas:
                if contar("SELECT COUNT(*) FROM Pago WHERE Id_tipo=%s AND Descripcion=%s AND Id_grado_seccion=%s AND Fecha_inicial=%s AND Fecha_limite=%s", (tipo, desc, aid, fi, fl)):
                    v.error(f"Ya existe un cobro idéntico para la sección {cod} (mismo tipo, descripción y fechas); evite cobrar dos veces lo mismo.")
        v.lanzar()
        creados, total_cargos = [], 0
        with transaccion() as cur:       # todo o nada: un Pago por sección y sus cargos
            for aid, cod in aulas:
                cur.execute("""INSERT INTO Pago (Id_tipo, Descripcion, Id_grado_seccion, Monto, Cargo_adicional, Fecha_inicial, Fecha_limite)
                               VALUES (%s,%s,%s,%s,%s,%s,%s)""", (tipo, desc, aid, monto, cargo, fi, fl))
                pid = cur.lastrowid
                # a todos los estudiantes del aula a quienes corresponde según su fecha de ingreso
                # (Monto_asignado = monto base; la mora se suma al cobrar solo si ya venció)
                total_cargos += asignar_cargos_pago(cur, pid)
                creados.append(pid)
        secs = ", ".join(c for _, c in aulas) if len(aulas) <= 6 else f"{len(aulas)} aulas"
        if total_cargos:
            req.flash("ok", f"Cobro programado en {len(aulas)} aula(s) ({secs}): se generaron {total_cargos} cargo(s) pendiente(s) de {lps(monto)} cada uno.")
        else:
            req.flash("warn", f"Cobro programado ({secs}), pero no hay estudiantes a quienes les corresponda en esas aulas (o aún no hay estudiantes): no se generaron cargos.")
        return redirigir(f"/cobros/ver?id={creados[0]}" if len(creados) == 1 else "/cobros")
    except ErrorValidacion as ex:
        return _form(req, "Programar cobro", "/cobros/nuevo", req.form, ex.mensajes)


@requiere_roles(ADMIN)
def ver(req):
    pid = req.entero() or 0
    pg = obtener_o_404("""SELECT pg.*, tp.Descripcion AS Tipo, g.Num_grado, s.Cod_seccion FROM Pago pg JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo
                          JOIN Grado_seccion gs ON gs.Id_grado_seccion=pg.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado
                          JOIN Seccion s ON s.Id_seccion=gs.Id_seccion WHERE pg.Id_pago=%s""", (pid,), "cobro programado")
    datos = (f'<dl class="row mb-0"><dt class="col-sm-3">Tipo de pago</dt><dd class="col-sm-9">{e(pg["Tipo"])}</dd>'
             f'<dt class="col-sm-3">Descripción</dt><dd class="col-sm-9">{e(pg["Descripcion"])}</dd>'
             f'<dt class="col-sm-3">Grado</dt><dd class="col-sm-9">{e(pg["Num_grado"])}</dd>'
             f'<dt class="col-sm-3">Sección</dt><dd class="col-sm-9">{e(pg["Cod_seccion"])}</dd>'
             f'<dt class="col-sm-3">Monto</dt><dd class="col-sm-9">{lps(pg["Monto"])}</dd>'
             f'<dt class="col-sm-3">Cargo adicional por mora</dt><dd class="col-sm-9">{lps(pg["Cargo_adicional"])} <span class="text-muted small">(solo si se paga después de la fecha límite; total: {lps(pg["Monto"] + pg["Cargo_adicional"])})</span></dd>'
             f'<dt class="col-sm-3">Vigencia</dt><dd class="col-sm-9">{fmt_fecha(pg["Fecha_inicial"])} al {fmt_fecha(pg["Fecha_limite"])}</dd></dl>')
    acc = (f'<form method="post" action="/cobros/sincronizar" class="d-inline">{csrf(req)}<input type="hidden" name="id" value="{pid}">'
           '<button class="btn btn-outline-success btn-sm">Generar cargos faltantes</button></form> '
           + boton(f"/cobros/editar?id={pid}", "Editar", "outline-primary", extra=" btn-sm"))
    det = consultar(f"""SELECT d.*, e.Id_estudiante, {nombre_sql('p')} AS nombre, p.DNI,
                        (SELECT t.Monto_abonado FROM Transaccion_pago t WHERE t.Id_detalle_pago=d.Id_detalle_pago ORDER BY t.Id_transaccion DESC LIMIT 1) AS pagado
                        FROM Detalle_pago d JOIN Estudiante e ON e.Id_estudiante=d.Id_estudiante
                        JOIN Persona p ON p.Id_persona=e.Id_persona WHERE d.Id_pago=%s ORDER BY p.Primer_apellido""", (pid,))
    hoy = datetime.date.today()
    vig = monto_vigente(pg["Monto"], pg["Cargo_adicional"], pg["Fecha_limite"], hoy)
    rows = [[e(d["DNI"]), f'<a href="/estudiantes/ver?id={d["Id_estudiante"]}">{e(d["nombre"])}</a>',
             lps(vig if d["Estado"] == "Pendiente" else (d["pagado"] if d["pagado"] is not None else pg["Monto"])),
             badge_estado(d["Estado"], d["Estado"] == "Pendiente" and pg["Fecha_limite"] < hoy), fmt_fecha(d["Fecha_cancelacion"]) if d["Fecha_cancelacion"] else "—"] for d in det]
    pagados = sum(1 for d in det if d["Estado"] == "Pagado")
    return pagina(req, "Cobro programado", tarjeta("Cobro programado", datos, acc) +
                  tarjeta(f"Cargos por estudiante ({pagados} pagados de {len(det)})", tabla(["DNI", "Estudiante", "Monto", "Estado", "Cancelado"], rows, "Sin cargos generados.")) +
                  volver("/cobros", "Volver a cobros"))


@requiere_roles(ADMIN)
def editar(req):
    pid = req.entero() or 0
    pg = obtener_o_404("""SELECT pg.*, CONCAT(g.Num_grado, ' · Sección ', s.Cod_seccion) AS aula_txt FROM Pago pg
                          JOIN Grado_seccion gs ON gs.Id_grado_seccion=pg.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado
                          JOIN Seccion s ON s.Id_seccion=gs.Id_seccion WHERE pg.Id_pago=%s""", (pid,), "cobro programado")
    aula_txt = pg["aula_txt"]
    extra = f'<input type="hidden" name="id" value="{pid}">'
    if req.metodo == "GET":
        val = {"id_tipo": pg["Id_tipo"], "descripcion": pg["Descripcion"], "monto": pg["Monto"], "cargo_adicional": pg["Cargo_adicional"],
               "fecha_inicial": pg["Fecha_inicial"].isoformat(), "fecha_limite": pg["Fecha_limite"].isoformat()}
        return _form(req, "Editar cobro programado", "/cobros/editar", val, editando=True, extra=extra, aula_txt=aula_txt)
    try:
        v = Validador()
        tipo, desc, monto, cargo, fi, fl = _leer(req, v)
        hay_tx = contar("""SELECT COUNT(*) FROM Transaccion_pago t JOIN Detalle_pago d ON d.Id_detalle_pago=t.Id_detalle_pago WHERE d.Id_pago=%s""", (pid,))
        if hay_tx and monto is not None and cargo is not None and (monto != pg["Monto"] or cargo != pg["Cargo_adicional"]):
            v.error("No se puede cambiar el monto: ya existen pagos registrados para este cobro.")
        v.lanzar()
        with transaccion() as cur:
            cur.execute("UPDATE Pago SET Id_tipo=%s, Descripcion=%s, Monto=%s, Cargo_adicional=%s, Fecha_inicial=%s, Fecha_limite=%s WHERE Id_pago=%s", (tipo, desc, monto, cargo, fi, fl, pid))
            cur.execute("UPDATE Detalle_pago SET Monto_asignado=%s WHERE Id_pago=%s AND Estado='Pendiente'", (monto, pid))
        req.flash("ok", "Cobro actualizado (los cargos pendientes se recalcularon).")
        return redirigir(f"/cobros/ver?id={pid}")
    except ErrorValidacion as ex:
        return _form(req, "Editar cobro programado", "/cobros/editar", req.form, ex.mensajes, True, extra, aula_txt)


@requiere_roles(ADMIN)
def sincronizar(req):
    pid = req.entero() or 0
    pg = obtener_o_404("SELECT * FROM Pago WHERE Id_pago=%s", (pid,), "cobro programado")
    with transaccion() as cur:
        n = asignar_cargos_pago(cur, pid)
    req.flash("ok" if n else "info", f"Se generaron {n} cargo(s) faltante(s)." if n else "Todos los estudiantes a quienes corresponde ya tienen su cargo.")
    return redirigir(f"/cobros/ver?id={pid}")


@requiere_roles(ADMIN)
def eliminar(req):
    pid = req.entero() or 0
    obtener_o_404("SELECT 1 FROM Pago WHERE Id_pago=%s", (pid,), "cobro programado")
    n = contar("SELECT COUNT(*) FROM Transaccion_pago t JOIN Detalle_pago d ON d.Id_detalle_pago=t.Id_detalle_pago WHERE d.Id_pago=%s", (pid,))
    if n:
        req.flash("error", f"No se puede eliminar el cobro: tiene {n} transacción(es) de pago registradas (historial financiero).")
        return redirigir("/cobros")
    with transaccion() as cur:
        cur.execute("DELETE FROM Detalle_pago WHERE Id_pago=%s", (pid,))
        cur.execute("DELETE FROM Pago WHERE Id_pago=%s", (pid,))
    req.flash("ok", "Cobro programado eliminado junto con sus cargos pendientes.")
    return redirigir("/cobros")


RUTAS = [
    ("GET", "/cobros", listar), ("GET", "/cobros/ver", ver),
    ("GET", "/cobros/nuevo", nuevo), ("POST", "/cobros/nuevo", nuevo),
    ("GET", "/cobros/editar", editar), ("POST", "/cobros/editar", editar),
    ("POST", "/cobros/sincronizar", sincronizar), ("POST", "/cobros/eliminar", eliminar),
]
