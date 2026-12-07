"""Tres reportes gerenciales en pantalla + exportación a Excel (.xlsx) y CSV."""
import csv
import datetime
import io
from decimal import Decimal
from urllib.parse import urlencode

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from db.conexion import consultar
from auth.seguridad import requiere_roles, TODOS
from modulos.base import descarga
from modulos.comun import concepto, combos_filtro, grados, nombre_sql, secciones
from modulos.util import Validador, rango_fechas
from views.layout import boton, e, errores_html, fmt_fecha, fmt_fechahora, form_filtros, lps, pagina, resultados, tabla, tarjeta, volver

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# Un reporte = {"titulo", "archivo", "filtros", "tablas": [{nombre, columnas: [(titulo, tipo)], filas, totales, clases}]}
# tipos de columna: texto | dinero | fecha | fechahora | entero


def _aula_txt(grado, seccion):
    """Texto del filtro de grado/sección (ambos opcionales)."""
    g = dict(grados()).get(grado) if grado else None
    sc = dict(secciones()).get(seccion) if seccion else None
    if g and sc: return f"{g}, sección {sc}"
    if g: return f"{g}, todas las secciones"
    if sc: return f"todos los grados, sección {sc}"
    return "todos los grados y secciones"


def _filtro_aula(grado, seccion, where, params):
    if grado: where.append("gs.Id_grado = %s"); params.append(grado)
    if seccion: where.append("gs.Id_seccion = %s"); params.append(seccion)


def _reporte_ingresos(desde, hasta):
    filas = consultar(
        f"""SELECT t.Id_transaccion, t.Fecha_pago, {nombre_sql('p')} AS estudiante, g.Num_grado, s.Cod_seccion, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago,
                   COALESCE(NULLIF({nombre_sql('pu')}, ''), u.Nombre_usuario) AS cajero, t.Monto_abonado
            FROM Transaccion_pago t JOIN Detalle_pago d ON d.Id_detalle_pago=t.Id_detalle_pago JOIN Pago pg ON pg.Id_pago=d.Id_pago
            JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo JOIN Estudiante es ON es.Id_estudiante=d.Id_estudiante JOIN Persona p ON p.Id_persona=es.Id_persona
            JOIN Grado_seccion gs ON gs.Id_grado_seccion=pg.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            JOIN Usuario u ON u.Id_usuario=t.Id_usuario JOIN Persona pu ON pu.Id_persona=u.Id_persona
            WHERE t.Fecha_pago >= %s AND t.Fecha_pago < DATE_ADD(%s, INTERVAL 1 DAY)
            ORDER BY t.Fecha_pago""", (desde, hasta))
    total = sum((f["Monto_abonado"] for f in filas), Decimal(0))
    detalle = {
        "nombre": "Transacciones",
        "columnas": [("Transacción", "texto"), ("Fecha y hora", "fechahora"), ("Estudiante", "texto"), ("Grado", "texto"), ("Sección", "texto"),
                     ("Tipo de pago", "texto"), ("Descripción", "texto"), ("Cajero", "texto"), ("Monto abonado", "dinero")],
        "filas": [[f"REC-{f['Id_transaccion']:06d}", f["Fecha_pago"], f["estudiante"], f["Num_grado"], f["Cod_seccion"],
                   f["Tipo"], f["Desc_pago"], f["cajero"], f["Monto_abonado"]] for f in filas],
        "totales": ["TOTAL RECAUDADO", None, None, None, None, None, None, f"{len(filas)} transacciones", total],
    }
    por_tipo = {}
    for f in filas:
        n, m = por_tipo.get(f["Tipo"], (0, Decimal(0)))
        por_tipo[f["Tipo"]] = (n + 1, m + f["Monto_abonado"])
    resumen = {
        "nombre": "Resumen por concepto",
        "columnas": [("Concepto", "texto"), ("Transacciones", "entero"), ("Monto recaudado", "dinero")],
        "filas": [[k, n, m] for k, (n, m) in sorted(por_tipo.items(), key=lambda x: -x[1][1])],
        "totales": ["TOTAL", len(filas), total],
    }
    return {"titulo": "Ingresos percibidos por rango de fechas", "archivo": "ingresos",
            "filtros": f"Período: {desde.strftime('%d/%m/%Y')} al {hasta.strftime('%d/%m/%Y')}", "tablas": [detalle, resumen]}


