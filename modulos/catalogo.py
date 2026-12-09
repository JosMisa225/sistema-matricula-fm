"""Catálogo académico (Grado, Seccion, Grado_seccion) y Tipos_pago."""
from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import ErrorValidacion, redirigir
import re
import unicodedata

from modulos.comun import contar, obtener_o_404
from modulos.util import Validador
from views.layout import csrf, e, errores_html, form_eliminar, opciones, pagina, tabla, tarjeta, boton

CATALOGOS = {
    "grados": dict(tabla="Grado", pk="Id_grado", col="Num_grado", maximo=40, singular="grado", titulo="Grados", base="/grados",
                   etiqueta="Nombre del grado", ejemplo="Séptimo Grado", dependencias=[("Grado_seccion", "Id_grado", "aulas (grado y sección)")]),
    "secciones": dict(tabla="Seccion", pk="Id_seccion", col="Cod_seccion", maximo=15, singular="sección", titulo="Secciones", base="/secciones",
                      etiqueta="Código de sección", ejemplo="SEC-A", dependencias=[("Grado_seccion", "Id_seccion", "aulas (grado y sección)")]),
    "tipos-pago": dict(tabla="Tipos_pago", pk="Id_tipo", col="Descripcion", maximo=80, singular="tipo de pago", titulo="Tipos de pago", base="/tipos-pago",
                       etiqueta="Concepto de cobro", ejemplo="Matrícula", dependencias=[("Pago", "Id_tipo", "cobros programados")]),
}


ORDINALES = ["Primer", "Segundo", "Tercer", "Cuarto", "Quinto", "Sexto", "Séptimo", "Octavo", "Noveno", "Décimo", "Undécimo", "Duodécimo"]


def _sin_tildes(t):
    return "".join(ch for ch in unicodedata.normalize("NFD", t) if unicodedata.category(ch) != "Mn")


def normalizar_grado(texto):
    """«primer grado», «PRIMER  GRADO», «sexto» -> «Primer Grado». None si no es un grado válido (Primer a Duodécimo)."""
    t = _sin_tildes(" ".join((texto or "").split())).lower()
    t = re.sub(r"\s*grado$", "", t)
    for o in ORDINALES:
        if t == _sin_tildes(o).lower() or (o == "Primer" and t == "primero") or (o == "Tercer" and t == "tercero"):
            return f"{o} Grado"
    return None


def normalizar_seccion(texto):
    """«a», «SEC-a», «sec a» -> «SEC-A». None si no es una sección válida (una letra A-Z)."""
    m = re.fullmatch(r"(?:sec[\s-]*)?([a-z])", (texto or "").strip(), re.IGNORECASE)
    return f"SEC-{m.group(1).upper()}" if m else None


def _cfg(ruta):
    return CATALOGOS[ruta.split("/")[1]]


def _listar(req, c, errores=None, valor=""):
    filas = consultar(f"SELECT {c['pk']} AS id, {c['col']} AS nombre FROM {c['tabla']} ORDER BY {c['pk']}")
    base = c["base"]
    rows = [[e(f["id"]), e(f["nombre"]),
             f'<a class="btn btn-outline-primary btn-sm" href="{base}/editar?id={f["id"]}">Editar</a> '
             + form_eliminar(req, f"{base}/eliminar", {"id": f["id"]}, f"¿Eliminar {c['singular']} «{f['nombre']}»?")] for f in filas]
    alta = (f'<form method="post" action="{base}/nuevo" class="row g-2 mb-3">{csrf(req)}'
            f'<div class="col-md-5"><input class="form-control" name="valor" value="{e(valor)}" required maxlength="{c["maximo"]}" '
            f'placeholder="{e(c["etiqueta"])} (ej. {e(c["ejemplo"])})"></div>'
            f'<div class="col-auto"><button class="btn btn-primary">+ Agregar {c["singular"]}</button></div></form>')
    return pagina(req, c["titulo"], errores_html(errores) + tarjeta(c["titulo"], alta + tabla(["ID", c["etiqueta"], ""], rows)))


def _validar(c, valor, excluir=0):
    v = Validador()
    val = v.texto(valor, c["etiqueta"], True, c["maximo"])
    if val and c["tabla"] == "Grado":
        n = normalizar_grado(val)
        if not n:
            v.error("El grado debe tener el formato «Primer Grado», «Segundo Grado», … (de Primer a Duodécimo Grado). No se aceptan números ni otros textos.")
        val = n or val
    elif val and c["tabla"] == "Seccion":
        n = normalizar_seccion(val)
        if not n:
            v.error("La sección debe tener el formato «SEC-A», «SEC-B», … (una sola letra de la A a la Z).")
        val = n or val
    elif val and c["tabla"] == "Tipos_pago":
        if not any(ch.isalpha() for ch in val) or len(val) < 3:
            v.error("El concepto debe tener al menos 3 caracteres e incluir letras (ej. «Mensualidad»); no puede ser solo números o símbolos.")
    if val and contar(f"SELECT COUNT(*) FROM {c['tabla']} WHERE {c['col']}=%s AND {c['pk']}<>%s", (val, excluir)):
        v.error(f"Ya existe un registro de {c['singular']} llamado «{val}».")
    v.lanzar()
    return val


