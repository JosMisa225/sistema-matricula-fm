"""Estudiantes (matrícula) y vínculos Tutor_estudiante.

Los datos personales (nombre, DNI, sexo, teléfonos...) viven en Persona y se obtienen con JOIN.
"""
import datetime

from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN, TODOS
from modulos.base import ErrorValidacion, redirigir
from modulos.comun import (NOTA_MINIMA, PARENTESCOS, aula_sugerida, es_tipo_matricula, monto_vigente as _mv, registrar_cobro, anio_escolar, asignar_cargos_estudiante, aula_de, combo_parentesco, combos_aula, combos_filtro, contar, monto_vigente,
                           nombre_sql, obtener_o_404, resolver_aula, selector_tutor, where_aula)
from modulos.personas import (actualizar_persona, bloque_persona, borrar_persona_si_huerfana, campos_persona,
                              leer_persona, persistir_persona, resolver_persona, tarjeta_telefonos, valores_persona)
from modulos.util import Validador, like
from views.layout import (badge_estado, boton, campo_busqueda, csrf, e, errores_html, fmt_fecha, form_eliminar, form_filtros, hoy_iso,
                          lps, opciones, pagina, resultados, tabla, tarjeta, volver)


@requiere_roles(*TODOS)
def listar(req):
    q, estado = req.p("q"), req.p("estado")
    where, params = [], []
    if q:
        where.append(f"(p.DNI LIKE %s OR {nombre_sql('p')} LIKE %s)")
        params += [like(q), like(q)]
    where_aula(req, where, params)
    if estado in ("1", "0"):
        where.append("ma.Matriculado=%s"); params.append(int(estado))
    filas = consultar(
        f"""SELECT e.Id_estudiante, ma.Matriculado, p.DNI, {nombre_sql('p')} AS nombre, p.Sexo,
                   g.Num_grado, s.Cod_seccion, GROUP_CONCAT(DISTINCT t.Num_telefono ORDER BY t.Id_telefono SEPARATOR ', ') AS tels,
                   (SELECT COUNT(*) FROM Tutor_estudiante te WHERE te.Id_estudiante=e.Id_estudiante) AS tutores,
                   (SELECT COUNT(*) FROM Detalle_pago d WHERE d.Id_estudiante=e.Id_estudiante AND d.Estado='Pendiente') AS pendientes
            FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona
            JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante JOIN Grado_seccion gs ON gs.Id_grado_seccion=ma.Id_grado_seccion
            JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            LEFT JOIN Telefono t ON t.Id_persona=p.Id_persona
            {'WHERE ' + ' AND '.join(where) if where else ''}
            GROUP BY e.Id_estudiante, ma.Matriculado, p.DNI, p.Primer_nombre, p.Segundo_nombre, p.Primer_apellido, p.Segundo_apellido,
                     p.Sexo, g.Id_grado, g.Num_grado, s.Cod_seccion
            ORDER BY g.Id_grado, s.Cod_seccion, p.Primer_apellido, p.Primer_nombre LIMIT 2000""", params)
    rows = []
    for f in filas:
        est = '<span class="badge bg-success">Matriculado</span>' if f["Matriculado"] else '<span class="badge bg-secondary">Registrado</span>'
        acc = boton(f"/estudiantes/ver?id={f['Id_estudiante']}", "Ver", "outline-primary", extra=" btn-sm") + " "
        acc += boton(f"/caja/estudiante?id={f['Id_estudiante']}", "Caja", "outline-success", extra=" btn-sm")
        if req.es_admin:
            acc += " " + boton(f"/estudiantes/editar?id={f['Id_estudiante']}", "Editar", "outline-secondary", extra=" btn-sm")
        rows.append([e(f["DNI"]), e(f["nombre"]), e(f["Sexo"]), e(f["tels"] or "—"), e(f["Num_grado"]), e(f["Cod_seccion"]), est, e(f["tutores"]),
                     (f'<span class="badge bg-warning">{f["pendientes"]}</span>' if f["pendientes"] else "0"), acc])
    filtro = form_filtros(campo_busqueda(q, "DNI o nombre...") + combos_filtro(req.p("grado"), req.p("seccion"), "col-md-2")
                          + f'<div class="col-md-2"><select class="form-select" name="estado" aria-label="Estado">'
                            f'{opciones([("1", "Matriculados"), ("0", "Sin matrícula")], estado, "Todos los estados")}</select></div>')
    nuevo = boton("/estudiantes/nuevo", "Registrar estudiante", "primary", "bi-plus-lg") if req.es_admin else ""
    cuerpo = resultados(tabla(["DNI", "Nombre", "Sexo", "Teléfono", "Grado", "Sección", "Estado", "Tutores", "Cobros pend.", ""], rows,
                              "No se encontraron estudiantes."))
    return pagina(req, "Estudiantes", tarjeta("Estudiantes", filtro + cuerpo, nuevo))


