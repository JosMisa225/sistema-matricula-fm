"""Datos de Persona y Teléfono compartidos por Estudiantes, Tutores y Usuarios.

Ya no existe una pantalla independiente de "Personas": cada entidad (estudiante, tutor, usuario)
registra y muestra sus datos personales y teléfonos, que se obtienen con JOIN a la tabla Persona.
"""
import re

from db.conexion import consultar, transaccion, una_fila
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import ErrorValidacion, redirigir
from modulos.comun import contar, hoy_iso, nombre_sql, obtener_o_404, telefonos_de
from modulos.util import Validador
from views.layout import csrf, e, form_eliminar, opciones, tabla, tarjeta

PAT_NOMBRE = "[A-Za-zÁÉÍÓÚÜÑáéíóúüñ'’ \\-]+"
PAT_TEL = "(\\+?504[ \\-]?)?[2-9][0-9]{3}[ \\-]?[0-9]{4}"
RE_DESTINO = re.compile(r"^/(estudiantes|tutores)/ver\?id=\d+$")


def leer_persona(req, v, rol_edad=None, excluir_id=None, reutilizar=None):
    """reutilizar: nombre de tabla (p. ej. 'Tutor'); si el DNI ya existe y esa persona aún no está en esa
    tabla, se reutiliza la persona en lugar de dar error (d['existente'] = Id_persona)."""
    d = {
        "dni": v.dni(req.p("dni")),
        "primer_nombre": v.nombre(req.p("primer_nombre"), "El primer nombre"),
        "segundo_nombre": v.nombre(req.p("segundo_nombre"), "El segundo nombre", obligatorio=False),
        "primer_apellido": v.nombre(req.p("primer_apellido"), "El primer apellido"),
        "segundo_apellido": v.nombre(req.p("segundo_apellido"), "El segundo apellido", obligatorio=False),
        "sexo": v.opcion(req.p("sexo"), "el sexo", ("Masculino", "Femenino")),
        "fecha_nacimiento": v.fecha(req.p("fecha_nacimiento"), "La fecha de nacimiento"),
        "direccion": v.texto(req.p("direccion"), "La dirección", True, 200, 5),
    }
    v.edad_rol(d["fecha_nacimiento"], rol_edad)
    if d["dni"]:
        previa = una_fila("SELECT Id_persona FROM Persona WHERE DNI=%s AND Id_persona<>%s", (d["dni"], excluir_id or 0))
        if previa:
            if reutilizar and not contar(f"SELECT COUNT(*) FROM {reutilizar} WHERE Id_persona=%s", (previa["Id_persona"],)):
                d["existente"] = previa["Id_persona"]
            else:
                v.error(f"Ya existe una persona registrada con el DNI {d['dni']}.")
    return d


def resolver_persona(req, v, rol_edad, tabla_rol, tel_obligatorio=False, reutilizar=False):
    """Siempre se registra una persona nueva con los datos del formulario (tabla_rol: 'Estudiante'|'Tutor'|'Usuario').
    Con reutilizar=True, un DNI ya existente sin ese rol se reutiliza."""
    datos = leer_persona(req, v, rol_edad, reutilizar=tabla_rol if reutilizar else None)
    tel = v.telefono(req.p("telefono"), tel_obligatorio)
    if datos.get("existente"):
        return {"existente": datos["existente"]}
    return {"datos": datos, "telefono": tel}


