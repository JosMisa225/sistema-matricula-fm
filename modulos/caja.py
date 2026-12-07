"""Caja: búsqueda de estudiantes, cobro atómico, recibo e historial de transacciones."""
import datetime
from decimal import Decimal

from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN, TODOS
from modulos.base import ErrorValidacion, descarga, redirigir
from modulos.comun import es_tipo_matricula, concepto, combos_filtro, monto_vigente, nombre_sql, obtener_o_404, where_aula
from modulos.util import Validador, like, rango_fechas
from views.layout import (badge_estado, boton, campo_busqueda, csrf, e, errores_html, fmt_fecha, fmt_fechahora, form_eliminar, form_filtros, lps,
                          pagina, resultados, tabla, tarjeta, volver)


@requiere_roles(*TODOS)
def buscar(req):
    q = req.p("q")
    where, params = [], []
    if q:
        where.append(f"(p.DNI LIKE %s OR {nombre_sql('p')} LIKE %s)"); params += [like(q), like(q)]
    where_aula(req, where, params)
    hoy = datetime.date.today()
    filas = consultar(
        f"""SELECT e.Id_estudiante, e.Matriculado, p.DNI, {nombre_sql('p')} AS nombre, g.Num_grado, s.Cod_seccion,
                   COUNT(d.Id_detalle_pago) AS pendientes,
                   COALESCE(SUM(pg.Monto + CASE WHEN pg.Fecha_limite < %s THEN pg.Cargo_adicional ELSE 0 END),0) AS deuda
            FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona
            JOIN Grado_seccion gs ON gs.Id_grado_seccion=e.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            LEFT JOIN Detalle_pago d ON d.Id_estudiante=e.Id_estudiante AND d.Estado='Pendiente'
            LEFT JOIN Pago pg ON pg.Id_pago=d.Id_pago
            {'WHERE ' + ' AND '.join(where) if where else ''}
            GROUP BY e.Id_estudiante, e.Matriculado, p.DNI, p.Primer_nombre, p.Segundo_nombre, p.Primer_apellido, p.Segundo_apellido, g.Id_grado, g.Num_grado, s.Cod_seccion
            ORDER BY g.Id_grado, s.Cod_seccion, p.Primer_apellido LIMIT 2000""", [hoy] + params)
    rows = [[e(f["DNI"]), e(f["nombre"]), e(f["Num_grado"]), e(f["Cod_seccion"]),
             "" if f["Matriculado"] else '<span class="badge bg-secondary">Sin matrícula</span>',
             (f'<span class="badge bg-warning">{int(f["pendientes"])}</span>' if f["pendientes"] else "0"), lps(f["deuda"]),
             boton(f"/caja/estudiante?id={f['Id_estudiante']}", "Ver cargos / Cobrar", "success", extra=" btn-sm")] for f in filas]
    form = form_filtros(campo_busqueda(q, "DNI o nombre del estudiante", "col-md-5") + combos_filtro(req.p("grado"), req.p("seccion"), "col-md-3"))
    return pagina(req, "Caja", tarjeta("Caja · buscar estudiante", form + resultados(
        tabla(["DNI", "Estudiante", "Grado", "Sección", "", "Cargos pend.", "Adeudado hoy", ""], rows, "No se encontraron estudiantes con esos criterios."))))


def _estudiante(eid):
    return obtener_o_404(
        f"""SELECT e.Id_estudiante, e.Matriculado, p.DNI, {nombre_sql('p')} AS nombre, g.Num_grado, s.Cod_seccion
            FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona JOIN Grado_seccion gs ON gs.Id_grado_seccion=e.Id_grado_seccion
            JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion WHERE e.Id_estudiante=%s""", (eid,), "estudiante")