@requiere_roles(*TODOS)
def ver(req):
    eid = req.entero() or 0
    est = obtener_o_404(
        f"""SELECT e.*, p.Id_persona, p.DNI, {nombre_sql('p')} AS nombre, p.Sexo, p.Fecha_nacimiento, p.Direccion,
                   g.Num_grado, s.Cod_seccion, ma.Anio, ma.Estado AS Estado_matricula, ma.Resultado, ma.Matriculado
            FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona
            JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante JOIN Grado_seccion gs ON gs.Id_grado_seccion=ma.Id_grado_seccion
            JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            WHERE e.Id_estudiante=%s""", (eid,), "estudiante")
    estado = ('<span class="badge bg-success">Matriculado</span>' if est["Matriculado"] else
              '<span class="badge bg-secondary">Registrado, sin matrícula</span> <span class="text-muted small">' +
              (("Egresó: completó el último grado." if est["Resultado"] == "Egresado" else
                f"El año {est['Anio']} ya finalizó (resultado: {est['Resultado'].lower()}): use «Matricular y cobrar» para el nuevo año.") if est["Estado_matricula"] == "Finalizada"
               else "Se matricula al pagar la matrícula: use «Matricular y cobrar».") + '</span>')
    acciones = ""
    if est["Estado_matricula"] != "Activa" and est["Resultado"] != "Egresado":
        acciones += boton(f"/estudiantes/matricular?id={eid}", "Matricular y cobrar", "success", "bi-journal-plus", " btn-sm") + " "
    if req.es_admin:
        acciones += (boton(f"/estudiantes/editar?id={eid}", "Editar", "outline-primary", "bi-pencil", " btn-sm") + " " +
                     form_eliminar(req, "/estudiantes/eliminar", {"id": eid}, "¿Eliminar este expediente de estudiante? Se quitarán sus vínculos con tutores."))
    datos = f"""<dl class="row mb-0"><dt class="col-sm-3">Nombre</dt><dd class="col-sm-9">{e(est['nombre'])}</dd>
      <dt class="col-sm-3">DNI</dt><dd class="col-sm-9">{e(est['DNI'])}</dd>
      <dt class="col-sm-3">Sexo</dt><dd class="col-sm-9">{e(est['Sexo'])}</dd>
      <dt class="col-sm-3">Nacimiento</dt><dd class="col-sm-9">{fmt_fecha(est['Fecha_nacimiento'])}</dd>
      <dt class="col-sm-3">Dirección</dt><dd class="col-sm-9">{e(est['Direccion'])}</dd>
      <dt class="col-sm-3">Año de la matrícula</dt><dd class="col-sm-9">{e(est['Anio'])}</dd>
      <dt class="col-sm-3">Grado</dt><dd class="col-sm-9">{e(est['Num_grado'])}</dd>
      <dt class="col-sm-3">Sección</dt><dd class="col-sm-9">{e(est['Cod_seccion'])}</dd>
      <dt class="col-sm-3">Fecha de ingreso</dt><dd class="col-sm-9">{fmt_fecha(est['Fecha_ingreso'])}</dd>
      <dt class="col-sm-3">Estado</dt><dd class="col-sm-9">{estado}</dd></dl>"""
    tutores = consultar(
        f"""SELECT t.Id_tutor, te.Parentesco, {nombre_sql('p')} AS nombre, p.DNI, t.Direccion_trabajo,
                   GROUP_CONCAT(DISTINCT tel.Num_telefono ORDER BY tel.Id_telefono SEPARATOR ', ') AS tels
            FROM Tutor_estudiante te JOIN Tutor t ON t.Id_tutor=te.Id_tutor JOIN Persona p ON p.Id_persona=t.Id_persona
            LEFT JOIN Telefono tel ON tel.Id_persona=p.Id_persona
            WHERE te.Id_estudiante=%s
            GROUP BY t.Id_tutor, te.Parentesco, p.Primer_nombre, p.Segundo_nombre, p.Primer_apellido, p.Segundo_apellido, p.DNI, t.Direccion_trabajo
            ORDER BY p.Primer_apellido""", (eid,))
    filas_t = []
    for t in tutores:
        acc = ""
        if req.es_admin and len(tutores) == 1:
            acc = '<span class="text-muted small">Único tutor</span>'
        elif req.es_admin:
            acc = form_eliminar(req, "/vinculos/quitar", {"id_tutor": t["Id_tutor"], "id_estudiante": eid, "volver": "estudiante"}, "¿Desvincular a este tutor?", "Desvincular")
        filas_t.append([e(t["nombre"]), e(t["Parentesco"]), e(t["DNI"]), e(t["tels"] or "—"), e(t["Direccion_trabajo"] or "—"), acc])
    hist = consultar(
        """SELECT m.Anio, m.Fecha_matricula, m.Estado, m.Resultado, m.Promedio, g.Num_grado, s.Cod_seccion FROM Matricula m
           JOIN Grado_seccion gs ON gs.Id_grado_seccion=m.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
           WHERE m.Id_estudiante=%s ORDER BY m.Anio DESC""", (eid,))
    filas_m = [[e(h["Anio"]), e(h["Num_grado"]), e(h["Cod_seccion"]), fmt_fecha(h["Fecha_matricula"]),
                e(h["Resultado"]), "—" if h["Promedio"] is None else e(h["Promedio"]),
                {"Activa": '<span class="badge bg-success">Activa</span>', "Pendiente": '<span class="badge bg-warning text-dark">Pendiente de pago</span>'}.get(h["Estado"], '<span class="badge bg-secondary">Finalizada</span>')]
               for h in hist]
    vincular = ""
    if req.es_admin:
        vincular = (f'<form method="post" action="/vinculos/agregar" class="mt-3" autocomplete="off">{csrf(req)}<input type="hidden" name="id_estudiante" value="{eid}">'
                    f'<input type="hidden" name="volver" value="estudiante"><div class="fw-semibold mb-2">Agregar otro tutor</div>'
                    f'<div class="row g-2 align-items-start"><div class="col-lg-6">{selector_tutor(None, eid)}</div>'
                    f'<div class="col-lg-3"><select class="form-select" name="parentesco" required aria-label="Parentesco">{combo_parentesco()}</select></div>'
                    '<div class="col-auto"><button class="btn btn-primary st-btn" disabled><i class="bi bi-person-plus me-1"></i>Vincular</button> '
                    + boton("/tutores/nuevo", "Registrar tutor nuevo", "outline-secondary", "bi-plus-lg") + '</div></div></form>')
    cont = (tarjeta("Expediente del estudiante", datos, acciones)
            + tarjeta_telefonos(req, est["Id_persona"], f"/estudiantes/ver?id={eid}")
            + tarjeta("Tutores / encargados", tabla(["Nombre", "Parentesco", "DNI", "Teléfonos", "Trabajo", ""], filas_t, "Sin tutores vinculados.") + vincular)
            + tarjeta("Historial de matrículas", tabla(["Año", "Grado", "Sección", "Fecha de matrícula", "Resultado", "Promedio", "Estado"], filas_m, "Sin matrículas."))
            + _tarjeta_notas(eid)
            + volver("/estudiantes", "Volver a estudiantes"))
    return pagina(req, "Estudiante", cont)