def persistir_persona(cur, r):
    """Dentro de una transacción: inserta persona (+ teléfono) o devuelve la existente."""
    if "existente" in r:
        return r["existente"]
    d = r["datos"]
    cur.execute(
        """INSERT INTO Persona (DNI, Primer_nombre, Segundo_nombre, Primer_apellido, Segundo_apellido,
                                Sexo, Fecha_nacimiento, Direccion) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (d["dni"], d["primer_nombre"], d["segundo_nombre"], d["primer_apellido"], d["segundo_apellido"],
         d["sexo"], d["fecha_nacimiento"], d["direccion"]))
    pid = cur.lastrowid
    if r.get("telefono"):
        cur.execute("INSERT INTO Telefono (Num_telefono, Id_persona) VALUES (%s,%s)", (r["telefono"], pid))
    return pid


def borrar_persona_si_huerfana(cur, pid):
    """Tras eliminar un estudiante/tutor/usuario: borra la persona y sus teléfonos si ya no tiene ningún otro rol."""
    cur.execute("""SELECT (SELECT COUNT(*) FROM Estudiante WHERE Id_persona=%s) + (SELECT COUNT(*) FROM Tutor WHERE Id_persona=%s)
                          + (SELECT COUNT(*) FROM Usuario WHERE Id_persona=%s) AS n""", (pid, pid, pid))
    if cur.fetchone()["n"] == 0:
        cur.execute("DELETE FROM Telefono WHERE Id_persona=%s", (pid,))
        cur.execute("DELETE FROM Persona WHERE Id_persona=%s", (pid,))


def valores_persona(p):
    """Dict de valores de formulario a partir de una fila de Persona."""
    return dict(fecha_nacimiento=p["Fecha_nacimiento"].isoformat(), dni=p["DNI"], primer_nombre=p["Primer_nombre"],
                segundo_nombre=p["Segundo_nombre"] or "", primer_apellido=p["Primer_apellido"],
                segundo_apellido=p["Segundo_apellido"] or "", sexo=p["Sexo"], direccion=p["Direccion"])


def actualizar_persona(cur, pid, d):
    cur.execute("""UPDATE Persona SET DNI=%s, Primer_nombre=%s, Segundo_nombre=%s, Primer_apellido=%s, Segundo_apellido=%s,
                   Sexo=%s, Fecha_nacimiento=%s, Direccion=%s WHERE Id_persona=%s""",
                (d["dni"], d["primer_nombre"], d["segundo_nombre"], d["primer_apellido"], d["segundo_apellido"],
                 d["sexo"], d["fecha_nacimiento"], d["direccion"], pid))


def campos_persona(val, con_telefono=False, tel_obligatorio=False):
    g = lambda k: e(val.get(k, ""))
    sexo = opciones([("Masculino", "Masculino"), ("Femenino", "Femenino")], val.get("sexo"), "Seleccione...")
    tel = ""
    if con_telefono:
        req_attr = "required" if tel_obligatorio else ""
        tel = (f'<div class="col-md-4"><label class="form-label">Teléfono{"" if tel_obligatorio else " (opcional)"}</label>'
               f'<input class="form-control" name="telefono" value="{g("telefono")}" {req_attr} maxlength="20" '
               f'pattern="{PAT_TEL}" placeholder="9876-5432" title="8 dígitos, prefijo +504 opcional"></div>')
    return f"""
    <div class="row g-3">
      <div class="col-md-4"><label class="form-label">DNI *</label>
        <input class="form-control" name="dni" value="{g('dni')}" required maxlength="15" pattern="[0-9]{{4}}-?[0-9]{{4}}-?[0-9]{{5}}"
               placeholder="0601200500123" title="13 dígitos (se guardan sin guiones)"></div>
      <div class="col-md-4"><label class="form-label">Primer nombre *</label>
        <input class="form-control" name="primer_nombre" value="{g('primer_nombre')}" required maxlength="50" pattern="{PAT_NOMBRE}"></div>
      <div class="col-md-4"><label class="form-label">Segundo nombre</label>
        <input class="form-control" name="segundo_nombre" value="{g('segundo_nombre')}" maxlength="50" pattern="{PAT_NOMBRE}"></div>
      <div class="col-md-4"><label class="form-label">Primer apellido *</label>
        <input class="form-control" name="primer_apellido" value="{g('primer_apellido')}" required maxlength="50" pattern="{PAT_NOMBRE}"></div>
      <div class="col-md-4"><label class="form-label">Segundo apellido</label>
        <input class="form-control" name="segundo_apellido" value="{g('segundo_apellido')}" maxlength="50" pattern="{PAT_NOMBRE}"></div>
      <div class="col-md-4"><label class="form-label">Sexo *</label>
        <select class="form-select" name="sexo" required>{sexo}</select></div>
      <div class="col-md-4"><label class="form-label">Fecha de nacimiento *</label>
        <input type="date" class="form-control" name="fecha_nacimiento" value="{g('fecha_nacimiento')}" required max="{hoy_iso()}" min="1900-01-01"></div>
      <div class="col-md-8"><label class="form-label">Dirección *</label>
        <input class="form-control" name="direccion" value="{g('direccion')}" required minlength="5" maxlength="200"></div>
      {tel}
    </div>"""


def bloque_persona(val, con_telefono=True, tel_obligatorio=False):
    """Campos de la persona (siempre una persona nueva)."""
    return campos_persona(val, con_telefono, tel_obligatorio)


def tarjeta_telefonos(req, pid, destino):
    """Tarjeta con los teléfonos de la persona (JOIN lógico por Id_persona); el administrador puede editarlos."""
    filas = []
    for t in telefonos_de(pid):
        if req.es_admin:
            filas.append([f'<form method="post" action="/telefonos/editar" class="d-flex gap-2">{csrf(req)}<input type="hidden" name="id_persona" value="{pid}">'
                          f'<input type="hidden" name="volver" value="{e(destino)}"><input type="hidden" name="id_telefono" value="{t["Id_telefono"]}">'
                          f'<input class="form-control form-control-sm" name="telefono" value="{e(t["Num_telefono"])}" required maxlength="20" pattern="{PAT_TEL}">'
                          '<button class="btn btn-sm btn-outline-primary">Guardar</button></form>',
                          form_eliminar(req, "/telefonos/eliminar", {"id_persona": pid, "id_telefono": t["Id_telefono"], "volver": destino}, "¿Eliminar este teléfono?")])
        else:
            filas.append([e(t["Num_telefono"]), ""])
    agregar = ""
    if req.es_admin:
        agregar = (f'<form method="post" action="/telefonos/agregar" class="row g-2 mt-2">{csrf(req)}<input type="hidden" name="id_persona" value="{pid}">'
                   f'<input type="hidden" name="volver" value="{e(destino)}"><div class="col-auto"><input class="form-control form-control-sm" name="telefono" '
                   f'placeholder="9876-5432" required maxlength="20" pattern="{PAT_TEL}"></div>'
                   '<div class="col-auto"><button class="btn btn-sm btn-primary">Agregar teléfono</button></div></form>')
    return tarjeta("Teléfonos", tabla(["Número", ""], filas, "Sin teléfonos registrados.") + agregar)


def _destino(req):
    d = req.p("volver")
    return d if RE_DESTINO.match(d) else "/"


def _telefono_valido(req, pid, excluir_tel=0):
    v = Validador()
    t = v.telefono(req.p("telefono"))
    if t and contar("SELECT COUNT(*) FROM Telefono WHERE Id_persona=%s AND Num_telefono=%s AND Id_telefono<>%s", (pid, t, excluir_tel)):
        v.error(f"El teléfono {t} ya está registrado para esta persona.")
    v.lanzar()
    return t


@requiere_roles(ADMIN)
def telefono_agregar(req):
    pid = req.entero("id_persona") or 0
    obtener_o_404("SELECT Id_persona FROM Persona WHERE Id_persona=%s", (pid,), "registro de persona")
    try:
        t = _telefono_valido(req, pid)
        with transaccion() as cur:
            cur.execute("INSERT INTO Telefono (Num_telefono, Id_persona) VALUES (%s,%s)", (t, pid))
        req.flash("ok", "Teléfono agregado.")
    except ErrorValidacion as ex:
        req.flash("error", " ".join(ex.mensajes))
    return redirigir(_destino(req))


@requiere_roles(ADMIN)
def telefono_editar(req):
    pid, tid = req.entero("id_persona") or 0, req.entero("id_telefono") or 0
    obtener_o_404("SELECT Id_telefono FROM Telefono WHERE Id_telefono=%s AND Id_persona=%s", (tid, pid), "teléfono")
    try:
        t = _telefono_valido(req, pid, tid)
        with transaccion() as cur:
            cur.execute("UPDATE Telefono SET Num_telefono=%s WHERE Id_telefono=%s", (t, tid))
        req.flash("ok", "Teléfono actualizado.")
    except ErrorValidacion as ex:
        req.flash("error", " ".join(ex.mensajes))
    return redirigir(_destino(req))


@requiere_roles(ADMIN)
def telefono_eliminar(req):
    pid, tid = req.entero("id_persona") or 0, req.entero("id_telefono") or 0
    with transaccion() as cur:
        cur.execute("DELETE FROM Telefono WHERE Id_telefono=%s AND Id_persona=%s", (tid, pid))
    req.flash("ok", "Teléfono eliminado.")
    return redirigir(_destino(req))


RUTAS = [("POST", "/telefonos/agregar", telefono_agregar), ("POST", "/telefonos/editar", telefono_editar),
         ("POST", "/telefonos/eliminar", telefono_eliminar)]
