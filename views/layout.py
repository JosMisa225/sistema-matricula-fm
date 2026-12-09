"""Plantilla base, menú por rol y helpers HTML (toda salida pasa por e())."""
import html
import json
import os
from datetime import date, datetime
from decimal import Decimal
from string import Template

from modulos.base import Respuesta

_BASE = Template(open(os.path.join(os.path.dirname(__file__), "base.html"), encoding="utf-8").read())


_ANON = Template("""<!DOCTYPE html><html lang="es" data-bs-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>$titulo</title><link rel="icon" href="/static/emblema.png"><link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<link href="/static/app.css" rel="stylesheet"></head><body><div class="login-pag"><div class="login-caja">$contenido</div></div></body></html>""")


def e(valor):
    """Escapa cualquier valor para HTML (XSS)."""
    return html.escape("" if valor is None else str(valor), quote=True)


def lps(v):
    return "L.\u00a0{:,.2f}".format(Decimal(v or 0))


def fmt_fecha(v):
    return v.strftime("%d/%m/%Y") if isinstance(v, (date, datetime)) else e(v or "")


def fmt_fechahora(v):
    return v.strftime("%d/%m/%Y %H:%M") if isinstance(v, datetime) else fmt_fecha(v)


def hoy_iso():
    return date.today().isoformat()


# (grupo, [(href, texto, icono, exacto, excluir)]) — "exacto": solo esa ruta; "excluir": rutas hijas que pertenecen a otro ítem
def _estructura(es_admin):
    inicio = [("/", "Inicio", "bi-grid-1x2", True, ())]
    registro = []
    if es_admin:   # primero el tutor/encargado y luego el estudiante: así se registra una matrícula
        registro.append(("/tutores", "Tutores", "bi-people", False, ()))
    registro.append(("/estudiantes", "Estudiantes", "bi-mortarboard", False, ()))
    grupos = [(None, inicio), ("Registro", registro)]
    if es_admin:
        grupos.append(("Académico", [("/grados", "Grados", "bi-collection", False, ()),
                                     ("/secciones", "Secciones", "bi-diagram-3", False, ()),
                                     ("/aulas", "Aulas", "bi-door-open", False, ()),
                                     ("/notas", "Calificaciones", "bi-journal-check", False, ("/notas/retrasadas",)),
                                     ("/notas/retrasadas", "Asignaturas retrasadas", "bi-arrow-repeat", False, ())]))
        grupos.append(("Cobros", [("/tipos-pago", "Tipos de pago", "bi-tags", False, ()),
                                  ("/cobros", "Programación de cobros", "bi-calendar-check", False, ())]))
    grupos.append(("Caja", [("/caja", "Cobrar en caja", "bi-cash-coin", False, ("/caja/historial",)),
                            ("/caja/historial", "Historial de caja", "bi-receipt", False, ())]))
    grupos.append(("Análisis", [("/reportes", "Reportes", "bi-bar-chart-line", False, ())]))
    if es_admin:
        grupos.append(("Administración", [("/anio-escolar", "Año escolar", "bi-calendar2-x", False, ()),
                                          ("/usuarios", "Usuarios", "bi-shield-lock", False, ())]))
    return grupos


def _activo(ruta, href, exacto, excluir):
    if exacto:
        return ruta == href
    if any(ruta == x or ruta.startswith(x + "/") for x in excluir):
        return False
    return ruta == href or ruta.startswith(href + "/")


def _nav(req):
    u = req.usuario
    if not u:
        return ""
    out = []
    for titulo, items in _estructura(u["rol"] == "Administrador"):
        if titulo:
            out.append(f'<div class="nav-grupo">{titulo}</div>')
        lis = []
        for href, texto, icono, exacto, excluir in items:
            act = _activo(req.ruta, href, exacto, excluir)
            clase = ' class="activo" aria-current="page"' if act else ""
            lis.append(f'<li><a href="{href}"{clase}><i class="bi {icono}"></i><span>{texto}</span></a></li>')
        out.append(f'<ul class="nav-lat">{"".join(lis)}</ul>')
    return f'<nav aria-label="Menú principal">{"".join(out)}</nav>'


def _usuario_top(req):
    u = req.usuario
    if not u:
        return ""
    return (f'<div class="usuario-top"><span class="nombre">{e(u["nombre"])}</span><span class="badge-rol">{e(u["rol"])}</span>'
            f'<form method="post" action="/logout" class="d-inline"><input type="hidden" name="csrf" value="{e(req.sesion["csrf"])}">'
            '<button class="btn btn-outline-secondary btn-sm"><i class="bi bi-box-arrow-right me-1"></i>Cerrar sesión</button></form></div>')


def _flash(req):
    if not req.sesion:
        return ""
    msgs, req.sesion["flash"] = req.sesion.get("flash", []), []
    clases = {"ok": "success", "error": "danger", "warn": "warning", "info": "info"}
    return "".join(
        f'<div class="alert alert-{clases.get(t, "info")} alert-dismissible fade show" role="alert">{e(m)}'
        '<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>' for t, m in msgs)


