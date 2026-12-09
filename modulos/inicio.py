"""Inicio (panel), login y logout."""
from datetime import date

from auth import seguridad
from auth.seguridad import COOKIE, requiere_roles, TODOS
from config import NOMBRE_COLEGIO
from db.conexion import consultar, escalar
from modulos.base import Respuesta, redirigir
from modulos.comun import concepto
from views.layout import boton, e, fmt_fechahora, lps, pagina, tabla, tarjeta


def login(req):
    if req.usuario:
        return redirigir("/")
    error, nombre = "", ""
    if req.metodo == "POST":
        nombre = req.form.get("nombre_usuario", "").strip()
        clave = req.form.get("password", "")
        if not nombre or not clave:
            error = "Ingrese su nombre de usuario y contraseña."
        elif seguridad.bloqueado(nombre, req.ip):
            error = "Demasiados intentos fallidos. Espere unos minutos e intente de nuevo."
        else:
            usuario = seguridad.autenticar(nombre, clave, req.ip)
            if usuario:
                sid = seguridad.crear_sesion(usuario)
                r = redirigir("/")
                r.cookies.append(f"{COOKIE}={sid}; HttpOnly; SameSite=Lax; Path=/; Max-Age=86400")
                return r
            error = "Usuario o contraseña incorrectos."
    alerta = f'<div class="alert alert-danger py-2">{e(error)}</div>' if error else ""
    cuerpo = f"""<!DOCTYPE html><html lang="es" data-bs-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Iniciar sesión · Colegio Francisco Morazán</title><link rel="icon" type="image/png" href="/static/emblema.png">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="/static/app.css" rel="stylesheet"></head>
    <body><div class="login-pag"><div class="login-caja">
    <img class="login-logo" src="/static/logo.png" alt="Centro Educativo Privado Francisco Morazán, Choluteca, Honduras">
    <div class="card"><div class="card-body p-4">
    <h5 class="text-center mb-1">Sistema de Matrícula y Pagos</h5><p class="text-center text-muted mb-4 small">Ingrese con su cuenta</p>{alerta}
    <form method="post" action="/login" autocomplete="off"><div class="mb-3"><label class="form-label">Usuario</label>
    <input class="form-control" name="nombre_usuario" value="{e(nombre)}" required maxlength="50" autofocus></div>
    <div class="mb-4"><label class="form-label">Contraseña</label><input type="password" class="form-control" name="password" required maxlength="72"></div>
    <button class="btn btn-primary w-100 py-2">Ingresar</button></form></div></div></div></div></body></html>"""
    return Respuesta(cuerpo, 200)


def logout(req):
    seguridad.destruir_sesion(req.cookies.get(COOKIE))
    r = redirigir("/login")
    r.cookies.append(f"{COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0")
    return r


@requiere_roles(*TODOS)
def inicio(req):
    mat = escalar("SELECT COUNT(*) FROM Matricula_actual WHERE Matriculado=1")
    hoy = date.today()
    # el cargo adicional solo cuenta cuando la fecha límite ya pasó
    pend = consultar("""SELECT COUNT(*) AS n,
                               COALESCE(SUM(pg.Monto + CASE WHEN pg.Fecha_limite < %s THEN pg.Cargo_adicional ELSE 0 END),0) AS m,
                               COALESCE(SUM(CASE WHEN pg.Fecha_limite < %s THEN 1 END),0) AS vn,
                               COALESCE(SUM(CASE WHEN pg.Fecha_limite < %s THEN pg.Monto + pg.Cargo_adicional END),0) AS vm
                        FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago WHERE d.Estado='Pendiente'""", (hoy, hoy, hoy))[0]

    def kpi(titulo, valor, sub="", color="primary"):
        return (f'<div class="col-md-4"><div class="card h-100"><div class="card-body"><div class="text-muted small">{titulo}</div>'
                f'<div class="kpi text-{color}">{valor}</div><div class="small text-muted">{sub}</div></div></div></div>')
    kpis = ('<div class="row g-3 mb-4">' + kpi("Estudiantes matriculados", e(mat))
            + kpi("Cartera pendiente", lps(pend["m"]), f'{pend["n"]} cargo(s)', "warning")
            + kpi("Cartera vencida", lps(pend["vm"]), f'{pend["vn"]} cargo(s) vencido(s)', "danger") + "</div>")
    ult = consultar("""SELECT t.Id_transaccion, t.Numero_recibo, t.Fecha_pago, t.Monto_abonado, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago, CONCAT_WS(' ', p.Primer_nombre, p.Primer_apellido) AS est
                       FROM Transaccion_pago t JOIN Detalle_pago d ON d.Id_detalle_pago=t.Id_detalle_pago JOIN Pago pg ON pg.Id_pago=d.Id_pago
                       JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo JOIN Estudiante e ON e.Id_estudiante=d.Id_estudiante JOIN Persona p ON p.Id_persona=e.Id_persona
                       ORDER BY t.Fecha_pago DESC LIMIT 8""")
    rows = [[e(u["Numero_recibo"]), fmt_fechahora(u["Fecha_pago"]), e(u["est"]), e(concepto(u["Tipo"], u["Desc_pago"])), lps(u["Monto_abonado"])] for u in ult]
    accesos = (boton("/caja", "Ir a caja", "success", "bi-cash-coin") + " " + boton("/estudiantes", "Estudiantes", "outline-primary", "bi-mortarboard")
               + " " + boton("/reportes", "Reportes", "outline-primary", "bi-bar-chart-line"))
    saludo = "Bienvenida" if req.usuario.get("sexo") == "Femenino" else "Bienvenido"
    return pagina(req, "Inicio", f'<h4 class="mb-3">{saludo}, {e(req.usuario["nombre"])}</h4>' + kpis + f'<div class="mb-3">{accesos}</div>'
                  + tarjeta("Últimas transacciones de caja", tabla(["Recibo", "Fecha", "Estudiante", "Concepto", "Monto"], rows, "Aún no hay transacciones.")))


RUTAS = [("GET", "/", inicio), ("GET", "/login", login), ("POST", "/login", login), ("POST", "/logout", logout)]