@requiere_roles(*TODOS)
def estudiante(req):
    eid = req.entero() or 0
    est = _estudiante(eid)
    tutores = consultar(
        f"""SELECT {nombre_sql('p')} AS nombre, GROUP_CONCAT(DISTINCT t2.Num_telefono ORDER BY t2.Id_telefono SEPARATOR ', ') AS tels
            FROM Tutor_estudiante te JOIN Tutor t ON t.Id_tutor=te.Id_tutor JOIN Persona p ON p.Id_persona=t.Id_persona
            LEFT JOIN Telefono t2 ON t2.Id_persona=p.Id_persona
            WHERE te.Id_estudiante=%s
            GROUP BY t.Id_tutor, p.Primer_nombre, p.Segundo_nombre, p.Primer_apellido, p.Segundo_apellido
            ORDER BY p.Primer_apellido""", (eid,))
    filas_t = [[e(t["nombre"]), e(t["tels"] or "Sin teléfono")] for t in tutores]
    cargos = consultar(
        """SELECT d.Id_detalle_pago, d.Estado, d.Fecha_cancelacion, pg.Fecha_limite, pg.Monto, pg.Cargo_adicional, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago,
                  (SELECT t.Id_transaccion FROM Transaccion_pago t WHERE t.Id_detalle_pago=d.Id_detalle_pago ORDER BY t.Id_transaccion DESC LIMIT 1) AS id_tx,
                  (SELECT t.Monto_abonado FROM Transaccion_pago t WHERE t.Id_detalle_pago=d.Id_detalle_pago ORDER BY t.Id_transaccion DESC LIMIT 1) AS abonado
           FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo
           WHERE d.Id_estudiante=%s ORDER BY FIELD(d.Estado,'Pendiente','Anulado','Pagado'), pg.Fecha_limite""", (eid,))
    hoy = datetime.date.today()
    deuda, vencido = Decimal(0), Decimal(0)
    rows, clases = [], []
    for c in cargos:
        venc = c["Estado"] == "Pendiente" and c["Fecha_limite"] < hoy
        if c["Estado"] == "Pendiente":
            total = monto_vigente(c["Monto"], c["Cargo_adicional"], c["Fecha_limite"], hoy)
            mora = total - c["Monto"]
            deuda += total
            if venc: vencido += total
            # el monto no se edita: lo calcula el servidor (monto + mora solo si ya venció)
            accion = (f'<form method="post" action="/caja/cobrar" class="d-inline" '
                      f'onsubmit="return confirm(\'¿Registrar el cobro de {lps(total)}?\');">'
                      f'{csrf(req)}<input type="hidden" name="id_detalle_pago" value="{c["Id_detalle_pago"]}">'
                      f'<button class="btn btn-success btn-sm">Cobrar {lps(total)}</button></form>')
            if req.es_admin:
                accion += " " + form_eliminar(req, "/caja/anular", {"id_detalle_pago": c["Id_detalle_pago"], "accion": "anular"},
                                             "¿Anular este cargo? Dejará de contar como deuda; podrá reactivarlo después.", "Anular")
        elif c["Estado"] == "Anulado":
            total = c["Monto"]; mora = Decimal(0)
            accion = (form_eliminar(req, "/caja/anular", {"id_detalle_pago": c["Id_detalle_pago"], "accion": "reactivar"}, "¿Reactivar este cargo?", "Reactivar")
                      if req.es_admin else "")
        else:  # Pagado
            total = c["abonado"] if c["abonado"] is not None else c["Monto"]
            mora = max(total - c["Monto"], Decimal(0))
            accion = boton(f"/caja/recibo?id={c['id_tx']}", "Recibo", "outline-secondary", extra=" btn-sm") if c["id_tx"] else ""
        dias = f' <small class="text-danger">({(hoy - c["Fecha_limite"]).days} días de atraso)</small>' if venc else ""
        rows.append([e(concepto(c["Tipo"], c["Desc_pago"])), fmt_fecha(c["Fecha_limite"]) + dias, lps(c["Monto"]), lps(mora) if mora else "—", f"<strong>{lps(total)}</strong>",
                     badge_estado(c["Estado"], venc), fmt_fecha(c["Fecha_cancelacion"]) if c["Fecha_cancelacion"] else "—", accion])
        clases.append("table-danger" if venc else ("table-light text-muted" if c["Estado"] in ("Pagado", "Anulado") else ""))
    estado = ' <span class="badge bg-success">Matriculado</span>' if est["Matriculado"] else ' <span class="badge bg-secondary">Registrado, sin matrícula</span>'
    resumen = (f'<div class="row text-center mb-4"><div class="col"><div class="text-muted small">Total pendiente</div><div class="kpi text-warning">{lps(deuda)}</div></div>'
               f'<div class="col"><div class="text-muted small">Monto vencido</div><div class="kpi text-danger">{lps(vencido)}</div></div></div>')
    cabecera = (f'<div class="mb-3"><h5 class="mb-1">{e(est["nombre"])}{estado}</h5>'
                f'<div class="text-muted">DNI {e(est["DNI"])} · {e(est["Num_grado"])} · Sección {e(est["Cod_seccion"])}</div></div>')
    tabla_tutores = (f'<div class="mb-4"><div class="fw-semibold mb-2">Tutores</div>'
                     + tabla(["Tutor", "Teléfonos"], filas_t, "Sin tutores vinculados.") + "</div>")
    cont = (tarjeta("Cargos del estudiante", cabecera + tabla_tutores + resumen
                    + tabla(["Concepto", "Fecha límite", "Monto", "Cargo por mora", "Total a pagar", "Estado", "Cancelado", "Cobro"], rows,
                            "Este estudiante no tiene cargos asignados.", clases))
            + volver("/caja", "Nueva búsqueda"))
    return pagina(req, "Caja", cont)