def pagina(req, titulo, contenido, status=200):
    if not req.usuario:   # sin sesión (p. ej. error 404 anónimo): página simple, sin menú
        cuerpo = _ANON.safe_substitute(titulo=e(titulo), contenido=contenido)
        return Respuesta(cuerpo, status)
    cuerpo = _BASE.safe_substitute(titulo=e(titulo), nav=_nav(req), usuario=_usuario_top(req), flash=_flash(req), contenido=contenido)
    return Respuesta(cuerpo, status)


def pagina_error(req, status, titulo, mensaje):
    cont = (f'<div class="card mx-auto" style="max-width:640px"><div class="card-body text-center py-5">'
            f'<h1 class="display-5 text-danger">{status}</h1><h4>{e(titulo)}</h4><p class="text-muted">{e(mensaje)}</p>'
            f'<a class="btn btn-primary" href="/">Volver al inicio</a></div></div>')
    return pagina(req, titulo, cont, status)


def boton(href, texto, clase="outline-secondary", icono=None, extra=""):
    """Enlace con aspecto de botón (todos los enlaces de acción del sistema usan este helper)."""
    ic = f'<i class="bi {icono} me-1"></i>' if icono else ""
    return f'<a class="btn btn-{clase}{extra}" href="{href}">{ic}{texto}</a>'


def volver(href, texto="Volver"):
    return f'<div class="mt-3 no-print">{boton(href, texto, "outline-secondary", "bi-arrow-left")}</div>'


def form_filtros(campos, limpiar=True):
    """Formulario de filtros: se aplican solos al escribir o cambiar un combo (sin botón Buscar)."""
    lim = ('<div class="col-auto"><button type="button" class="btn btn-outline-secondary" data-limpiar>'
           '<i class="bi bi-x-lg me-1"></i>Limpiar</button></div>') if limpiar else ""
    return f'<form class="row g-2 mb-3" data-auto autocomplete="off" role="search">{campos}{lim}</form>'


def campo_busqueda(q, placeholder, col="col-md-4"):
    return (f'<div class="{col}"><div class="input-group"><span class="input-group-text"><i class="bi bi-search"></i></span>'
            f'<input class="form-control" type="search" name="q" value="{e(q)}" placeholder="{e(placeholder)}"></div></div>')


def resultados(html):
    return f'<div id="resultados">{html}</div>'


def csrf(req):
    return f'<input type="hidden" name="csrf" value="{e(req.sesion["csrf"])}">'


def errores_html(errores):
    if not errores:
        return ""
    li = "".join(f"<li>{e(x)}</li>" for x in errores)
    return f'<div class="alert alert-danger"><strong>Revise los datos:</strong><ul class="mb-0">{li}</ul></div>'


def form_eliminar(req, accion, campos, mensaje, etiqueta="Eliminar"):
    ocultos = "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in campos.items())
    js = e("return confirm(" + json.dumps(mensaje) + ");")
    return (f'<form method="post" action="{accion}" class="d-inline" onsubmit="{js}">{csrf(req)}{ocultos}'
            f'<button class="btn btn-outline-danger btn-sm">{etiqueta}</button></form>')


def opciones(pares, seleccionado=None, vacio=None):
    """pares: iterable de (valor, texto)."""
    s = str(seleccionado) if seleccionado not in (None, "") else None
    out = [f'<option value="">{e(vacio)}</option>'] if vacio is not None else []
    for v, t in pares:
        sel = " selected" if s is not None and str(v) == s else ""
        out.append(f'<option value="{e(v)}"{sel}>{e(t)}</option>')
    return "".join(out)


def tarjeta(titulo, cuerpo, extra=""):
    return (f'<div class="card mb-3"><div class="card-header bg-white d-flex justify-content-between align-items-center">'
            f'<strong>{titulo}</strong>' + (f'<div class="d-flex flex-wrap gap-2 align-items-center">{extra}</div>' if extra else "")
            + f'</div><div class="card-body">{cuerpo}</div></div>')


def tabla(columnas, filas, vacio="Sin registros.", clases_fila=None):
    """columnas: lista de títulos; filas: lista de listas de HTML ya escapado."""
    if not filas:
        return f'<p class="text-muted mb-0">{e(vacio)}</p>'
    th = "".join(f"<th>{c}</th>" for c in columnas)
    trs = []
    for i, f in enumerate(filas):
        cl = f' class="{clases_fila[i]}"' if clases_fila and clases_fila[i] else ""
        trs.append(f"<tr{cl}>" + "".join(f"<td>{c}</td>" for c in f) + "</tr>")
    return f'<div class="table-responsive tabla-pag"><table class="table table-sm table-hover align-middle mb-0"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def badge_estado(estado, vencido=False):
    if estado == "Pagado":
        return '<span class="badge bg-success">Pagado</span>'
    if estado == "Anulado":
        return '<span class="badge bg-secondary">Anulado</span>'
    return '<span class="badge bg-danger">Vencido</span>' if vencido else '<span class="badge bg-warning text-dark">Pendiente</span>'