def _tarjeta_notas(eid):
    """Calificaciones por año y asignaturas retrasadas del estudiante (solo si hay datos)."""
    notas = consultar("""SELECT m.Anio, a.Nombre, c.Nota FROM Calificacion c JOIN Matricula m ON m.Id_matricula=c.Id_matricula JOIN Asignatura a ON a.Id_asignatura=c.Id_asignatura
                         WHERE m.Id_estudiante=%s ORDER BY m.Anio DESC, a.Nombre""", (eid,))
    retr = consultar("""SELECT r.Anio_origen, r.Estado, r.Nota_recuperacion, a.Nombre FROM Asignatura_retrasada r JOIN Asignatura a ON a.Id_asignatura=r.Id_asignatura
                        WHERE r.Id_estudiante=%s ORDER BY r.Estado, r.Anio_origen""", (eid,))
    if not notas and not retr:
        return ""
    filas_n = [[e(n["Anio"]), e(n["Nombre"]), e(n["Nota"]), '<span class="badge bg-success">Aprobada</span>' if n["Nota"] >= NOTA_MINIMA else '<span class="badge bg-danger">Reprobada</span>'] for n in notas]
    filas_r = [[e(r["Nombre"]), e(r["Anio_origen"]), "—" if r["Nota_recuperacion"] is None else e(r["Nota_recuperacion"]),
                '<span class="badge bg-warning text-dark">Pendiente</span>' if r["Estado"] == "Pendiente" else '<span class="badge bg-success">Aprobada</span>'] for r in retr]
    cont = tabla(["Año", "Asignatura", "Nota", "Condición"], filas_n, "Sin calificaciones.")
    if retr:
        cont += '<div class="fw-semibold mt-4 mb-2">Asignaturas retrasadas</div>' + tabla(["Asignatura", "Año origen", "Recuperación", "Estado"], filas_r)
    return tarjeta("Calificaciones", cont)