def _reporte_morosidad(grado, seccion, solo_vencidos):
    hoy = datetime.date.today()
    where, params = ["d.Estado = 'Pendiente'"], []
    _filtro_aula(grado, seccion, where, params)
    if solo_vencidos:
        where.append("pg.Fecha_limite < %s"); params.append(hoy)
    filas = consultar(
        f"""SELECT g.Num_grado, s.Cod_seccion, p.DNI, {nombre_sql('p')} AS estudiante, tp.Descripcion AS Tipo, pg.Descripcion AS Desc_pago, pg.Fecha_limite, pg.Monto, pg.Cargo_adicional,
                   GREATEST(DATEDIFF(%s, pg.Fecha_limite), 0) AS dias,
                   (SELECT GROUP_CONCAT(DISTINCT {nombre_sql('pt')} SEPARATOR '; ') FROM Tutor_estudiante te JOIN Tutor t ON t.Id_tutor=te.Id_tutor
                      JOIN Persona pt ON pt.Id_persona=t.Id_persona WHERE te.Id_estudiante=es.Id_estudiante) AS tutores,
                   (SELECT GROUP_CONCAT(DISTINCT tel.Num_telefono SEPARATOR ', ') FROM Tutor_estudiante te JOIN Tutor t ON t.Id_tutor=te.Id_tutor
                      JOIN Telefono tel ON tel.Id_persona=t.Id_persona WHERE te.Id_estudiante=es.Id_estudiante) AS tels
            FROM Detalle_pago d JOIN Pago pg ON pg.Id_pago=d.Id_pago JOIN Tipos_pago tp ON tp.Id_tipo=pg.Id_tipo
            JOIN Estudiante es ON es.Id_estudiante=d.Id_estudiante JOIN Persona p ON p.Id_persona=es.Id_persona
            JOIN Grado_seccion gs ON gs.Id_grado_seccion=es.Id_grado_seccion JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            WHERE {' AND '.join(where)}
            ORDER BY g.Id_grado, s.Cod_seccion, p.Primer_apellido, pg.Fecha_limite""", [hoy] + params)
    for f in filas:   # el cargo adicional solo se suma si ya venció
        f["adeudado"] = f["Monto"] + (f["Cargo_adicional"] if f["dias"] > 0 else 0)
    total = sum((f["adeudado"] for f in filas), Decimal(0))
    vencido = sum((f["adeudado"] for f in filas if f["dias"] > 0), Decimal(0))
    detalle = {
        "nombre": "Morosidad",
        "columnas": [("Grado", "texto"), ("Sección", "texto"), ("DNI", "texto"), ("Estudiante", "texto"), ("Tipo de pago", "texto"), ("Descripción", "texto"), ("Fecha límite", "fecha"),
                     ("Días de atraso", "entero"), ("Situación", "texto"), ("Monto adeudado", "dinero"), ("Tutor(es)", "texto"), ("Teléfono(s) de contacto", "texto")],
        "filas": [[f["Num_grado"], f["Cod_seccion"], f["DNI"], f["estudiante"], f["Tipo"], f["Desc_pago"], f["Fecha_limite"], f["dias"],
                   "VENCIDO" if f["dias"] > 0 else "Por vencer", f["adeudado"], f["tutores"] or "—", f["tels"] or "—"] for f in filas],
        "totales": ["TOTAL CARTERA PENDIENTE", None, None, None, None, None, None, None, f"{len(filas)} cargos", total, None, None],
        "clases": ["table-danger" if f["dias"] > 0 else "" for f in filas],
    }
    resumen = {
        "nombre": "Resumen de cartera",
        "columnas": [("Indicador", "texto"), ("Monto", "dinero")],
        "filas": [["Cartera vencida (incluye cargo por mora)", vencido], ["Cartera por vencer", total - vencido]],
        "totales": ["TOTAL PENDIENTE", total],
    }
    filtros = ("Filtro: " + _aula_txt(grado, seccion) + (" · solo cargos vencidos" if solo_vencidos else "")
               + f" · al {hoy.strftime('%d/%m/%Y')}")
    return {"titulo": "Estudiantes con cobros pendientes (morosidad)", "archivo": "morosidad", "filtros": filtros, "tablas": [detalle, resumen]}