@requiere_roles(ADMIN)
def listar(req):
    return _listar(req, _cfg(req.ruta))


@requiere_roles(ADMIN)
def nuevo(req):
    c = _cfg(req.ruta)
    try:
        val = _validar(c, req.p("valor"))
        with transaccion() as cur:
            cur.execute(f"INSERT INTO {c['tabla']} ({c['col']}) VALUES (%s)", (val,))
        req.flash("ok", f"Registro de {c['singular']} guardado.")
        return redirigir(c["base"])
    except ErrorValidacion as ex:
        return _listar(req, c, ex.mensajes, req.p("valor"))


@requiere_roles(ADMIN)
def editar(req):
    c = _cfg(req.ruta)
    base = c["base"]
    rid = req.entero() or 0
    fila = obtener_o_404(f"SELECT {c['pk']} AS id, {c['col']} AS nombre FROM {c['tabla']} WHERE {c['pk']}=%s", (rid,), c["singular"])

    def form(val, errores=None):
        cont = tarjeta(f"Editar {c['singular']}", f'{errores_html(errores)}<form method="post" action="{req.ruta}">{csrf(req)}'
                       f'<input type="hidden" name="id" value="{rid}"><div class="mb-3"><label class="form-label">{e(c["etiqueta"])}</label>'
                       f'<input class="form-control" name="valor" value="{e(val)}" required maxlength="{c["maximo"]}"></div>'
                       f'<button class="btn btn-primary">Guardar</button> {boton(base, "Cancelar")}</form>')
        return pagina(req, f"Editar {c['singular']}", cont)
    if req.metodo == "GET":
        return form(fila["nombre"])
    try:
        val = _validar(c, req.p("valor"), rid)
        with transaccion() as cur:
            cur.execute(f"UPDATE {c['tabla']} SET {c['col']}=%s WHERE {c['pk']}=%s", (val, rid))
        req.flash("ok", f"Registro de {c['singular']} actualizado.")
        return redirigir(base)
    except ErrorValidacion as ex:
        return form(req.p("valor"), ex.mensajes)


@requiere_roles(ADMIN)
def eliminar(req):
    c = _cfg(req.ruta)
    base = c["base"]
    rid = req.entero() or 0
    fila = obtener_o_404(f"SELECT {c['col']} AS nombre FROM {c['tabla']} WHERE {c['pk']}=%s", (rid,), c["singular"])
    for tabla_dep, fk, texto in c["dependencias"]:
        n = contar(f"SELECT COUNT(*) FROM {tabla_dep} WHERE {fk}=%s", (rid,))
        if n:
            req.flash("error", f"No se puede eliminar «{fila['nombre']}»: está usado en {n} {texto}. Elimine o reasigne esos registros primero.")
            return redirigir(base)
    with transaccion() as cur:
        cur.execute(f"DELETE FROM {c['tabla']} WHERE {c['pk']}=%s", (rid,))
    req.flash("ok", f"Registro de {c['singular']} eliminado.")
    return redirigir(base)


# ------------------------------------------------------------------ aulas
def _pares():
    g = [(r["Id_grado"], r["Num_grado"]) for r in consultar("SELECT Id_grado, Num_grado FROM Grado ORDER BY Id_grado")]
    s = [(r["Id_seccion"], r["Cod_seccion"]) for r in consultar("SELECT Id_seccion, Cod_seccion FROM Seccion ORDER BY Cod_seccion")]
    return g, s


def _aulas_pagina(req, errores=None, val=None):
    val = val or {}
    g, s = _pares()
    filas = consultar(
        """SELECT gs.Id_grado_seccion AS id, g.Num_grado, s.Cod_seccion,
                  (SELECT COUNT(*) FROM Matricula_actual ma WHERE ma.Id_grado_seccion=gs.Id_grado_seccion AND ma.Matriculado=1) AS alumnos,
                  (SELECT COUNT(*) FROM Pago p WHERE p.Id_grado_seccion=gs.Id_grado_seccion) AS cobros
           FROM Grado_seccion gs JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
           ORDER BY g.Id_grado, s.Cod_seccion""")
    rows = [[e(f["Num_grado"]), e(f["Cod_seccion"]), e(f["alumnos"]), e(f["cobros"]),
             f'<a class="btn btn-outline-primary btn-sm" href="/aulas/editar?id={f["id"]}">Editar</a> '
             + form_eliminar(req, "/aulas/eliminar", {"id": f["id"]}, f"¿Eliminar el aula {f['Num_grado']} - {f['Cod_seccion']}?")] for f in filas]
    alta = (f'<form method="post" action="/aulas/nueva" class="row g-2 mb-3">{csrf(req)}'
            f'<div class="col-md-4"><select class="form-select" name="id_grado" required>{opciones(g, val.get("id_grado"), "Grado...")}</select></div>'
            f'<div class="col-md-3"><select class="form-select" name="id_seccion" required>{opciones(s, val.get("id_seccion"), "Sección...")}</select></div>'
            '<div class="col-auto"><button class="btn btn-primary">+ Habilitar aula</button></div></form>')
    return pagina(req, "Aulas", errores_html(errores) + tarjeta("Grado y sección (aulas habilitadas)", alta +
                  tabla(["Grado", "Sección", "Alumnos matriculados", "Cobros programados", ""], rows)))