@requiere_roles(*TODOS)
def cobrar(req):
    did = req.entero("id_detalle_pago") or 0
    fila = obtener_o_404("SELECT Id_estudiante FROM Detalle_pago WHERE Id_detalle_pago=%s", (did,), "cargo")
    eid = fila["Id_estudiante"]
    try:
        with transaccion() as cur:
            # bloqueo de fila: evita que dos cajeros cobren el mismo cargo a la vez
            cur.execute("""SELECT d.Estado, pg.Monto, pg.Cargo_adicional, pg.Fecha_limite, tp.Descripcion AS Tipo
                           FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo
                           WHERE d.Id_detalle_pago=%s FOR UPDATE""", (did,))
            d = cur.fetchone()
            if d["Estado"] == "Pagado":
                raise ErrorValidacion("Este cargo ya fue pagado; no se puede cobrar dos veces.")
            if d["Estado"] == "Anulado":
                raise ErrorValidacion("Este cargo está anulado; reactívelo antes de cobrarlo.")
            ahora = datetime.datetime.now()
            monto = debido = monto_vigente(d["Monto"], d["Cargo_adicional"], d["Fecha_limite"], ahora.date())   # lo calcula el servidor; la mora solo si ya venció
            cur.execute("INSERT INTO Transaccion_pago (Id_detalle_pago, Id_usuario, Monto_abonado, Fecha_pago) VALUES (%s,%s,%s,%s)",
                        (did, req.usuario["id_usuario"], monto, ahora))
            tx = cur.lastrowid
            cur.execute("UPDATE Detalle_pago SET Estado='Pagado', Fecha_cancelacion=%s, Monto_asignado=%s WHERE Id_detalle_pago=%s AND Estado='Pendiente'",
                        (ahora.date(), debido, did))
            if cur.rowcount != 1:
                raise ErrorValidacion("No se pudo actualizar el cargo; la operación fue cancelada.")
            matricula = es_tipo_matricula(d["Tipo"])
            if matricula:   # pagar la matrícula es lo que deja al estudiante como matriculado
                cur.execute("UPDATE Estudiante SET Matriculado=TRUE WHERE Id_estudiante=%s", (eid,))
        req.flash("ok", "Cobro registrado correctamente." + (" El estudiante quedó matriculado." if matricula else ""))
        return redirigir(f"/caja/recibo?id={tx}")
    except ErrorValidacion as ex:
        req.flash("error", " ".join(ex.mensajes))
        return redirigir(f"/caja/estudiante?id={eid}")