def _reporte_matricula(grado, seccion):
    w, params = [], []
    _filtro_aula(grado, seccion, w, params)
    cond = ("WHERE " + " AND ".join(w)) if w else ""
    resumen_f = consultar(
        f"""SELECT g.Num_grado, s.Cod_seccion, COALESCE(SUM(e.Matriculado = 1), 0) AS mat, COALESCE(SUM(e.Matriculado = 0), 0) AS nomat
            FROM Grado_seccion gs JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            LEFT JOIN Estudiante e ON e.Id_grado_seccion=gs.Id_grado_seccion {cond}
            GROUP BY gs.Id_grado_seccion, g.Id_grado, g.Num_grado, s.Cod_seccion ORDER BY g.Id_grado, s.Cod_seccion""", params)
    tm = sum(int(f["mat"]) for f in resumen_f)
    tn = sum(int(f["nomat"]) for f in resumen_f)
    resumen = {
        "nombre": "Resumen por aula",
        "columnas": [("Grado", "texto"), ("Sección", "texto"), ("Matriculados", "entero"), ("No matriculados", "entero")],
        "filas": [[f["Num_grado"], f["Cod_seccion"], int(f["mat"]), int(f["nomat"])] for f in resumen_f],
        "totales": ["TOTAL", None, tm, tn],
    }
    cond2 = ("AND " + " AND ".join(w)) if w else ""
    det = consultar(
        f"""SELECT g.Num_grado, s.Cod_seccion, p.DNI, {nombre_sql('p')} AS estudiante, p.Sexo, p.Fecha_nacimiento,
                   (SELECT GROUP_CONCAT(DISTINCT {nombre_sql('pt')} SEPARATOR '; ') FROM Tutor_estudiante te JOIN Tutor t ON t.Id_tutor=te.Id_tutor
                      JOIN Persona pt ON pt.Id_persona=t.Id_persona WHERE te.Id_estudiante=e.Id_estudiante) AS tutores,
                   (SELECT GROUP_CONCAT(DISTINCT tel.Num_telefono SEPARATOR ', ') FROM Tutor_estudiante te JOIN Tutor t ON t.Id_tutor=te.Id_tutor
                      JOIN Telefono tel ON tel.Id_persona=t.Id_persona WHERE te.Id_estudiante=e.Id_estudiante) AS tels
            FROM Estudiante e JOIN Persona p ON p.Id_persona=e.Id_persona JOIN Grado_seccion gs ON gs.Id_grado_seccion=e.Id_grado_seccion
            JOIN Grado g ON g.Id_grado=gs.Id_grado JOIN Seccion s ON s.Id_seccion=gs.Id_seccion
            WHERE e.Matriculado = 1 {cond2} ORDER BY g.Id_grado, s.Cod_seccion, p.Primer_apellido, p.Primer_nombre""", params)
    detalle = {
        "nombre": "Nómina detallada",
        "columnas": [("Grado", "texto"), ("Sección", "texto"), ("DNI", "texto"), ("Estudiante", "texto"), ("Sexo", "texto"),
                     ("Fecha de nacimiento", "fecha"), ("Tutor(es) vinculados", "texto"), ("Teléfono(s) del tutor", "texto")],
        "filas": [[f["Num_grado"], f["Cod_seccion"], f["DNI"], f["estudiante"], f["Sexo"], f["Fecha_nacimiento"], f["tutores"] or "Sin tutor", f["tels"] or "—"] for f in det],
        "totales": ["TOTAL MATRICULADOS", None, None, len(det), None, None, None, None],
    }
    return {"titulo": "Nómina de matrícula por grado y sección", "archivo": "matricula",
            "filtros": "Filtro: " + _aula_txt(grado, seccion) + f" · al {datetime.date.today().strftime('%d/%m/%Y')}",
            "tablas": [resumen, detalle]}


def _texto_celda(valor, tipo):
    if valor is None:
        return ""
    if tipo == "dinero":
        return lps(valor)
    if tipo == "fechahora":
        return fmt_fechahora(valor)
    if tipo == "fecha":
        return fmt_fecha(valor)
    return str(valor)


def _html_reporte(rep):
    partes = []
    for t in rep["tablas"]:
        cols = [c for c, _ in t["columnas"]]
        filas = [[e(_texto_celda(v, tp)) for v, (_, tp) in zip(f, t["columnas"])] for f in t["filas"]]
        if t.get("totales"):
            filas.append([f"<strong>{e(_texto_celda(v, tp))}</strong>" for v, (_, tp) in zip(t["totales"], t["columnas"])])
        clases = (t.get("clases") or [""] * len(t["filas"])) + (["table-secondary"] if t.get("totales") else [])
        partes.append(tarjeta(e(t["nombre"]), tabla(cols, filas, "Sin datos para los filtros seleccionados.", clases)))
    return "".join(partes)