def _validar_aula(req, excluir=0):
    v = Validador()
    g, s = v.id(req.p("id_grado"), "un grado"), v.id(req.p("id_seccion"), "una sección")
    if g and s:
        if not contar("SELECT COUNT(*) FROM Grado WHERE Id_grado=%s", (g,)) or not contar("SELECT COUNT(*) FROM Seccion WHERE Id_seccion=%s", (s,)):
            v.error("El grado o la sección seleccionados no existen.")
        elif contar("SELECT COUNT(*) FROM Grado_seccion WHERE Id_grado=%s AND Id_seccion=%s AND Id_grado_seccion<>%s", (g, s, excluir)):
            v.error("Esa combinación de grado y sección ya existe.")
    v.lanzar()
    return g, s


@requiere_roles(ADMIN)
def aulas_listar(req):
    return _aulas_pagina(req)


@requiere_roles(ADMIN)
def aulas_nueva(req):
    try:
        g, s = _validar_aula(req)
        with transaccion() as cur:
            cur.execute("INSERT INTO Grado_seccion (Id_grado, Id_seccion) VALUES (%s,%s)", (g, s))
        req.flash("ok", "Aula habilitada.")
        return redirigir("/aulas")
    except ErrorValidacion as ex:
        return _aulas_pagina(req, ex.mensajes, req.form)


@requiere_roles(ADMIN)
def aulas_editar(req):
    aid = req.entero() or 0
    fila = obtener_o_404("SELECT * FROM Grado_seccion WHERE Id_grado_seccion=%s", (aid,), "aula")
    g, s = _pares()

    def form(val, errores=None):
        cont = tarjeta("Editar aula", f'{errores_html(errores)}<form method="post" action="/aulas/editar">{csrf(req)}<input type="hidden" name="id" value="{aid}">'
                       f'<div class="row g-3"><div class="col-md-5"><label class="form-label">Grado</label><select class="form-select" name="id_grado" required>{opciones(g, val["id_grado"])}</select></div>'
                       f'<div class="col-md-4"><label class="form-label">Sección</label><select class="form-select" name="id_seccion" required>{opciones(s, val["id_seccion"])}</select></div></div>'
                       '<div class="mt-3"><button class="btn btn-primary">Guardar</button> ' + boton("/aulas", "Cancelar") + '</div></form>')
        return pagina(req, "Editar aula", cont)
    if req.metodo == "GET":
        return form({"id_grado": fila["Id_grado"], "id_seccion": fila["Id_seccion"]})
    try:
        gg, ss = _validar_aula(req, aid)
        with transaccion() as cur:
            cur.execute("UPDATE Grado_seccion SET Id_grado=%s, Id_seccion=%s WHERE Id_grado_seccion=%s", (gg, ss, aid))
        req.flash("ok", "Aula actualizada.")
        return redirigir("/aulas")
    except ErrorValidacion as ex:
        return form({"id_grado": req.p("id_grado"), "id_seccion": req.p("id_seccion")}, ex.mensajes)


@requiere_roles(ADMIN)
def aulas_eliminar(req):
    aid = req.entero() or 0
    obtener_o_404("SELECT 1 FROM Grado_seccion WHERE Id_grado_seccion=%s", (aid,), "aula")
    est = contar("SELECT COUNT(*) FROM Matricula WHERE Id_grado_seccion=%s", (aid,))
    pag = contar("SELECT COUNT(*) FROM Pago WHERE Id_grado_seccion=%s", (aid,))
    if est or pag:
        partes = []
        if est: partes.append(f"{est} matrícula(s)")
        if pag: partes.append(f"{pag} cobro(s) programado(s)")
        req.flash("error", "No se puede eliminar el aula: tiene " + " y ".join(partes) + " asociados.")
        return redirigir("/aulas")
    with transaccion() as cur:
        cur.execute("DELETE FROM Grado_seccion WHERE Id_grado_seccion=%s", (aid,))
    req.flash("ok", "Aula eliminada.")
    return redirigir("/aulas")


RUTAS = []
for _p in ("grados", "secciones", "tipos-pago"):
    RUTAS += [("GET", f"/{_p}", listar), ("POST", f"/{_p}/nuevo", nuevo), ("GET", f"/{_p}/editar", editar),
              ("POST", f"/{_p}/editar", editar), ("POST", f"/{_p}/eliminar", eliminar)]
RUTAS += [("GET", "/aulas", aulas_listar), ("POST", "/aulas/nueva", aulas_nueva), ("GET", "/aulas/editar", aulas_editar),
          ("POST", "/aulas/editar", aulas_editar), ("POST", "/aulas/eliminar", aulas_eliminar)]
