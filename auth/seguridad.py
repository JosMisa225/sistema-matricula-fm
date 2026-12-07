"""Autenticación (bcrypt), sesiones con cookie HttpOnly y control de acceso por rol."""
import functools
import secrets
import threading
import time

import bcrypt

from config import SESSION_MINUTES, MAX_INTENTOS_LOGIN, BLOQUEO_MINUTOS
from db.conexion import una_fila
from modulos.base import ErrorAcceso, NoAutenticado

ADMIN = "Administrador"
CAJERO = "Cajero"
TODOS = (ADMIN, CAJERO)

COOKIE = "fm_sid"
_sesiones = {}
_intentos = {}
_lock = threading.Lock()
# Hash de relleno: se compara aunque el usuario no exista (evita revelar usuarios por tiempo de respuesta)
_HASH_FALSO = bcrypt.hashpw(b"relleno-no-valido", bcrypt.gensalt(12))


# ----------------------------------------------------------------- contraseñas
def hashear_password(clave):
    return bcrypt.hashpw(clave.encode("utf-8"), bcrypt.gensalt(12)).decode("ascii")


def verificar_password(clave, hash_guardado):
    try:
        return bcrypt.checkpw(clave.encode("utf-8"), hash_guardado.encode("ascii"))
    except (ValueError, AttributeError):
        return False


# ------------------------------------------------------------------- sesiones
def _limpiar():
    ahora = time.time()
    for sid in [s for s, d in _sesiones.items() if d["expira"] < ahora]:
        _sesiones.pop(sid, None)


def crear_sesion(usuario):
    sid = secrets.token_urlsafe(32)
    with _lock:
        _limpiar()
        _sesiones[sid] = {"usuario": usuario, "csrf": secrets.token_urlsafe(24),
                          "flash": [], "expira": time.time() + SESSION_MINUTES * 60}
    return sid


def obtener_sesion(sid):
    if not sid:
        return None
    with _lock:
        s = _sesiones.get(sid)
        if not s or s["expira"] < time.time():
            _sesiones.pop(sid, None)
            return None
        s["expira"] = time.time() + SESSION_MINUTES * 60
        return s


def destruir_sesion(sid):
    with _lock:
        _sesiones.pop(sid, None)


def cerrar_sesiones_de(id_usuario):
    """Se usa al eliminar un usuario o cambiarle el rol/contraseña."""
    with _lock:
        for sid in [s for s, d in _sesiones.items() if d["usuario"]["id_usuario"] == id_usuario]:
            _sesiones.pop(sid, None)


# ---------------------------------------------------------------------- login
def _clave_intento(nombre, ip):
    return f"{nombre.lower()}|{ip}"


def bloqueado(nombre, ip):
    with _lock:
        n, hasta = _intentos.get(_clave_intento(nombre, ip), (0, 0))
        return n >= MAX_INTENTOS_LOGIN and hasta > time.time()


def autenticar(nombre, clave, ip):
    """Devuelve el diccionario de usuario si las credenciales son válidas; si no, None."""
    k = _clave_intento(nombre, ip)
    fila = una_fila(
        """SELECT u.Id_usuario, u.Nombre_usuario, u.Password, r.Tipo_rol,
                  CONCAT_WS(' ', p.Primer_nombre, p.Primer_apellido) AS nombre, p.Sexo
           FROM Usuario u JOIN Rol r ON r.Id_rol = u.Id_rol
           JOIN Persona p ON p.Id_persona = u.Id_persona
           WHERE u.Nombre_usuario = %s""", (nombre,))
    ok = verificar_password(clave, fila["Password"] if fila else _HASH_FALSO.decode())
    if fila and ok:
        with _lock:
            _intentos.pop(k, None)
        return {"id_usuario": fila["Id_usuario"], "nombre_usuario": fila["Nombre_usuario"],
                "rol": fila["Tipo_rol"], "nombre": fila["nombre"], "sexo": fila["Sexo"]}
    with _lock:
        n, _ = _intentos.get(k, (0, 0))
        _intentos[k] = (n + 1, time.time() + BLOQUEO_MINUTOS * 60)
    return None


# ------------------------------------------------------------ control de acceso
def requiere_roles(*roles):
    """Decorador: exige sesión iniciada y que el rol esté en `roles`."""
    def decorador(fn):
        @functools.wraps(fn)
        def envoltura(req):
            if not req.usuario:
                raise NoAutenticado()
            if req.usuario["rol"] not in roles:
                raise ErrorAcceso("Su rol (%s) no tiene permiso para esta operación." % req.usuario["rol"])
            return fn(req)
        envoltura.roles = roles
        return envoltura
    return decorador