def _csv_val(v, tp):
    if v is None: return ""
    if tp == "dinero": return f"{Decimal(v):.2f}"
    if tp == "fecha": return v.strftime("%Y-%m-%d")
    if tp == "fechahora": return v.strftime("%Y-%m-%d %H:%M:%S")
    return str(v)


def _a_csv(rep):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([rep["titulo"]]); w.writerow([rep["filtros"]])
    for t in rep["tablas"]:
        w.writerow([]); w.writerow([t["nombre"]]); w.writerow([c for c, _ in t["columnas"]])
        for f in t["filas"]:
            w.writerow([_csv_val(v, tp) for v, (_, tp) in zip(f, t["columnas"])])
        if t.get("totales"):
            w.writerow([_csv_val(v, tp) for v, (_, tp) in zip(t["totales"], t["columnas"])])
    return ("﻿" + buf.getvalue()).encode("utf-8")      # BOM: Excel abre los acentos correctamente


def _celda(c, v, tp):
    if v is None:
        return
    if tp == "dinero":
        c.value = float(v); c.number_format = '"L." #,##0.00'
    elif tp == "fecha":
        c.value = v; c.number_format = "DD/MM/YYYY"
    elif tp == "fechahora":
        c.value = v; c.number_format = "DD/MM/YYYY HH:MM"
    elif tp == "entero" and isinstance(v, (int, Decimal)):
        c.value = int(v); c.number_format = "0"
    else:
        c.value = v


def _a_xlsx(rep):
    wb = Workbook()
    wb.remove(wb.active)
    azul = PatternFill("solid", fgColor="1F4E79")
    gris = PatternFill("solid", fgColor="D9E1F2")
    borde = Side(style="thin", color="999999")
    for t in rep["tablas"]:
        ws = wb.create_sheet(t["nombre"][:31])
        ncol = len(t["columnas"])
        ws["A1"] = 'Centro Educativo Privado "Francisco Morazán" · ' + rep["titulo"]
        ws["A1"].font = Font(bold=True, size=14, color="1F4E79")
        ws["A2"] = rep["filtros"] + f" · Generado: {datetime.datetime.now():%d/%m/%Y %H:%M}"
        ws["A2"].font = Font(italic=True, color="555555")
        fila0 = 4
        for j, (titulo, _) in enumerate(t["columnas"], 1):
            c = ws.cell(row=fila0, column=j, value=titulo)
            c.font = Font(bold=True, color="FFFFFF"); c.fill = azul
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        r = fila0
        for f in t["filas"]:
            r += 1
            for j, (v, (_, tp)) in enumerate(zip(f, t["columnas"]), 1):
                _celda(ws.cell(row=r, column=j), v, tp)
        if t.get("totales"):
            r += 1
            for j, (v, (_, tp)) in enumerate(zip(t["totales"], t["columnas"]), 1):
                c = ws.cell(row=r, column=j)
                _celda(c, v, tp)
                c.font = Font(bold=True); c.fill = gris; c.border = Border(top=borde, bottom=borde)
        for j in range(1, ncol + 1):
            ancho = max(len(str(ws.cell(row=i, column=j).value or "")) for i in range(fila0, r + 1))
            ws.column_dimensions[get_column_letter(j)].width = min(max(ancho + 3, 12), 48)
        ws.freeze_panes = ws.cell(row=fila0 + 1, column=1)
        if t["filas"]:
            ws.auto_filter.ref = f"A{fila0}:{get_column_letter(ncol)}{fila0 + len(t['filas'])}"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _entregar(req, rep, titulo_pagina, filtros_html):
    formato = req.p("formato")
    sello = datetime.date.today().isoformat()
    if formato == "xlsx":
        return descarga(_a_xlsx(rep), f"reporte_{rep['archivo']}_{sello}.xlsx", MIME_XLSX)
    if formato == "csv":
        return descarga(_a_csv(rep), f"reporte_{rep['archivo']}_{sello}.csv", "text/csv; charset=utf-8")
    qs = e(urlencode({k: v for k, v in req.query.items() if k != "formato"}))
    sep = "&amp;" if qs else ""
    botones = (f'<div class="mb-3 no-print">{boton(f"{req.ruta}?{qs}{sep}formato=xlsx", "Descargar Excel (.xlsx)", "success", "bi-file-earmark-spreadsheet")} '
               f'{boton(f"{req.ruta}?{qs}{sep}formato=csv", "Descargar CSV", "outline-success", "bi-filetype-csv")} '
               f'{boton("/reportes", "Reportes", "outline-secondary", "bi-arrow-left")}</div>')
    return pagina(req, titulo_pagina, f'<h4>{e(rep["titulo"])}</h4>' + filtros_html
                  + resultados(f'<p class="text-muted">{e(rep["filtros"])}</p>' + botones + _html_reporte(rep)))


