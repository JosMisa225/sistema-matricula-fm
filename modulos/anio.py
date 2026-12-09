"""Cierre del año escolar: calcula la promoción de cada estudiante, finaliza las matrículas y vacía los cobros (solo Administrador)."""
from db.conexion import conexion, escalar, transaccion
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import ErrorValidacion, redirigir
from modulos.comun import MAX_RETRASADAS, NOTA_MINIMA, anio_escolar, decidir_resultado, resumen_academico
from views.layout import csrf, e, pagina, tarjeta


@requiere_roles(ADMIN)
def pagina_anio(req):
    mat = escalar("SELECT COUNT(*) FROM Matricula_actual WHERE Matriculado=1")
    total = escalar("SELECT COUNT(*) FROM Estudiante")
    pend = escalar("SELECT COUNT(*) FROM Detalle_pago WHERE Estado='Pendiente'")
    with conexion() as c, c.cursor() as cur:
        filas = resumen_academico(cur)
    sin_notas = [f for f in filas if f["requeridas"] == 0 or f["con_nota"] < f["requeridas"]]
    aviso = (f'<div class="alert alert-warning">Faltan notas en <strong>{len(sin_notas)}</strong> de {len(filas)} matrículas activas. '
             f'Complételas en <a href="/notas">Calificaciones</a>: el cierre no se puede hacer hasta entonces.</div>' if sin_notas else
             f'<div class="alert alert-success">Todas las matrículas activas ({len(filas)}) tienen sus notas completas.</div>' if filas else "")
    cuerpo = f"""<div class="row text-center mb-4"><div class="col"><div class="text-muted small">Estudiantes matriculados</div><div class="kpi text-success">{mat}</div></div>
      <div class="col"><div class="text-muted small">Estudiantes registrados</div><div class="kpi">{total}</div></div>
      <div class="col"><div class="text-muted small">Cargos pendientes</div><div class="kpi text-warning">{pend}</div></div></div>{aviso}
    <p>Año escolar en curso: <strong>{anio_escolar()}</strong>. Al <strong>cerrar el año escolar</strong> el sistema determina el resultado de cada estudiante matriculado con sus calificaciones:</p>
    <ul class="small"><li><strong>Aprobado</strong>: promedio de {NOTA_MINIMA} o más y todas las asignaturas aprobadas → puede pasar al siguiente grado (en el último grado queda <strong>egresado</strong>).</li>
      <li><strong>Aprobado con retrasadas</strong>: promedio de {NOTA_MINIMA} o más y hasta {MAX_RETRASADAS} asignaturas con nota menor de {NOTA_MINIMA} → pasa de grado y arrastra esas asignaturas como retrasadas.</li>
      <li><strong>Reprobado</strong>: promedio menor de {NOTA_MINIMA}, más de {MAX_RETRASADAS} asignaturas reprobadas (o asignaturas reprobadas en el último grado) → repite el grado.</li></ul>
    <p>Después las matrículas quedan <strong>finalizadas</strong> (con su resultado y promedio como historial) y los estudiantes pasan a <strong>registrados sin matrícula</strong>.
    Para el año siguiente se usa «Matricular» en su expediente, que propone el grado según el resultado y cobra la matrícula en efectivo.</p>
    <ul class="text-muted small"><li class="text-danger fw-semibold">Se vacían TODOS los cobros: transacciones y recibos, cargos asignados a estudiantes y cobros programados. No se puede deshacer; antes exporte los reportes de ingresos y morosidad.</li>
      <li>No se borran estudiantes, tutores, matrículas ni calificaciones. Los cobros del nuevo año se programan de nuevo en «Programación de cobros».</li></ul>
    <form method="post" action="/anio-escolar/cerrar" class="row g-2 align-items-end" onsubmit="return confirm('¿Cerrar el año escolar? Se calculará la promoción, se borrarán TODOS los cobros y transacciones y los estudiantes quedarán sin matrícula. No se puede deshacer.');">{csrf(req)}
      <div class="col-md-4"><label class="form-label">Para confirmar escriba <strong>CERRAR</strong></label>
        <input class="form-control" name="confirmacion" autocomplete="off" required placeholder="CERRAR"></div>
      <div class="col-auto"><button class="btn btn-danger"{' disabled' if sin_notas else ''}><i class="bi bi-calendar2-x me-1"></i>Cerrar año escolar</button></div></form>"""
    return pagina(req, "Año escolar", tarjeta("Cierre del año escolar", cuerpo))


@requiere_roles(ADMIN)
def cerrar(req):
    if req.p("confirmacion").upper() != "CERRAR":
        req.flash("error", "Escriba CERRAR para confirmar el cierre del año escolar.")
        return redirigir("/anio-escolar")
    cuenta = {}
    with transaccion() as cur:
        filas = resumen_academico(cur)
        faltan = [f for f in filas if f["requeridas"] == 0 or f["con_nota"] < f["requeridas"]]
        if faltan:   # nada se modifica: la excepción revierte la transacción
            nombres = ", ".join(f["nombre"] for f in faltan[:8]) + ("…" if len(faltan) > 8 else "")
            raise ErrorValidacion(f"No se puede cerrar el año: faltan notas en {len(faltan)} matrícula(s) activa(s) ({nombres}). Complételas en Calificaciones.")
        cur.execute("SELECT MAX(Id_grado) AS g FROM Grado")
        ultimo = cur.fetchone()["g"]
        for f in filas:
            res = decidir_resultado(f["promedio"], int(f["reprobadas"]), f["Id_grado"], ultimo)
            if res == "Aprobado con retrasadas":
                cur.execute("""INSERT IGNORE INTO Asignatura_retrasada (Id_estudiante, Id_asignatura, Anio_origen)
                               SELECT %s, c.Id_asignatura, %s FROM Calificacion c JOIN Grado_asignatura ga ON ga.Id_asignatura = c.Id_asignatura AND ga.Id_grado = %s
                               WHERE c.Id_matricula = %s AND c.Nota < %s""", (f["Id_estudiante"], f["Anio"], f["Id_grado"], f["Id_matricula"], NOTA_MINIMA))
            cur.execute("UPDATE Matricula SET Estado='Finalizada', Resultado=%s, Promedio=ROUND(%s, 2) WHERE Id_matricula=%s", (res, f["promedio"], f["Id_matricula"]))
            cuenta[res] = cuenta.get(res, 0) + 1
        cur.execute("UPDATE Matricula SET Estado='Finalizada', Resultado='No cursado' WHERE Estado='Pendiente'")
        sin_cursar = cur.rowcount
        cur.execute("DELETE FROM Transaccion_pago")   # orden por llaves foráneas: transacciones -> cargos de estudiantes -> cobros programados
        cur.execute("DELETE FROM Detalle_pago")
        cur.execute("DELETE FROM Pago")
    detalle = ", ".join(f"{n} {r.lower()}" for r, n in cuenta.items()) or "ninguna matrícula activa"
    req.flash("ok", f"Año escolar cerrado ({detalle}; {sin_cursar} sin cursar). Se vaciaron todos los cobros y transacciones; los estudiantes quedan sin matrícula.")
    return redirigir("/anio-escolar")


RUTAS = [("GET", "/anio-escolar", pagina_anio), ("POST", "/anio-escolar/cerrar", cerrar)]
