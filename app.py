"""Punto de entrada del Sistema de Control de Matrícula y Pagos.

    python app.py
Servidor HTTP con la librería estándar (http.server): sin Flask/Django/FastAPI.
"""
import hmac
import mimetypes
import os
import sys
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

import pymysql

from auth import seguridad
from config import SERVER_HOST, SERVER_PORT
from db import conexion
from modulos import anio, caja, catalogo, cobros, estudiantes, inicio, notas, personas, reportes, tutores, usuarios
from modulos.base import (ErrorAcceso, ErrorNoEncontrado, ErrorValidacion, NoAutenticado, Peticion,
                          Respuesta, parsear_query, redirigir)
from views.layout import pagina_error

MAX_BODY = 1_000_000
DIR_STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
TIPOS_STATIC = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon"}


def servir_static(ruta):
    """Archivos de /static (css, js, imágenes). Solo nombres simples dentro de la carpeta static."""
    nombre = ruta[len("/static/"):]
    ext = os.path.splitext(nombre)[1].lower()
    if not nombre or "/" in nombre or "\\" in nombre or nombre.startswith(".") or ext not in TIPOS_STATIC:
        return Respuesta("No encontrado", 404, "text/plain; charset=utf-8")
    archivo = os.path.join(DIR_STATIC, nombre)
    if not os.path.isfile(archivo):
        return Respuesta("No encontrado", 404, "text/plain; charset=utf-8")
    with open(archivo, "rb") as f:
        r = Respuesta(f.read(), 200, TIPOS_STATIC[ext])
    r.cabeceras.append(("Cache-Control", "no-cache"))
    return r

# ------------------------------------------------------------ enrutador
RUTAS = {}
for modulo in (inicio, personas, catalogo, estudiantes, tutores, usuarios, cobros, caja, reportes, anio, notas):
    for metodo, ruta, fn in modulo.RUTAS:
        RUTAS[(metodo, ruta)] = fn
RUTAS_PUBLICAS = {"/login"}
RUTAS_EXISTENTES = {r for (_, r) in RUTAS}


def mensaje_integridad(ex):
    codigo = ex.args[0] if ex.args else 0
    if codigo == 1062:
        return "Ya existe un registro con ese valor (dato duplicado). Verifique DNI, usuario, aula o asignación."
    if codigo == 1451:
        return "No se puede eliminar o modificar: existen registros que dependen de este dato."
    if codigo == 1452:
        return "Referencia inválida: el registro relacionado no existe."
    if codigo == 3819:
        return "Los datos no cumplen una regla de integridad de la base de datos."
    return "La base de datos rechazó la operación por integridad de datos."


