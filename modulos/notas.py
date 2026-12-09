"""Calificaciones: nota final por asignatura de cada matrícula activa, y recuperación de asignaturas retrasadas (solo Administrador)."""
from decimal import Decimal, InvalidOperation

from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import ErrorValidacion, redirigir
from modulos.comun import NOTA_MINIMA, combos_filtro, contar, nombre_sql, obtener_o_404, where_aula
from views.layout import csrf, e, errores_html, form_filtros, pagina, tabla, tarjeta


def _nota(valor, etiqueta="La nota"):
    try:
        n = Decimal(valor.replace(",", "."))
    except InvalidOperation:
        raise ErrorValidacion(f"{etiqueta} debe ser un número entre 0 y 100.")
    if not (Decimal(0) <= n <= Decimal(100)):
        raise ErrorValidacion(f"{etiqueta} debe estar entre 0 y 100.")
    return n.quantize(Decimal("0.01"))


@requiere_roles(ADMIN)
def pagina_notas(req):
    g, s = req.p("grado"), req.p("seccion")
    filtro = form_filtros(combos_filtro(g, s, "col-md-4", "Seleccione el grado", "Seleccione la sección"), False)
    if not (g.isdigit() and s.isdigit()):
        return pagina(req, "Calificaciones", tarjeta("Calificaciones", filtro + '<p class="text-muted mb-0">Elija un grado y una sección para capturar las notas finales de sus estudiantes matriculados.</p>'))
    aula = consultar("SELECT gs.Id_grado_seccion, g.Num_grado, s.Cod_seccion FROM Grado_seccion gs JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion WHERE gs.Id_grado=%s AND gs.Id_seccion=%s", (int(g), int(s)))
    if not aula:
        return pagina(req, "Calificaciones", tarjeta("Calificaciones", filtro + '<p class="text-danger mb-0">Esa sección no está habilitada para el grado elegido.</p>'))
    aula = aula[0]
    asigs = consultar("SELECT a.Id_asignatura, a.Nombre FROM Grado_asignatura ga JOIN Asignatura a ON a.Id_asignatura=ga.Id_asignatura WHERE ga.Id_grado=%s ORDER BY a.Nombre", (int(g),))
    alumnos = consultar(f"""SELECT m.Id_matricula, e.Id_estudiante, p.DNI, {nombre_sql('p')} AS nombre FROM Matricula m JOIN Estudiante e ON e.Id_estudiante=m.Id_estudiante
                            JOIN Persona p ON p.Id_persona=e.Id_persona WHERE m.Estado='Activa' AND m.Id_grado_seccion=%s ORDER BY p.Primer_apellido, p.Primer_nombre""", (aula["Id_grado_seccion"],))
    notas = {(n["Id_matricula"], n["Id_asignatura"]): n["Nota"] for n in consultar(
        "SELECT c.Id_matricula, c.Id_asignatura, c.Nota FROM Calificacion c JOIN Matricula m ON m.Id_matricula=c.Id_matricula WHERE m.Id_grado_seccion=%s AND m.Estado='Activa'", (aula["Id_grado_seccion"],))}
    if not asigs:
        return pagina(req, "Calificaciones", tarjeta("Calificaciones", filtro + '<p class="text-warning mb-0">Este grado no tiene asignaturas configuradas.</p>'))
    if not alumnos:
        return pagina(req, "Calificaciones", tarjeta("Calificaciones", filtro + f'<p class="text-muted mb-0">No hay estudiantes con matrícula activa en {e(aula["Num_grado"])} · {e(aula["Cod_seccion"])}. Se activan al pagar la matrícula.</p>'))
    filas = []
    for a in alumnos:
        celdas, suma, n, rep = [], Decimal(0), 0, 0
        for asg in asigs:
            v = notas.get((a["Id_matricula"], asg["Id_asignatura"]))
            if v is not None:
                suma += v; n += 1; rep += v < NOTA_MINIMA
            cls = " is-invalid" if v is not None and v < NOTA_MINIMA else ""
            celdas.append(f'<input type="number" min="0" max="100" step="0.01" class="form-control form-control-sm{cls}" style="min-width:78px" '
                          f'name="n_{a["Id_matricula"]}_{asg["Id_asignatura"]}" value="{"" if v is None else v}" aria-label="{e(asg["Nombre"])}">')
        prom = f"{(suma / n):.2f}" if n else "—"
        estado = ('<span class="text-muted small">Sin notas</span>' if not n else
                  f'<span class="badge bg-{"success" if (suma / n) >= NOTA_MINIMA and not rep else "warning text-dark" if (suma / n) >= NOTA_MINIMA else "danger"}">{rep} reprobada(s)</span>')
        filas.append([f'<a href="/estudiantes/ver?id={a["Id_estudiante"]}">{e(a["nombre"])}</a><div class="small text-muted">{e(a["DNI"])}</div>'] + celdas + [prom, estado])
    form = (f'<form method="post" action="/notas/guardar">{csrf(req)}<input type="hidden" name="grado" value="{g}"><input type="hidden" name="seccion" value="{s}">'
            + tabla(["Estudiante"] + [e(x["Nombre"]) for x in asigs] + ["Promedio", "Estado"], filas)
            + f'<p class="form-text mt-2">Nota final de 0 a 100; {NOTA_MINIMA} o más aprueba. Las notas en rojo están reprobadas. Un campo vacío significa «sin nota».</p>'
            '<button class="btn btn-primary"><i class="bi bi-check2-square me-1"></i>Guardar calificaciones</button></form>')
    return pagina(req, "Calificaciones", tarjeta(f"Calificaciones · {aula['Num_grado']} · {aula['Cod_seccion']}", filtro + form))