@requiere_roles(*TODOS)
def indice(req):
    def caja(titulo, texto, href):
        return (f'<div class="col-md-4"><div class="card h-100"><div class="card-body"><h5>{titulo}</h5><p class="text-muted">{texto}</p>'
                f'{boton(href, "Abrir reporte", "primary", "bi-box-arrow-up-right")}</div></div></div>')
    cont = ('<h4 class="mb-3">Reportes gerenciales</h4><div class="row g-3">'
            + caja("1. Ingresos percibidos", "Recaudación por rango de fechas: transacciones, concepto, cajero y total.", "/reportes/ingresos")
            + caja("2. Morosidad", "Estudiantes con cobros pendientes, cargos vencidos y contacto del tutor.", "/reportes/morosidad")
            + caja("3. Nómina de matrícula", "Alumnos matriculados por grado y sección con sus tutores.", "/reportes/matricula") + "</div>")
    return pagina(req, "Reportes", cont)


@requiere_roles(*TODOS)
def ingresos(req):
    hoy = datetime.date.today()
    desde_txt = req.query.get("fecha_inicio", hoy.replace(day=1).isoformat()).strip()
    hasta_txt = req.query.get("fecha_fin", hoy.isoformat()).strip()
    v = Validador()
    desde = v.fecha(desde_txt, "La fecha de inicio", permitir_futura=True)
    hasta = v.fecha(hasta_txt, "La fecha final", permitir_futura=True)
    rango_fechas(v, desde, hasta, "la fecha de inicio", "La fecha final")
    form = form_filtros(f'<div class="col-md-2"><label class="form-label small">Fecha inicio</label><input type="date" class="form-control" name="fecha_inicio" value="{e(desde_txt)}" required></div>'
                        f'<div class="col-md-2"><label class="form-label small">Fecha fin</label><input type="date" class="form-control" name="fecha_fin" value="{e(hasta_txt)}" required></div>',
                        limpiar=False)
    if v.errores:
        return pagina(req, "Ingresos", '<h4>Ingresos percibidos por rango de fechas</h4>' + form + resultados(errores_html(v.errores)) + volver("/reportes", "Reportes"), 400)
    return _entregar(req, _reporte_ingresos(desde, hasta), "Reporte de ingresos", form)


def _id(req, nombre):
    v = req.p(nombre)
    return int(v) if v.isdigit() and len(v) < 10 else None


@requiere_roles(*TODOS)
def morosidad(req):
    g, sc = _id(req, "grado"), _id(req, "seccion")
    solo = req.p("solo_vencidos") == "1"
    rep = _reporte_morosidad(g, sc, solo)
    form = form_filtros(combos_filtro(g or "", sc or "", "col-md-3")
                        + f'<div class="col-md-3 d-flex align-items-center"><div class="form-check"><input class="form-check-input" type="checkbox" name="solo_vencidos" value="1" id="sv" {"checked" if solo else ""}>'
                          '<label class="form-check-label" for="sv">Solo cargos vencidos</label></div></div>')
    return _entregar(req, rep, "Reporte de morosidad", form)


@requiere_roles(*TODOS)
def matricula(req):
    g, sc = _id(req, "grado"), _id(req, "seccion")
    form = form_filtros(combos_filtro(g or "", sc or "", "col-md-3"))
    return _entregar(req, _reporte_matricula(g, sc), "Nómina de matrícula", form)


RUTAS = [("GET", "/reportes", indice), ("GET", "/reportes/ingresos", ingresos), ("GET", "/reportes/morosidad", morosidad), ("GET", "/reportes/matricula", matricula)]