def _form_nuevo(req, val, errores=None):
    cont = tarjeta("Registrar estudiante", f"""{errores_html(errores)}<form method="post" action="/estudiantes/nuevo">{csrf(req)}
        {bloque_persona(val, True, False)}
        <hr><div class="row g-3">{combos_aula(val.get('id_grado', ''), val.get('id_seccion', ''))}
        <div class="col-md-4"><label class="form-label">Fecha de ingreso *</label><input type="date" class="form-control" name="fecha_ingreso" required max="{hoy_iso()}"
           value="{e(val.get('fecha_ingreso') or hoy_iso())}"><div class="form-text">Define desde qué mes se le cobran las mensualidades (ingreso tardío o traslado).</div></div></div>
        <hr><div class="mb-1 fw-semibold">Tutor / encargado *</div>
        <p class="text-muted small">Primero busque al tutor por nombre o DNI; si aún no está registrado, <a href="/tutores/nuevo">regístrelo primero</a>.
        Todo estudiante debe tener al menos un tutor. Se crea su <strong>matrícula del año {anio_escolar()}</strong> como pendiente y pasará a <strong>matriculado</strong> cuando pague la matrícula en caja.</p>
        <div class="row g-2"><div class="col-lg-7">{selector_tutor(val.get('id_tutor'), 0)}</div>
        <div class="col-lg-3"><label class="form-label small mb-1">Parentesco *</label><select class="form-select" name="parentesco" required>{combo_parentesco(val.get('parentesco'))}</select></div></div>
        <div class="mt-4"><button class="btn btn-primary">Guardar</button> {boton("/estudiantes", "Cancelar")}</div></form>""")
    return pagina(req, "Registrar estudiante", cont)


@requiere_roles(ADMIN)
def nuevo(req):
    if req.metodo == "GET":
        return _form_nuevo(req, {})
    try:
        v = Validador()
        r = resolver_persona(req, v, "estudiante", "Estudiante", tel_obligatorio=False)
        aula = resolver_aula(v, req)
        tid = v.id(req.p("id_tutor"), "un tutor (todo estudiante debe tener al menos uno)")
        if tid and not contar("SELECT COUNT(*) FROM Tutor WHERE Id_tutor=%s", (tid,)):
            v.error("El tutor seleccionado no existe.")
        ingreso = v.fecha(req.p("fecha_ingreso"), "La fecha de ingreso")
        parentesco = v.opcion(req.p("parentesco"), "el parentesco del tutor", PARENTESCOS)
        v.lanzar()
        with transaccion() as cur:      # todo o nada: persona, estudiante, tutor y cargos del aula
            pid = persistir_persona(cur, r)
            cur.execute("INSERT INTO Estudiante (Id_persona, Fecha_ingreso) VALUES (%s,%s)", (pid, ingreso))
            eid = cur.lastrowid
            cur.execute("INSERT INTO Matricula (Id_estudiante, Id_grado_seccion, Anio, Fecha_matricula, Estado) VALUES (%s,%s,%s,%s,'Pendiente')",
                        (eid, aula, anio_escolar(), ingreso))
            cur.execute("INSERT INTO Tutor_estudiante (Id_tutor, Id_estudiante, Parentesco) VALUES (%s,%s,%s)", (tid, eid, parentesco))
            ncargos = asignar_cargos_estudiante(cur, eid, aula, ingreso)
        req.flash("ok", f"Estudiante registrado con su tutor. Se le asignaron {ncargos} cobro(s) vigente(s) de su aula; quedará matriculado al pagar la matrícula.")
        return redirigir(f"/estudiantes/ver?id={eid}")
    except ErrorValidacion as ex:
        return _form_nuevo(req, req.form, ex.mensajes)