class Manejador(BaseHTTPRequestHandler):
    server_version = "FMServer/1.0"
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self._atender("GET")

    def do_POST(self):
        self._atender("POST")

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def _atender(self, metodo):
        req = None
        try:
            ruta, _, qs = self.path.partition("?")
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            cookies = {k: m.value for k, m in cookies.items()}
            form = {}
            if metodo == "POST":
                largo = int(self.headers.get("Content-Length") or 0)
                if largo > MAX_BODY:
                    return self._enviar(Respuesta("Solicitud demasiado grande", 413, "text/plain; charset=utf-8"))
                datos = self.rfile.read(largo).decode("utf-8", errors="replace")
                form = parsear_query(datos)
            req = Peticion(metodo, ruta, parsear_query(qs), form, cookies, self.client_address[0],
                           seguridad.obtener_sesion(cookies.get(seguridad.COOKIE)))
            if metodo == "GET" and ruta.startswith("/static/"):
                return self._enviar(servir_static(ruta))
            if ruta == "/favicon.ico":
                return self._enviar(Respuesta(b"", 204))
            fn = RUTAS.get((metodo, ruta))
            if fn is None:
                if ruta in RUTAS_EXISTENTES:
                    return self._enviar(self._error(req, 405, "Método no permitido", "Esta dirección no admite esa operación."))
                return self._enviar(self._error(req, 404, "Página no encontrada", "La dirección solicitada no existe."))
            if ruta not in RUTAS_PUBLICAS and metodo == "POST" and req.sesion:
                if not hmac.compare_digest(form.get("csrf", ""), req.sesion["csrf"]):
                    return self._enviar(self._error(req, 403, "Solicitud no válida",
                                                    "El formulario expiró o no es válido. Vuelva a cargar la página e intente de nuevo."))
            self._enviar(self._ejecutar(fn, req))
        except Exception:   # último recurso: el servidor nunca debe caerse
            traceback.print_exc()
            try:
                self._enviar(self._error(req, 500, "Error interno", "Ocurrió un error inesperado. La operación no se completó."))
            except Exception:
                pass

    def _ejecutar(self, fn, req):
        try:
            return fn(req)
        except NoAutenticado:
            return redirigir("/login")
        except ErrorAcceso as ex:
            return self._error(req, 403, "Acceso denegado", str(ex) or "No tiene permiso para esta operación.")
        except ErrorNoEncontrado as ex:
            return self._error(req, 404, "No encontrado", str(ex))
        except ErrorValidacion as ex:
            req.flash("error", " ".join(ex.mensajes))
            return redirigir(self._volver_a())
        except pymysql.err.IntegrityError as ex:
            req.flash("error", mensaje_integridad(ex))
            return redirigir(self._volver_a())
        except (pymysql.err.OperationalError, pymysql.err.InterfaceError) as ex:
            traceback.print_exc()
            codigo = ex.args[0] if ex.args and isinstance(ex.args[0], int) else 0
            if codigo not in (0, 1040, 1045, 2002, 2003, 2006, 2013, 2055):   # no es de conexión: columna/tabla inexistente, etc.
                return self._error(req, 500, "Error de base de datos", "La base de datos no coincide con la versión del sistema (vuelva a crear la base con 01_ddl_v2.sql y 02_dml_v2.sql). Revise el mensaje en la ventana de PowerShell.")
            return self._error(req, 503, "Base de datos no disponible", "No se pudo comunicar con MySQL. Verifique que el servicio esté activo.")
        except pymysql.err.MySQLError:
            traceback.print_exc()
            return self._error(req, 500, "Error de base de datos", "La base de datos no pudo completar la operación.")

    def _volver_a(self):
        ref, host = self.headers.get("Referer", ""), self.headers.get("Host", "")
        if ref and ("//" + host) in ref:
            return "/" + ref.split("//" + host, 1)[1].lstrip("/")
        return "/"

    def _error(self, req, status, titulo, mensaje):
        if req is None:
            return Respuesta(f"<h1>{status}</h1><p>{titulo}</p>", status)
        return pagina_error(req, status, titulo, mensaje)

    def _enviar(self, r):
        self.send_response(r.status)
        self.send_header("Content-Type", r.mime)
        self.send_header("Content-Length", str(len(r.cuerpo)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        if not any(k == "Cache-Control" for k, _ in r.cabeceras):
            self.send_header("Cache-Control", "no-store")
        for k, v in r.cabeceras:
            self.send_header(k, v)
        for c in r.cookies:
            self.send_header("Set-Cookie", c)
        self.end_headers()
        if r.status not in (204, 304):
            self.wfile.write(r.cuerpo)


class Servidor(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    try:
        conexion.probar_conexion()
    except Exception as ex:
        print("\nNO SE PUDO CONECTAR A MYSQL:", ex)
        print("Revise config.py (host, usuario, contraseña) y que 01_ddl_v2.sql y 02_dml_v2.sql estén importados.")
        sys.exit(1)
    srv = Servidor((SERVER_HOST, SERVER_PORT), Manejador)
    print(f"Sistema de Matrícula y Pagos en http://{SERVER_HOST}:{SERVER_PORT}  (Ctrl+C para detener)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