@requiere_roles(ADMIN)
def guardar_notas(req):
    g, s = req.p("grado"), req.p("seccion")
    volver = redirigir(f"/notas?grado={g}&seccion={s}")
    validas = {(r["Id_matricula"], r["Id_asignatura"]) for r in consultar(
        """SELECT m.Id_matricula, ga.Id_asignatura FROM Matricula m JOIN Grado_seccion gs ON gs.Id_grado_seccion=m.Id_grado_seccion
           JOIN Grado_asignatura ga ON ga.Id_grado=gs.Id_grado WHERE m.Estado='Activa' AND gs.Id_grado=%s AND gs.Id_seccion=%s""", (int(g or 0), int(s or 0)))}
    cambios, borrar = [], []
    for k, v in req.form.items():
        if not k.startswith("n_"):
            continue
        try:
            _, mid, aid = k.split("_"); par = (int(mid), int(aid))
        except ValueError:
            continue
        if par not in validas:
            continue
        v = v.strip()
        (borrar if v == "" else cambios).append((par, v))
    try:
        cambios = [(par, _nota(v, "Cada nota")) for par, v in cambios]
    except ErrorValidacion as ex:
        req.flash("error", " ".join(ex.mensajes))
        return volver
    with transaccion() as cur:
        for (mid, aid), n in cambios:
            cur.execute("INSERT INTO Calificacion (Id_matricula, Id_asignatura, Nota) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE Nota=VALUES(Nota)", (mid, aid, n))
        for (mid, aid), _ in borrar:
            cur.execute("DELETE FROM Calificacion WHERE Id_matricula=%s AND Id_asignatura=%s", (mid, aid))
    req.flash("ok", f"Calificaciones guardadas ({len(cambios)} nota(s)).")
    return volver


@requiere_roles(ADMIN)
def pagina_retrasadas(req):
    filas = consultar(f"""SELECT r.Id_retrasada, r.Anio_origen, r.Estado, r.Nota_recuperacion, a.Nombre AS asignatura, e.Id_estudiante, p.DNI, {nombre_sql('p')} AS nombre,
                                 g.Num_grado, s.Cod_seccion
                          FROM Asignatura_retrasada r JOIN Asignatura a ON a.Id_asignatura=r.Id_asignatura JOIN Estudiante e ON e.Id_estudiante=r.Id_estudiante
                          JOIN Persona p ON p.Id_persona=e.Id_persona JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante
                          JOIN Grado_seccion gs ON gs.Id_grado_seccion=ma.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
                          ORDER BY r.Estado, p.Primer_apellido, r.Anio_origen""")
    rows = []
    for f in filas:
        if f["Estado"] == "Pendiente":
            acc = (f'<form method="post" action="/notas/retrasada" class="d-flex gap-1">{csrf(req)}<input type="hidden" name="id" value="{f["Id_retrasada"]}">'
                   f'<input type="number" min="0" max="100" step="0.01" class="form-control form-control-sm" style="width:90px" name="nota" required aria-label="Nota de recuperación" value="{"" if f["Nota_recuperacion"] is None else f["Nota_recuperacion"]}">'
                   '<button class="btn btn-sm btn-primary">Registrar</button></form>')
            est = '<span class="badge bg-warning text-dark">Pendiente</span>'
        else:
            acc, est = f'Nota {f["Nota_recuperacion"]}', '<span class="badge bg-success">Aprobada</span>'
        rows.append([f'<a href="/estudiantes/ver?id={f["Id_estudiante"]}">{e(f["nombre"])}</a><div class="small text-muted">{e(f["DNI"])}</div>',
                     f'{e(f["Num_grado"])} · {e(f["Cod_seccion"])}', e(f["asignatura"]), e(f["Anio_origen"]), est, acc])
    cuerpo = (f'<p class="text-muted small">Asignaturas reprobadas con las que el estudiante pasó de grado. Se aprueban al registrar una nota de recuperación de {NOTA_MINIMA} o más.</p>'
              + tabla(["Estudiante", "Aula actual", "Asignatura", "Año origen", "Estado", "Recuperación"], rows, "No hay asignaturas retrasadas."))
    return pagina(req, "Asignaturas retrasadas", tarjeta("Asignaturas retrasadas", cuerpo))


@requiere_roles(ADMIN)
def registrar_retrasada(req):
    rid = req.entero() or 0
    obtener_o_404("SELECT Id_retrasada FROM Asignatura_retrasada WHERE Id_retrasada=%s", (rid,), "asignatura retrasada")
    try:
        n = _nota(req.p("nota"), "La nota de recuperación")
    except ErrorValidacion as ex:
        req.flash("error", " ".join(ex.mensajes))
        return redirigir("/notas/retrasadas")
    with transaccion() as cur:
        cur.execute("UPDATE Asignatura_retrasada SET Nota_recuperacion=%s, Estado=%s WHERE Id_retrasada=%s", (n, "Aprobada" if n >= NOTA_MINIMA else "Pendiente", rid))
    req.flash("ok", "Asignatura aprobada." if n >= NOTA_MINIMA else f"Nota registrada; sigue pendiente (se requiere {NOTA_MINIMA} o más).")
    return redirigir("/notas/retrasadas")


RUTAS = [("GET", "/notas", pagina_notas), ("POST", "/notas/guardar", guardar_notas),
         ("GET", "/notas/retrasadas", pagina_retrasadas), ("POST", "/notas/retrasada", registrar_retrasada)]
