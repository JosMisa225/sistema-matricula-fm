"""CRUD de Tutor y asignación muchos-a-muchos con estudiantes (datos personales por JOIN con Persona)."""
import json

from db.conexion import consultar, transaccion
from auth.seguridad import requiere_roles, ADMIN
from modulos.base import ErrorValidacion, Respuesta, redirigir
from modulos.comun import combo_parentesco, contar, grados, nombre_sql, obtener_o_404
from modulos.personas import (actualizar_persona, bloque_persona, borrar_persona_si_huerfana, campos_persona, leer_persona,
                              persistir_persona, resolver_persona, tarjeta_telefonos, valores_persona)
from modulos.util import Validador, like
from views.layout import (boton, campo_busqueda, csrf, e, errores_html, form_eliminar, form_filtros, opciones, pagina,
                          resultados, tabla, tarjeta, volver)


@requiere_roles(ADMIN)
def listar(req):
    q = req.p("q")
    where, params = "", []
    if q:
        where, params = f"WHERE p.DNI LIKE %s OR {nombre_sql('p')} LIKE %s", [like(q), like(q)]
    filas = consultar(
        f"""SELECT t.Id_tutor, p.DNI, {nombre_sql('p')} AS nombre, p.Sexo, t.Direccion_trabajo,
                   GROUP_CONCAT(DISTINCT tel.Num_telefono ORDER BY tel.Id_telefono SEPARATOR ', ') AS tels,
                   (SELECT COUNT(*) FROM Tutor_estudiante te WHERE te.Id_tutor=t.Id_tutor) AS alumnos
            FROM Tutor t JOIN Persona p ON p.Id_persona=t.Id_persona
            LEFT JOIN Telefono tel ON tel.Id_persona=p.Id_persona {where}
            GROUP BY t.Id_tutor, p.DNI, p.Primer_nombre, p.Segundo_nombre, p.Primer_apellido, p.Segundo_apellido, p.Sexo, t.Direccion_trabajo
            ORDER BY p.Primer_apellido, p.Primer_nombre LIMIT 300""", params)
    rows = [[e(f["DNI"]), e(f["nombre"]), e(f["Sexo"]), e(f["tels"] or "—"), e(f["Direccion_trabajo"] or "—"), e(f["alumnos"]),
             boton(f"/tutores/ver?id={f['Id_tutor']}", "Ver", "outline-primary", extra=" btn-sm") + " "
             + boton(f"/tutores/editar?id={f['Id_tutor']}", "Editar", "outline-secondary", extra=" btn-sm")] for f in filas]
    filtro = form_filtros(campo_busqueda(q, "DNI o nombre del tutor...", "col-md-6"))
    cuerpo = resultados(tabla(["DNI", "Nombre", "Sexo", "Teléfonos", "Dirección de trabajo", "Estudiantes", ""], rows, "No se encontraron tutores."))
    return pagina(req, "Tutores", tarjeta("Tutores / encargados", filtro + cuerpo, boton("/tutores/nuevo", "Nuevo tutor", "primary", "bi-plus-lg")))


@requiere_roles(ADMIN)
def api_estudiantes(req):
    """JSON para el buscador de la ficha del tutor: estudiantes de un grado (filtrables) que aún no tiene a su cargo."""
    gid, tid, q = req.entero("grado") or 0, req.entero("tutor") or 0, req.p("q")
    where, params = ["gs.Id_grado=%s", "e.Id_estudiante NOT IN (SELECT Id_estudiante FROM Tutor_estudiante WHERE Id_tutor=%s)"], [gid, tid]
    if q:
        where.append(f"(p.DNI LIKE %s OR {nombre_sql('p')} LIKE %s)"); params += [like(q), like(q)]
    filas = consultar(
        f"""SELECT e.Id_estudiante AS id, {nombre_sql('p')} AS nombre, p.DNI AS dni, g.Num_grado AS grado, s.Cod_seccion AS seccion
            FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante JOIN Grado_seccion gs ON gs.Id_grado_seccion=ma.Id_grado_seccion
            JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            WHERE {' AND '.join(where)} ORDER BY s.Cod_seccion, p.Primer_apellido, p.Primer_nombre LIMIT 50""", params)
    return Respuesta(json.dumps(filas, ensure_ascii=False), 200, "application/json; charset=utf-8")


@requiere_roles(ADMIN)
def api_tutores(req):
    """JSON para el buscador de tutor: tutores (filtrables por nombre/DNI) que aún no están vinculados al estudiante indicado."""
    eid, q = req.entero("estudiante") or 0, req.p("q")
    where, params = ["t.Id_tutor NOT IN (SELECT Id_tutor FROM Tutor_estudiante WHERE Id_estudiante=%s)"], [eid]
    if q:
        where.append(f"(p.DNI LIKE %s OR {nombre_sql('p')} LIKE %s)"); params += [like(q), like(q)]
    filas = consultar(
        f"""SELECT t.Id_tutor AS id, {nombre_sql('p')} AS nombre, p.DNI AS dni,
                   (SELECT GROUP_CONCAT(tel.Num_telefono ORDER BY tel.Id_telefono SEPARATOR ', ') FROM Telefono tel WHERE tel.Id_persona=p.Id_persona) AS tels
            FROM Tutor t JOIN Persona p ON p.Id_persona=t.Id_persona WHERE {' AND '.join(where)}
            ORDER BY p.Primer_apellido, p.Primer_nombre LIMIT 20""", params)
    return Respuesta(json.dumps(filas, ensure_ascii=False), 200, "application/json; charset=utf-8")


