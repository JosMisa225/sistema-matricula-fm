"""Cierre del año escolar: reinicia el estado de matrícula (solo Administrador)."""
from db.conexion import escalar, transaccion
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import redirigir
from views.layout import csrf, e, pagina, tarjeta


@requiere_roles(ADMIN)
def pagina_anio(req):
    mat = escalar("SELECT COUNT(*) FROM Estudiante WHERE Matriculado=1")
    total = escalar("SELECT COUNT(*) FROM Estudiante")
    pend = escalar("SELECT COUNT(*) FROM Detalle_pago WHERE Estado='Pendiente'")
    cuerpo = f"""<div class="row text-center mb-4"><div class="col"><div class="text-muted small">Estudiantes matriculados</div><div class="kpi text-success">{mat}</div></div>
      <div class="col"><div class="text-muted small">Estudiantes registrados</div><div class="kpi">{total}</div></div>
      <div class="col"><div class="text-muted small">Cargos pendientes</div><div class="kpi text-warning">{pend}</div></div></div>
    <p>Al <strong>cerrar el año escolar</strong>, todos los estudiantes pasan a <strong>registrados sin matrícula</strong>. Volverán a estar matriculados cuando paguen
    la matrícula del nuevo año en caja.</p>
    <ul class="text-muted small"><li>No se borran estudiantes, tutores, cobros ni transacciones: el historial financiero se conserva.</li>
      <li>Los cargos pendientes del año que termina siguen como deuda; anúlelos desde Caja si ya no deben cobrarse.</li>
      <li>Si los estudiantes cambian de grado, actualice su aula en el expediente.</li></ul>
    <form method="post" action="/anio-escolar/cerrar" class="row g-2 align-items-end" onsubmit="return confirm('¿Cerrar el año escolar y dejar a todos los estudiantes sin matrícula?');">{csrf(req)}
      <div class="col-md-4"><label class="form-label">Para confirmar escriba <strong>CERRAR</strong></label>
        <input class="form-control" name="confirmacion" autocomplete="off" required placeholder="CERRAR"></div>
      <div class="col-auto"><button class="btn btn-danger"><i class="bi bi-calendar2-x me-1"></i>Cerrar año escolar</button></div></form>"""
    return pagina(req, "Año escolar", tarjeta("Cierre del año escolar", cuerpo))


@requiere_roles(ADMIN)
def cerrar(req):
    if req.p("confirmacion").upper() != "CERRAR":
        req.flash("error", "Escriba CERRAR para confirmar el cierre del año escolar.")
        return redirigir("/anio-escolar")
    with transaccion() as cur:
        cur.execute("UPDATE Estudiante SET Matriculado=FALSE WHERE Matriculado=TRUE")
        n = cur.rowcount
    req.flash("ok", f"Año escolar cerrado: {n} estudiante(s) quedaron como registrados sin matrícula.")
    return redirigir("/anio-escolar")


RUTAS = [("GET", "/anio-escolar", pagina_anio), ("POST", "/anio-escolar/cerrar", cerrar)]
