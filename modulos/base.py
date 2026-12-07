"""Clases y excepciones comunes: Peticion, Respuesta y errores de flujo."""
from urllib.parse import parse_qs


class ErrorValidacion(Exception):
    """Errores de validación de datos (se muestran al usuario en español)."""
    def __init__(self, mensajes):
        if isinstance(mensajes, str):
            mensajes = [mensajes]
        self.mensajes = list(mensajes)
        super().__init__("; ".join(self.mensajes))


class NoAutenticado(Exception):
    pass


class ErrorAcceso(Exception):
    pass


class ErrorNoEncontrado(Exception):
    pass


class Peticion:
    def __init__(self, metodo, ruta, query, form, cookies, ip, sesion=None):
        self.metodo = metodo
        self.ruta = ruta
        self.query = query
        self.form = form
        self.cookies = cookies
        self.ip = ip
        self.sesion = sesion

    @property
    def usuario(self):
        return self.sesion.get("usuario") if self.sesion else None

    @property
    def es_admin(self):
        return bool(self.usuario and self.usuario["rol"] == "Administrador")

    def p(self, nombre, defecto=""):
        """Valor de un parámetro (formulario primero, luego query string)."""
        if nombre in self.form:
            return self.form[nombre].strip()
        return self.query.get(nombre, defecto).strip()

    def entero(self, nombre="id"):
        v = self.p(nombre)
        return int(v) if v.isdigit() and len(v) < 10 else None

    def flash(self, tipo, mensaje):
        if self.sesion is not None:
            self.sesion.setdefault("flash", []).append((tipo, mensaje))


class Respuesta:
    def __init__(self, cuerpo=b"", status=200, mime="text/html; charset=utf-8", cabeceras=None):
        self.status = status
        self.cuerpo = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        self.mime = mime
        self.cabeceras = list(cabeceras or [])
        self.cookies = []


def redirigir(url, status=303):
    r = Respuesta(b"", status)
    r.cabeceras.append(("Location", url))
    return r


def descarga(datos, nombre, mime):
    r = Respuesta(datos, 200, mime)
    r.cabeceras.append(("Content-Disposition", f'attachment; filename="{nombre}"'))
    return r


def parsear_query(cadena):
    return {k: v[0] for k, v in parse_qs(cadena, keep_blank_values=True).items()}