@requiere_roles(ADMIN)
def ver(req):
    tid = req.entero() or 0
    t = obtener_o_404(f"""SELECT t.*, p.DNI, p.Sexo, p.Direccion, p.Fecha_nacimiento, {nombre_sql('p')} AS nombre FROM Tutor t JOIN Persona p ON p.Id_persona=t.Id_persona
                          WHERE t.Id_tutor=%s""", (tid,), "tutor")
    datos = (f'<dl class="row mb-0"><dt class="col-sm-3">Nombre</dt><dd class="col-sm-9">{e(t["nombre"])}</dd>'
             f'<dt class="col-sm-3">DNI</dt><dd class="col-sm-9">{e(t["DNI"])}</dd>'
             f'<dt class="col-sm-3">Sexo</dt><dd class="col-sm-9">{e(t["Sexo"])}</dd>'
             f'<dt class="col-sm-3">Dirección</dt><dd class="col-sm-9">{e(t["Direccion"])}</dd>'
             f'<dt class="col-sm-3">Dirección de trabajo</dt><dd class="col-sm-9">{e(t["Direccion_trabajo"] or "—")}</dd></dl>')
    acciones = (boton(f"/tutores/editar?id={tid}", "Editar", "outline-primary", "bi-pencil", " btn-sm") + " "
                + form_eliminar(req, "/tutores/eliminar", {"id": tid}, "¿Eliminar a este tutor?"))
    alumnos = consultar(
        f"""SELECT e.Id_estudiante, te.Parentesco, {nombre_sql('p')} AS nombre, g.Num_grado, s.Cod_seccion, ma.Matriculado,
                   (SELECT COUNT(*) FROM Tutor_estudiante x WHERE x.Id_estudiante=e.Id_estudiante) AS ntutores
            FROM Tutor_estudiante te JOIN Estudiante e ON e.Id_estudiante=te.Id_estudiante JOIN Persona p ON p.Id_persona=e.Id_persona
            JOIN Matricula_actual ma ON ma.Id_estudiante=e.Id_estudiante JOIN Grado_seccion gs ON gs.Id_grado_seccion=ma.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            WHERE te.Id_tutor=%s ORDER BY g.Id_grado, s.Cod_seccion, p.Primer_apellido""", (tid,))
    rows = [[f'<a href="/estudiantes/ver?id={a["Id_estudiante"]}">{e(a["nombre"])}</a>', e(a["Parentesco"]), e(a["Num_grado"]), e(a["Cod_seccion"]),
             "Sí" if a["Matriculado"] else "No",
             (form_eliminar(req, "/vinculos/quitar", {"id_tutor": tid, "id_estudiante": a["Id_estudiante"], "volver": "tutor"}, "¿Desvincular a este estudiante?", "Desvincular")
              if a["ntutores"] > 1 else '<span class="text-muted small">Único tutor del estudiante</span>')] for a in alumnos]
    asignar = (f'<form method="post" action="/vinculos/agregar" id="asignar-est" data-tutor="{tid}" class="mt-3" autocomplete="off">{csrf(req)}'
               f'<input type="hidden" name="id_tutor" value="{tid}"><input type="hidden" name="volver" value="tutor"><input type="hidden" name="id_estudiante" id="as-id">'
               '<div class="fw-semibold mb-2">Asignar un estudiante</div><div class="row g-2">'
               f'<div class="col-md-3"><label class="form-label">1. Grado del estudiante</label><select class="form-select" id="as-grado">{opciones(grados(), None, "Seleccione el grado...")}</select></div>'
               '<div class="col-md-4"><label class="form-label">2. Buscar por nombre o DNI</label>'
               '<input class="form-control" type="search" id="as-buscar" placeholder="Escriba para filtrar la lista..." disabled></div>'
               f'<div class="col-md-3"><label class="form-label">3. Parentesco</label><select class="form-select" name="parentesco" required>{combo_parentesco()}</select></div></div>'
               '<div class="lista-busqueda mt-2" id="as-lista" hidden></div>'
               '<div class="d-flex align-items-center gap-3 mt-2"><button class="btn btn-primary" id="as-btn" disabled><i class="bi bi-person-plus me-1"></i>Asignar</button>'
               '<span class="text-muted" id="as-sel"></span></div></form>')
    return pagina(req, "Tutor", tarjeta("Tutor", datos, acciones) + tarjeta_telefonos(req, t["Id_persona"], f"/tutores/ver?id={tid}")
                  + tarjeta("Estudiantes a su cargo", tabla(["Estudiante", "Parentesco", "Grado", "Sección", "Matriculado", ""], rows, "Sin estudiantes asignados.") + asignar)
                  + volver("/tutores", "Volver a tutores"))