@requiere_roles(ADMIN)
def editar(req):
    eid = req.entero() or 0
    est = obtener_o_404("""SELECT e.*, p.*, ma.Id_matricula, ma.Id_grado_seccion, ma.Anio
                           FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante
                           WHERE e.Id_estudiante=%s""", (eid,), "estudiante")
    pid = est["Id_persona"]
    abierta = est["Anio"] >= anio_escolar()      # solo se corrige el aula de la matrícula del año en curso; la de años anteriores es historial

    def form(val, errores=None):
        cont = tarjeta("Editar estudiante", f"""{errores_html(errores)}<form method="post" action="/estudiantes/editar">{csrf(req)}
            <input type="hidden" name="id" value="{eid}">{campos_persona(val, False)}
            <hr>{('<div class="row g-3">' + combos_aula(val.get('id_grado', ''), val.get('id_seccion', '')) + '</div>') if abierta else
                  '<p class="text-muted">Su matrícula de ' + str(est['Anio']) + ' ya finalizó. Para cambiarlo de grado use <strong>Matricular</strong> en su expediente.</p>'}
            <p class="form-text mt-3">Si corrige el aula de la matrícula del año, se le asignan los cobros vigentes de la nueva aula (sin duplicar). Los teléfonos se administran en la ficha del estudiante.</p>
            <button class="btn btn-primary">Guardar</button> {boton(f"/estudiantes/ver?id={eid}", "Cancelar")}</form>""")
        return pagina(req, "Editar estudiante", cont)
    if req.metodo == "GET":
        g, s = aula_de(est["Id_grado_seccion"])
        return form(dict(valores_persona(est), id_grado=g, id_seccion=s))
    try:
        v = Validador()
        d = leer_persona(req, v, "estudiante", excluir_id=pid)
        aula = resolver_aula(v, req) if abierta else est["Id_grado_seccion"]
        v.lanzar()
        with transaccion() as cur:
            actualizar_persona(cur, pid, d)
            nuevos = 0
            if abierta and aula != est["Id_grado_seccion"]:
                cur.execute("UPDATE Matricula SET Id_grado_seccion=%s WHERE Id_matricula=%s", (aula, est["Id_matricula"]))
                nuevos = asignar_cargos_estudiante(cur, eid, aula, datetime.date.today())
        req.flash("ok", "Estudiante actualizado." + (f" Se asignaron {nuevos} cobro(s) de la nueva aula." if nuevos else ""))
        return redirigir(f"/estudiantes/ver?id={eid}")
    except ErrorValidacion as ex:
        return form(req.form, ex.mensajes)


@requiere_roles(ADMIN)
def eliminar(req):
    eid = req.entero() or 0
    est = obtener_o_404("SELECT Id_persona FROM Estudiante WHERE Id_estudiante=%s", (eid,), "estudiante")
    n = contar("SELECT COUNT(*) FROM Detalle_pago WHERE Id_estudiante=%s", (eid,))
    if n:
        req.flash("error", f"No se puede eliminar: el estudiante tiene {n} cargo(s) de cobro asociados. Sus cargos quedan como historial; si no debe cobrarse, anúlelos en Caja.")
        return redirigir(f"/estudiantes/ver?id={eid}")
    with transaccion() as cur:
        cur.execute("DELETE FROM Tutor_estudiante WHERE Id_estudiante=%s", (eid,))
        cur.execute("DELETE FROM Calificacion WHERE Id_matricula IN (SELECT Id_matricula FROM Matricula WHERE Id_estudiante=%s)", (eid,))
        cur.execute("DELETE FROM Asignatura_retrasada WHERE Id_estudiante=%s", (eid,))
        cur.execute("DELETE FROM Matricula WHERE Id_estudiante=%s", (eid,))
        cur.execute("DELETE FROM Estudiante WHERE Id_estudiante=%s", (eid,))
        borrar_persona_si_huerfana(cur, est["Id_persona"])
    req.flash("ok", "Estudiante eliminado.")
    return redirigir("/estudiantes")