@requiere_roles(ADMIN)
def anular(req):
    """Anula (o reactiva) un cargo Pendiente sin borrar el historial. Un cargo Pagado no se puede anular."""
    did = req.entero("id_detalle_pago") or 0
    fila = obtener_o_404("SELECT Id_estudiante FROM Detalle_pago WHERE Id_detalle_pago=%s", (did,), "cargo")
    reactivar = req.p("accion") == "reactivar"
    with transaccion() as cur:
        cur.execute("UPDATE Detalle_pago SET Estado=%s WHERE Id_detalle_pago=%s AND Estado=%s AND Fecha_cancelacion IS NULL",
                    ("Pendiente" if reactivar else "Anulado", did, "Anulado" if reactivar else "Pendiente"))
        n = cur.rowcount
    req.flash("ok" if n else "error", ("Cargo reactivado." if reactivar else "Cargo anulado; ya no cuenta como deuda.") if n
              else "Solo se pueden anular cargos pendientes (los pagados quedan como historial).")
    return redirigir(f"/caja/estudiante?id={fila['Id_estudiante']}")


@requiere_roles(*TODOS)
def recibo(req):
    t = obtener_o_404(
        f"""SELECT t.*, d.Id_estudiante, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago, pg.Fecha_limite, pg.Monto AS monto_base, {nombre_sql('p')} AS estudiante, p.DNI, g.Num_grado, s.Cod_seccion,
                   {nombre_sql('pu')} AS cajero
            FROM Transaccion_pago t JOIN Detalle_pago d ON d.Id_detalle_pago=t.Id_detalle_pago JOIN Pago pg ON pg.Id_pago=d.Id_pago
            JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo JOIN Estudiante es ON es.Id_estudiante=d.Id_estudiante JOIN Persona p ON p.Id_persona=es.Id_persona
            JOIN Grado_seccion gs ON gs.Id_grado_seccion=pg.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            JOIN Usuario u ON u.Id_usuario=t.Id_usuario JOIN Persona pu ON pu.Id_persona=u.Id_persona
            WHERE t.Id_transaccion=%s""", (req.entero() or 0,), "recibo")
    if req.p("formato") == "pdf":
        from modulos.recibo_pdf import recibo_pdf
        return descarga(recibo_pdf(t), f"Recibo REC-{t['Id_transaccion']:06d}.pdf", "application/pdf")
    cuerpo = f"""<div class="recibo">
      <div class="text-center mb-3"><h5 class="mb-0">Centro Educativo Privado «Francisco Morazán»</h5><div class="text-muted small">Choluteca, Honduras</div>
        <h4 class="mt-3">RECIBO DE PAGO</h4><div class="fw-bold">N.º REC-{t['Id_transaccion']:06d}</div></div>
      <table class="table table-sm table-borderless mb-3">
        <tr><th style="width:38%">Fecha y hora</th><td>{fmt_fechahora(t['Fecha_pago'])}</td></tr>
        <tr><th>Estudiante</th><td>{e(t['estudiante'])}</td></tr>
        <tr><th>DNI</th><td>{e(t['DNI'])}</td></tr>
        <tr><th>Grado</th><td>{e(t['Num_grado'])}</td></tr>
        <tr><th>Sección</th><td>{e(t['Cod_seccion'])}</td></tr>
        <tr><th>Concepto</th><td>{e(t['Tipo'])} (vence {fmt_fecha(t['Fecha_limite'])})</td></tr>
        <tr><th>Descripción</th><td>{e(t['Desc_pago'])}</td></tr>
        {"" if t['Monto_abonado'] <= t['monto_base'] else f"<tr><th>Monto del cobro</th><td>{lps(t['monto_base'])}</td></tr><tr><th>Cargo por mora</th><td>{lps(t['Monto_abonado'] - t['monto_base'])}</td></tr>"}
        <tr><th>Atendido por</th><td>{e(t['cajero'])}</td></tr></table>
      <div class="border-top border-bottom py-2 text-center"><span class="text-muted">Monto recibido</span><div class="kpi">{lps(t['Monto_abonado'])}</div></div>
      <div class="text-center small text-muted mt-4">Gracias por su pago · Conserve este comprobante</div></div>
    <div class="text-center mt-3 no-print"><button class="btn btn-primary" onclick="window.print()"><i class="bi bi-printer me-1"></i>Imprimir recibo</button>
      {boton(f"/caja/recibo?id={t['Id_transaccion']}&formato=pdf", "Descargar PDF", "danger", "bi-file-earmark-pdf")}
      {boton(f"/caja/estudiante?id={t['Id_estudiante']}", "Volver a los cargos del estudiante")}
      {boton("/caja", "Nueva búsqueda", "outline-secondary", "bi-search")}</div>"""
    return pagina(req, "Recibo de pago", cuerpo)


