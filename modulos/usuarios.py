"""Usuarios y Roles (solo Administrador)."""
from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN, hashear_password, cerrar_sesiones_de
from modulos.base import ErrorValidacion, NoAutenticado, redirigir
from modulos.comun import contar, nombre_sql, obtener_o_404
from modulos.personas import bloque_persona, borrar_persona_si_huerfana, persistir_persona, resolver_persona
from modulos.util import Validador
from views.layout import boton, csrf, e, errores_html, form_eliminar, opciones, pagina, tabla, tarjeta

ROLES_BASE = ("Administrador", "Cajero")   # la lógica del sistema depende de estos nombres


def _roles():
    return [(r["Id_rol"], r["Tipo_rol"]) for r in consultar("SELECT Id_rol, Tipo_rol FROM Rol ORDER BY Id_rol")]


def _admins_activos():
    return contar("SELECT COUNT(*) FROM Usuario u JOIN Rol r ON r.Id_rol=u.Id_rol WHERE r.Tipo_rol='Administrador'")


@requiere_roles(ADMIN)
def listar(req):
    filas = consultar(
        f"""SELECT u.Id_usuario, u.Nombre_usuario, r.Tipo_rol, {nombre_sql('p')} AS nombre, p.DNI,
                   (SELECT COUNT(*) FROM Transaccion_pago t WHERE t.Id_usuario=u.Id_usuario) AS cobros
            FROM Usuario u JOIN Rol r ON r.Id_rol=u.Id_rol JOIN Persona p ON p.Id_persona=u.Id_persona ORDER BY u.Nombre_usuario""")
    rows = [[e(f["Nombre_usuario"]), e(f["nombre"]), e(f["DNI"]), f'<span class="badge bg-dark">{e(f["Tipo_rol"])}</span>', e(f["cobros"]),
             boton(f"/usuarios/editar?id={f['Id_usuario']}", "Editar", "outline-primary", extra=" btn-sm") + " "
             + form_eliminar(req, "/usuarios/eliminar", {"id": f["Id_usuario"]}, f"¿Eliminar al usuario {f['Nombre_usuario']}?")] for f in filas]
    return pagina(req, "Usuarios", tarjeta("Usuarios del sistema", tabla(["Usuario", "Persona", "DNI", "Rol", "Cobros registrados", ""], rows),
                                          boton("/usuarios/nuevo", "Nuevo usuario", "primary", "bi-plus-lg")))


def _form_nuevo(req, val, errores=None):
    cont = tarjeta("Nuevo usuario", f"""{errores_html(errores)}<form method="post" action="/usuarios/nuevo" autocomplete="off">{csrf(req)}
      <h6>Cuenta</h6><div class="row g-3 mb-3">
        <div class="col-md-4"><label class="form-label">Nombre de usuario *</label><input class="form-control" name="nombre_usuario" value="{e(val.get('nombre_usuario', ''))}" required minlength="3" maxlength="50" pattern="[A-Za-z0-9._\\-]+"></div>
        <div class="col-md-4"><label class="form-label">Contraseña *</label><input type="password" class="form-control" name="password" required minlength="8" maxlength="72" autocomplete="new-password"></div>
        <div class="col-md-4"><label class="form-label">Confirmar contraseña *</label><input type="password" class="form-control" name="password2" required minlength="8" maxlength="72" autocomplete="new-password"></div>
        <div class="col-md-4"><label class="form-label">Rol *</label><select class="form-select" name="id_rol" required>{opciones(_roles(), val.get('id_rol'), 'Seleccione...')}</select></div></div>
      <h6>Datos de la persona <small class="text-muted">(se registra como una persona nueva)</small></h6>
      {bloque_persona(val, True, False)}
      <div class="mt-4"><button class="btn btn-primary">Crear usuario</button> {boton("/usuarios", "Cancelar")}</div></form>""")
    return pagina(req, "Nuevo usuario", cont)


def _validar_cuenta(req, v, excluir=0, clave_obligatoria=True):
    nombre = v.usuario(req.p("nombre_usuario"))
    if nombre and contar("SELECT COUNT(*) FROM Usuario WHERE Nombre_usuario=%s AND Id_usuario<>%s", (nombre, excluir)):
        v.error(f"El nombre de usuario «{nombre}» ya está en uso.")
    clave = req.form.get("password", "")      # la contraseña no se recorta
    if clave or clave_obligatoria:
        v.clave(clave, req.form.get("password2", ""), clave_obligatoria)
    rol = v.id(req.p("id_rol"), "un rol")
    if rol and not contar("SELECT COUNT(*) FROM Rol WHERE Id_rol=%s", (rol,)):
        v.error("El rol seleccionado no existe.")
    return nombre, clave, rol