def _cargo_matricula(cur, eid, aula):
    """Cargo de matrícula pendiente del estudiante en el aula (el de vencimiento más reciente), o None."""
    cur.execute("""SELECT d.Id_detalle_pago, tp.Descripcion AS Tipo, pg.Monto, pg.Cargo_adicional, pg.Fecha_limite FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago
                   JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo WHERE d.Id_estudiante=%s AND d.Estado='Pendiente' AND pg.Id_grado_seccion=%s ORDER BY pg.Fecha_limite DESC""", (eid, aula))
    return next((r for r in cur.fetchall() if es_tipo_matricula(r["Tipo"])), None)


@requiere_roles(*TODOS)
def matricular(req):
    """Matricula al estudiante en el año escolar en curso y cobra la matrícula en efectivo (genera el recibo) sin pasar por Caja.
    Si su última matrícula ya finalizó se crea una nueva (grado sugerido según su resultado); si está pendiente, solo se cobra."""
    eid = req.entero() or 0
    est = obtener_o_404("""SELECT e.Id_estudiante, {nom} AS nombre, ma.Anio, ma.Estado, ma.Resultado, ma.Id_grado_seccion FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona
                           JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante WHERE e.Id_estudiante=%s""".format(nom=nombre_sql('p')), (eid,), "estudiante")
    anio = anio_escolar()
    if est["Estado"] == "Activa":
        req.flash("error", f"{est['nombre']} ya está matriculado en el año {est['Anio']}.")
        return redirigir(f"/estudiantes/ver?id={eid}")
    if est["Resultado"] == "Egresado":
        req.flash("error", f"{est['nombre']} ya egresó; no hay un grado siguiente.")
        return redirigir(f"/estudiantes/ver?id={eid}")
    nueva = est["Estado"] == "Finalizada"

    def form(val, errores=None):
        cargo = None if nueva else consultar("""SELECT tp.Descripcion AS Tipo, pg.Monto, pg.Cargo_adicional, pg.Fecha_limite FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago
                   JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo WHERE d.Id_estudiante=%s AND d.Estado='Pendiente' AND pg.Id_grado_seccion=%s""", (eid, est["Id_grado_seccion"]))
        monto = next((_mv(c["Monto"], c["Cargo_adicional"], c["Fecha_limite"]) for c in (cargo or []) if es_tipo_matricula(c["Tipo"])), None)
        if nueva:
            texto = (f'<div class="row g-3">{combos_aula(val.get("id_grado", ""), val.get("id_seccion", ""))}</div>'
                     f'<p class="form-text mt-3">Grado sugerido según su resultado del año {est["Anio"]}: <strong>{e(est["Resultado"].lower())}</strong>. Puede cambiarlo. '
                     'Se crea la matrícula nueva y se cobra la matrícula del aula elegida en efectivo; la matrícula anterior queda en su historial.</p>')
        else:
            texto = (f'<p>Se cobrará la matrícula del año {anio}' + (f' por <strong>{lps(monto)}</strong>' if monto is not None else '') + ' en efectivo y se generará el recibo.</p>')
        cont = tarjeta(f"Matricular para el año {anio}", f"""{errores_html(errores)}<form method="post" action="/estudiantes/matricular">{csrf(req)}
            <input type="hidden" name="id" value="{eid}"><p class="mb-3"><strong>{e(est['nombre'])}</strong></p>{texto}
            <button class="btn btn-success" name="accion" value="cobrar" onclick="return confirm('¿Matricular y registrar el cobro de la matrícula en efectivo?');"><i class="bi bi-cash-coin me-1"></i>Matricular y cobrar</button>
            {'<button class="btn btn-outline-primary" name="accion" value="solo">Solo crear la matrícula (pagar después en Caja)</button>' if nueva else ''}
            {boton(f"/estudiantes/ver?id={eid}", "Cancelar")}</form>""")
        return pagina(req, "Matricular estudiante", cont)
    if req.metodo == "GET":
        g, sec = aula_sugerida(est["Id_grado_seccion"], est["Resultado"]) if nueva else ("", "")
        return form({"id_grado": g, "id_seccion": sec})
    try:
        v = Validador()
        aula = resolver_aula(v, req) if nueva else est["Id_grado_seccion"]
        v.lanzar()
        cobrar = req.p("accion") != "solo"
        with transaccion() as cur:
            if nueva:
                cur.execute("INSERT INTO Matricula (Id_estudiante, Id_grado_seccion, Anio, Fecha_matricula, Estado) VALUES (%s,%s,%s,CURDATE(),'Pendiente')", (eid, aula, anio))
                asignar_cargos_estudiante(cur, eid, aula, datetime.date.today())
            if not cobrar:
                tx = None
            else:
                cargo = _cargo_matricula(cur, eid, aula)
                if not cargo:
                    raise ErrorValidacion("No hay un cobro de matrícula pendiente para esa aula. Programe el cobro de matrícula en «Programación de cobros» e inténtelo de nuevo.")
                tx, _ = registrar_cobro(cur, cargo["Id_detalle_pago"], req.usuario["id_usuario"])
        if tx is None:
            req.flash("ok", f"Matrícula {anio} creada (pendiente de pago).")
            return redirigir(f"/estudiantes/ver?id={eid}")
        req.flash("ok", f"Matrícula {anio} cobrada en efectivo: el estudiante quedó matriculado.")
        return redirigir(f"/caja/recibo?id={tx}")
    except ErrorValidacion as ex:
        return form(req.form, ex.mensajes)