@requiere_roles(*TODOS)
def historial(req):
    v = Validador()
    hoy = datetime.date.today()
    desde_txt = req.query.get("desde", (hoy - datetime.timedelta(days=30)).isoformat()).strip()
    hasta_txt = req.query.get("hasta", hoy.isoformat()).strip()
    q = req.p("q")
    desde = v.fecha(desde_txt, "La fecha inicial", permitir_futura=True)
    hasta = v.fecha(hasta_txt, "La fecha final", permitir_futura=True)
    rango_fechas(v, desde, hasta, "la fecha inicial", "La fecha final")
    rows, pie = [], ""
    if not v.errores:
        params = [desde, hasta]
        extra = ""
        if q:
            extra = f"AND (p.DNI LIKE %s OR {nombre_sql('p')} LIKE %s OR {nombre_sql('pu')} LIKE %s)"
            params += [like(q), like(q), like(q)]
        filas = consultar(
            f"""SELECT t.Id_transaccion, t.Fecha_pago, t.Monto_abonado, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago, p.DNI, {nombre_sql('p')} AS estudiante, {nombre_sql('pu')} AS cajero
                FROM Transaccion_pago t JOIN Detalle_pago d ON d.Id_detalle_pago=t.Id_detalle_pago JOIN Pago pg ON pg.Id_pago=d.Id_pago
                JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo JOIN Estudiante es ON es.Id_estudiante=d.Id_estudiante JOIN Persona p ON p.Id_persona=es.Id_persona
                JOIN Usuario u ON u.Id_usuario=t.Id_usuario JOIN Persona pu ON pu.Id_persona=u.Id_persona
                WHERE t.Fecha_pago >= %s AND t.Fecha_pago < DATE_ADD(%s, INTERVAL 1 DAY) {extra}
                ORDER BY t.Fecha_pago DESC LIMIT 5000""", params)
        total = sum((f["Monto_abonado"] for f in filas), Decimal(0))
        rows = [[f'REC-{f["Id_transaccion"]:06d}', fmt_fechahora(f["Fecha_pago"]), e(f["estudiante"]), e(concepto(f["Tipo"], f["Desc_pago"])), e(f["cajero"]), lps(f["Monto_abonado"]),
                 boton(f"/caja/recibo?id={f['Id_transaccion']}", "Recibo", "outline-secondary", extra=" btn-sm")] for f in filas]
        pie = (f'<div class="d-flex justify-content-between align-items-center mb-3 p-2 resumen-hist"><span class="text-muted">{len(filas)} transacción(es) en el período</span>'
               f'<span class="fw-bold">Total: {lps(total)}</span></div>') if filas else ""
    form = form_filtros(f'<div class="col-md-2"><label class="form-label small">Desde</label><input type="date" class="form-control" name="desde" value="{e(desde_txt)}" required></div>'
                        f'<div class="col-md-2"><label class="form-label small">Hasta</label><input type="date" class="form-control" name="hasta" value="{e(hasta_txt)}" required></div>'
                        f'<div class="col-md-4"><label class="form-label small">Estudiante, DNI o cajero</label><input class="form-control" type="search" name="q" value="{e(q)}"></div>',
                        limpiar=False)
    return pagina(req, "Historial de caja", tarjeta("Historial de transacciones", form + resultados(errores_html(v.errores) + pie + tabla(
        ["Recibo", "Fecha y hora", "Estudiante", "Concepto", "Cajero", "Monto", ""], rows, "No hay transacciones en el período seleccionado."))))


RUTAS = [
    ("GET", "/caja", buscar), ("GET", "/caja/estudiante", estudiante), ("POST", "/caja/cobrar", cobrar),
    ("POST", "/caja/anular", anular), ("GET", "/caja/recibo", recibo), ("GET", "/caja/historial", historial),
]