@requiere_roles(ADMIN)
def nuevo(req):
    if req.metodo == "GET":
        return _form_nuevo(req, {})
    try:
        v = Validador()
        nombre, clave, rol = _validar_cuenta(req, v)
        r = resolver_persona(req, v, "adulto", "Usuario", tel_obligatorio=False)
        v.lanzar()
        h = hashear_password(clave)
        with transaccion() as cur:
            pid = persistir_persona(cur, r)
            cur.execute("INSERT INTO Usuario (Nombre_usuario, Password, Id_persona, Id_rol) VALUES (%s,%s,%s,%s)", (nombre, h, pid, rol))
        req.flash("ok", f"Usuario «{nombre}» creado.")
        return redirigir("/usuarios")
    except ErrorValidacion as ex:
        val = {k: x for k, x in req.form.items() if not k.startswith("password")}
        return _form_nuevo(req, val, ex.mensajes)


@requiere_roles(ADMIN)
def editar(req):
    uid = req.entero() or 0
    u = obtener_o_404(f"SELECT u.*, {nombre_sql('p')} AS nombre FROM Usuario u JOIN Persona p ON p.Id_persona=u.Id_persona WHERE u.Id_usuario=%s", (uid,), "usuario")

    def form(val, errores=None):
        cont = tarjeta(f"Editar usuario: {e(u['nombre'])}", f"""{errores_html(errores)}<form method="post" action="/usuarios/editar" autocomplete="off">{csrf(req)}
          <input type="hidden" name="id" value="{uid}"><div class="row g-3">
          <div class="col-md-4"><label class="form-label">Nombre de usuario *</label><input class="form-control" name="nombre_usuario" value="{e(val.get('nombre_usuario'))}" required minlength="3" maxlength="50" pattern="[A-Za-z0-9._\\-]+"></div>
          <div class="col-md-4"><label class="form-label">Rol *</label><select class="form-select" name="id_rol" required>{opciones(_roles(), val.get('id_rol'))}</select></div>
          <div class="col-md-4"></div>
          <div class="col-md-4"><label class="form-label">Nueva contraseña <small class="text-muted">(vacío = no cambiar)</small></label><input type="password" class="form-control" name="password" maxlength="72" autocomplete="new-password"></div>
          <div class="col-md-4"><label class="form-label">Confirmar nueva contraseña</label><input type="password" class="form-control" name="password2" maxlength="72" autocomplete="new-password"></div></div>
          <div class="mt-4"><button class="btn btn-primary">Guardar</button> {boton("/usuarios", "Cancelar")}</div></form>""")
        return pagina(req, "Editar usuario", cont)
    if req.metodo == "GET":
        return form({"nombre_usuario": u["Nombre_usuario"], "id_rol": u["Id_rol"]})
    try:
        v = Validador()
        nombre, clave, rol = _validar_cuenta(req, v, uid, clave_obligatoria=False)
        if rol and rol != u["Id_rol"] and u["Id_rol"] == 1 and _admins_activos() <= 1:
            v.error("No se puede quitar el rol Administrador al único administrador del sistema.")
        v.lanzar()
        with transaccion() as cur:
            cur.execute("UPDATE Usuario SET Nombre_usuario=%s, Id_rol=%s WHERE Id_usuario=%s", (nombre, rol, uid))
            if clave:
                cur.execute("UPDATE Usuario SET Password=%s WHERE Id_usuario=%s", (hashear_password(clave), uid))
        if clave or rol != u["Id_rol"]:
            cerrar_sesiones_de(uid)
            if uid == req.usuario["id_usuario"]:
                raise NoAutenticado()
        req.flash("ok", "Usuario actualizado.")
        return redirigir("/usuarios")
    except ErrorValidacion as ex:
        val = {k: x for k, x in req.form.items() if not k.startswith("password")}
        return form(val, ex.mensajes)


@requiere_roles(ADMIN)
def eliminar(req):
    uid = req.entero() or 0
    u = obtener_o_404("SELECT u.*, r.Tipo_rol FROM Usuario u JOIN Rol r ON r.Id_rol=u.Id_rol WHERE u.Id_usuario=%s", (uid,), "usuario")
    if uid == req.usuario["id_usuario"]:
        req.flash("error", "No puede eliminar su propia cuenta mientras está en sesión.")
    elif contar("SELECT COUNT(*) FROM Transaccion_pago WHERE Id_usuario=%s", (uid,)):
        req.flash("error", "No se puede eliminar: el usuario tiene transacciones de caja registradas (se conserva por auditoría).")
    elif u["Tipo_rol"] == "Administrador" and _admins_activos() <= 1:
        req.flash("error", "No se puede eliminar al único administrador del sistema.")
    else:
        with transaccion() as cur:
            cur.execute("DELETE FROM Usuario WHERE Id_usuario=%s", (uid,))
            borrar_persona_si_huerfana(cur, u["Id_persona"])
        cerrar_sesiones_de(uid)
        req.flash("ok", "Usuario eliminado.")
    return redirigir("/usuarios")


RUTAS = [
    ("GET", "/usuarios", listar), ("GET", "/usuarios/nuevo", nuevo), ("POST", "/usuarios/nuevo", nuevo),
    ("GET", "/usuarios/editar", editar), ("POST", "/usuarios/editar", editar), ("POST", "/usuarios/eliminar", eliminar),
]