def _volver(req, tid, eid):
    return redirigir(f"/tutores/ver?id={tid}" if req.p("volver") == "tutor" else f"/estudiantes/ver?id={eid}")


@requiere_roles(ADMIN)
def vinculo_agregar(req):
    v = Validador()
    tid, eid = v.id(req.p("id_tutor"), "un tutor"), v.id(req.p("id_estudiante"), "un estudiante")
    parentesco = v.opcion(req.p("parentesco"), "el parentesco", PARENTESCOS)
    try:
        if tid and eid:
            if not contar("SELECT COUNT(*) FROM Tutor WHERE Id_tutor=%s", (tid,)) or not contar("SELECT COUNT(*) FROM Estudiante WHERE Id_estudiante=%s", (eid,)):
                v.error("El tutor o el estudiante no existe.")
            elif contar("SELECT COUNT(*) FROM Tutor_estudiante WHERE Id_tutor=%s AND Id_estudiante=%s", (tid, eid)):
                v.error("Ese tutor ya está vinculado a ese estudiante.")
        v.lanzar()
        with transaccion() as cur:
            cur.execute("INSERT INTO Tutor_estudiante (Id_tutor, Id_estudiante, Parentesco) VALUES (%s,%s,%s)", (tid, eid, parentesco))
        req.flash("ok", "Vínculo registrado.")
    except ErrorValidacion as ex:
        req.flash("error", " ".join(ex.mensajes))
    return _volver(req, tid or 0, eid or 0)


@requiere_roles(ADMIN)
def vinculo_quitar(req):
    tid, eid = req.entero("id_tutor") or 0, req.entero("id_estudiante") or 0
    if contar("SELECT COUNT(*) FROM Tutor_estudiante WHERE Id_estudiante=%s", (eid,)) <= 1:
        req.flash("error", "No se puede desvincular: todo estudiante debe tener al menos un tutor. Agregue otro antes de quitar a este.")
        return _volver(req, tid, eid)
    with transaccion() as cur:
        cur.execute("DELETE FROM Tutor_estudiante WHERE Id_tutor=%s AND Id_estudiante=%s", (tid, eid))
    req.flash("ok", "Vínculo eliminado.")
    return _volver(req, tid, eid)


RUTAS = [
    ("GET", "/estudiantes", listar), ("GET", "/estudiantes/ver", ver),
    ("GET", "/estudiantes/nuevo", nuevo), ("POST", "/estudiantes/nuevo", nuevo),
    ("GET", "/estudiantes/editar", editar), ("POST", "/estudiantes/editar", editar),
    ("GET", "/estudiantes/matricular", matricular), ("POST", "/estudiantes/matricular", matricular),
    ("POST", "/estudiantes/eliminar", eliminar),
    ("POST", "/vinculos/agregar", vinculo_agregar), ("POST", "/vinculos/quitar", vinculo_quitar),
]