def _form_nuevo(req, val, errores=None):
    cont = tarjeta("Nuevo tutor", f"""{errores_html(errores)}<form method="post" action="/tutores/nuevo">{csrf(req)}
        {bloque_persona(val, True, True)}<hr>
        <div class="mb-3"><label class="form-label">Dirección de trabajo (opcional)</label>
        <input class="form-control" name="direccion_trabajo" value="{e(val.get('direccion_trabajo', ''))}" maxlength="200"></div>
        <button class="btn btn-primary">Guardar</button> {boton("/tutores", "Cancelar")}</form>""")
    return pagina(req, "Nuevo tutor", cont)


@requiere_roles(ADMIN)
def nuevo(req):
    if req.metodo == "GET":
        return _form_nuevo(req, {})
    try:
        v = Validador()
        r = resolver_persona(req, v, "adulto", "Tutor", tel_obligatorio=True, reutilizar=True)
        trabajo = v.texto(req.p("direccion_trabajo"), "La dirección de trabajo", False, 200)
        v.lanzar()
        with transaccion() as cur:
            pid = persistir_persona(cur, r)
            cur.execute("INSERT INTO Tutor (Id_persona, Direccion_trabajo) VALUES (%s,%s)", (pid, trabajo))
            tid = cur.lastrowid
        req.flash("ok", "Tutor registrado. Ahora puede asignarle estudiantes.")
        return redirigir(f"/tutores/ver?id={tid}")
    except ErrorValidacion as ex:
        return _form_nuevo(req, req.form, ex.mensajes)


@requiere_roles(ADMIN)
def editar(req):
    tid = req.entero() or 0
    t = obtener_o_404("SELECT t.*, p.* FROM Tutor t JOIN Persona p ON p.Id_persona=t.Id_persona WHERE t.Id_tutor=%s", (tid,), "tutor")
    pid = t["Id_persona"]

    def form(val, errores=None):
        cont = tarjeta("Editar tutor", f"""{errores_html(errores)}<form method="post" action="/tutores/editar">{csrf(req)}
            <input type="hidden" name="id" value="{tid}">{campos_persona(val, False)}<hr>
            <div class="mb-3"><label class="form-label">Dirección de trabajo (opcional)</label>
            <input class="form-control" name="direccion_trabajo" value="{e(val.get('direccion_trabajo', ''))}" maxlength="200"></div>
            <p class="form-text">Los teléfonos se administran en la ficha del tutor.</p>
            <button class="btn btn-primary">Guardar</button> {boton(f"/tutores/ver?id={tid}", "Cancelar")}</form>""")
        return pagina(req, "Editar tutor", cont)
    if req.metodo == "GET":
        return form(dict(valores_persona(t), direccion_trabajo=t["Direccion_trabajo"] or ""))
    try:
        v = Validador()
        d = leer_persona(req, v, "adulto", excluir_id=pid)
        trabajo = v.texto(req.p("direccion_trabajo"), "La dirección de trabajo", False, 200)
        v.lanzar()
        with transaccion() as cur:
            actualizar_persona(cur, pid, d)
            cur.execute("UPDATE Tutor SET Direccion_trabajo=%s WHERE Id_tutor=%s", (trabajo, tid))
        req.flash("ok", "Tutor actualizado.")
        return redirigir(f"/tutores/ver?id={tid}")
    except ErrorValidacion as ex:
        return form(req.form, ex.mensajes)


@requiere_roles(ADMIN)
def eliminar(req):
    tid = req.entero() or 0
    t = obtener_o_404("SELECT Id_persona FROM Tutor WHERE Id_tutor=%s", (tid,), "tutor")
    n = contar("SELECT COUNT(*) FROM Tutor_estudiante WHERE Id_tutor=%s", (tid,))
    if n:
        req.flash("error", f"No se puede eliminar al tutor: tiene {n} estudiante(s) asignado(s). Desvincúlelos primero.")
        return redirigir(f"/tutores/ver?id={tid}")
    with transaccion() as cur:
        cur.execute("DELETE FROM Tutor WHERE Id_tutor=%s", (tid,))
        borrar_persona_si_huerfana(cur, t["Id_persona"])
    req.flash("ok", "Tutor eliminado.")
    return redirigir("/tutores")


RUTAS = [
    ("GET", "/tutores", listar), ("GET", "/tutores/ver", ver), ("GET", "/api/estudiantes", api_estudiantes), ("GET", "/api/tutores", api_tutores),
    ("GET", "/tutores/nuevo", nuevo), ("POST", "/tutores/nuevo", nuevo),
    ("GET", "/tutores/editar", editar), ("POST", "/tutores/editar", editar),
    ("POST", "/tutores/eliminar", eliminar),
]
