/* Comportamiento de la interfaz: menú lateral, filtros automáticos y widgets. */
(function () {
  'use strict';
  var H = document.documentElement;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------- tablas paginadas: más de 15 filas -> páginas de 15 con botones ---------- */
  var POR_PAGINA = 15;
  function iniciarPaginas(raiz) {
    $$('.tabla-pag', raiz || document).forEach(function (cont) {
      var tb = $('tbody', cont);
      if (!tb || cont.getAttribute('data-pag') === '1') return;
      var filas = Array.prototype.slice.call(tb.rows);
      if (filas.length <= POR_PAGINA) return;
      cont.setAttribute('data-pag', '1');
      var total = Math.ceil(filas.length / POR_PAGINA), actual = 1;
      var nav = document.createElement('nav');
      nav.className = 'pager no-print'; nav.setAttribute('aria-label', 'Navegación de páginas');
      cont.parentNode.insertBefore(nav, cont.nextSibling);
      function boton(txt, pag, activo, desactivado, titulo) {
        var b = document.createElement('button'); b.type = 'button'; b.textContent = txt;
        if (titulo) { b.title = titulo; b.setAttribute('aria-label', titulo); }
        if (activo) { b.className = 'activo'; b.setAttribute('aria-current', 'page'); }
        b.disabled = !!desactivado;
        b.addEventListener('click', function () { ir(pag); });
        return b;
      }
      function ir(p) {
        actual = Math.min(Math.max(p, 1), total);
        var ini = (actual - 1) * POR_PAGINA, fin = ini + POR_PAGINA;
        filas.forEach(function (f, i) { f.classList.toggle('pag-oculta', i < ini || i >= fin); });
        nav.innerHTML = '';
        var info = document.createElement('span'); info.className = 'pager-info';
        info.textContent = 'Mostrando ' + (ini + 1) + '–' + Math.min(fin, filas.length) + ' de ' + filas.length;
        var grupo = document.createElement('div'); grupo.className = 'pager-btns';
        grupo.appendChild(boton('«', 1, false, actual === 1, 'Primera página'));
        grupo.appendChild(boton('‹', actual - 1, false, actual === 1, 'Página anterior'));
        var desde = Math.max(1, actual - 2), hasta = Math.min(total, actual + 2);
        if (desde > 1) { grupo.appendChild(boton('1', 1)); if (desde > 2) { var p1 = document.createElement('span'); p1.textContent = '…'; grupo.appendChild(p1); } }
        for (var i = desde; i <= hasta; i++) grupo.appendChild(boton(String(i), i, i === actual));
        if (hasta < total) { if (hasta < total - 1) { var p2 = document.createElement('span'); p2.textContent = '…'; grupo.appendChild(p2); } grupo.appendChild(boton(String(total), total)); }
        grupo.appendChild(boton('›', actual + 1, false, actual === total, 'Página siguiente'));
        grupo.appendChild(boton('»', total, false, actual === total, 'Última página'));
        nav.appendChild(info); nav.appendChild(grupo);
      }
      ir(1);
    });
  }
  iniciarPaginas();

  /* ---------- contraseña y confirmación: aviso al instante ---------- */
  $$('form').forEach(function (f) {
    var a = $('input[name=password]', f), b = $('input[name=password2]', f);
    if (!a || !b) return;
    var aviso = document.createElement('div'); aviso.className = 'form-text text-danger'; aviso.hidden = true; aviso.setAttribute('role', 'alert');
    b.parentNode.appendChild(aviso);
    function revisar() {
      var mal = b.value !== '' && a.value !== b.value;
      b.setCustomValidity(mal ? 'Las contraseñas no coinciden.' : '');
      b.classList.toggle('is-invalid', mal);
      aviso.textContent = mal ? 'Las contraseñas no coinciden.' : ''; aviso.hidden = !mal;
    }
    a.addEventListener('input', revisar); b.addEventListener('input', revisar);
  });

  /* ---------- menú lateral (hamburguesa) ---------- */
  var btn = $('#btn-menu'), fondo = $('#fondo-sb');
  function guardar(v) { try { localStorage.setItem('fm_sb', v ? '1' : '0'); } catch (e) {} }
  if (btn) btn.addEventListener('click', function () {
    var abrir = !H.classList.contains('sb-open');
    H.classList.toggle('sb-open', abrir);
    if (window.matchMedia('(min-width:992px)').matches) guardar(abrir);
  });
  if (fondo) fondo.addEventListener('click', function () { H.classList.remove('sb-open'); });
  $$('#sidebar a').forEach(function (a) {
    a.addEventListener('click', function () {
      if (!window.matchMedia('(min-width:992px)').matches) H.classList.remove('sb-open');
    });
  });

  /* ---------- filtros que se aplican solos ---------- */
  $$('form[data-auto]').forEach(function (f) {
    var t = null, ctl = null;
    function ejecutar() {
      var qs = new URLSearchParams(new FormData(f)).toString();
      var url = (f.getAttribute('action') || location.pathname) + (qs ? '?' + qs : '');
      var cont = document.getElementById('resultados');
      if (!cont) { location.href = url; return; }
      if (ctl) ctl.abort();
      ctl = new AbortController();
      cont.classList.add('cargando');
      fetch(url, { signal: ctl.signal, credentials: 'same-origin' })
        .then(function (r) { if (r.redirected && r.url.indexOf('/login') > -1) { location.href = '/login'; throw 0; } return r.text(); })
        .then(function (h) {
          var d = new DOMParser().parseFromString(h, 'text/html');
          var n = d.getElementById('resultados');
          if (n) { cont.innerHTML = n.innerHTML; history.replaceState(null, '', url); iniciarPaginas(cont); }
          cont.classList.remove('cargando');
        })
        .catch(function (e) { if (e && e.name === 'AbortError') return; cont.classList.remove('cargando'); });
    }
    f.addEventListener('input', function (ev) {
      var el = ev.target;
      if (el.matches('input[type=text],input[type=search],input:not([type])')) { clearTimeout(t); t = setTimeout(ejecutar, 280); }
    });
    f.addEventListener('change', function (ev) {
      if (ev.target.matches('select,input[type=date],input[type=checkbox]')) ejecutar();
    });
    f.addEventListener('submit', function (ev) { ev.preventDefault(); ejecutar(); });
    var lim = $('[data-limpiar]', f);
    if (lim) lim.addEventListener('click', function () {
      $$('input[type=text],input[type=search]', f).forEach(function (i) { i.value = ''; });
      $$('select', f).forEach(function (s) { s.selectedIndex = 0; });
      $$('input[type=checkbox]', f).forEach(function (c) { c.checked = false; });
      ejecutar();
    });
  });

  /* ---------- grado -> secciones disponibles (formularios) ---------- */
  $$('[data-aula]').forEach(function (box) {
    var g = $('[data-aula-g]', box), s = $('[data-aula-s]', box);
    if (!g || !s) return;
    function filtrar() {
      var gv = g.value, validas = 0;
      $$('option', s).forEach(function (o) {
        if (!o.value) return;
        var ok = !gv || (' ' + o.getAttribute('data-g') + ' ').indexOf(' ' + gv + ' ') > -1;
        o.hidden = !ok; o.disabled = !ok;
        if (ok) validas++;
      });
      var sel = s.options[s.selectedIndex];
      if (sel && sel.value && sel.disabled) s.value = '';
      var vac = $('option[value=""]', s);
      if (vac) vac.textContent = !gv ? 'Primero elija el grado' : (validas ? 'Seleccione la sección...' : 'Este grado no tiene secciones');
      s.disabled = !gv;
    }
    g.addEventListener('change', function () {
      filtrar();
      var u = $$('option', s).filter(function (o) { return o.value && !o.disabled; });
      if (u.length === 1) s.value = u[0].value;   // una sola sección: se elige sola
    });
    filtrar();
  });

  /* ---------- programar cobro: grado + varias secciones ---------- */
  var cobro = $('#cobro-aulas');
  if (cobro) {
    var mapa = JSON.parse(cobro.getAttribute('data-mapa') || '{}');
    var previas = (cobro.getAttribute('data-sel') || '').split(',').filter(Boolean);
    var cg = $('#cg'), wrap = $('#cs-wrap'), chips = $('#cs-chips'), oculto = $('#cs-aulas'), resumen = $('#cs-resumen');
    var todas = null;
    function actualizar() {
      var marcadas = $$('input[data-sec]:checked', chips);
      oculto.value = marcadas.map(function (c) { return c.value; }).join(',');
      var total = $$('input[data-sec]', chips).length;
      if (todas) todas.checked = total > 0 && marcadas.length === total;
      var nAulas = oculto.value ? oculto.value.split(',').length : 0;
      resumen.textContent = marcadas.length
        ? 'Se programará en ' + nAulas + (nAulas === 1 ? ' aula' : ' aulas') + (cg.value === 'todos' ? ' de todos los grados' : '') + ' (' + marcadas.map(function (c) { return c.getAttribute('data-cod'); }).join(', ') + ')'
        : 'Seleccione al menos una sección.';
    }
    function chip(id, texto, extra, cls) {
      var d = document.createElement('div'); d.className = 'chip ' + (cls || '');
      var i = document.createElement('input'); i.type = 'checkbox'; i.id = id;
      var l = document.createElement('label'); l.setAttribute('for', id); l.textContent = texto;
      d.appendChild(i); d.appendChild(l);
      if (extra) Object.keys(extra).forEach(function (k) { i.setAttribute(k, extra[k]); });
      return { d: d, i: i };
    }
    function pintar() {
      chips.innerHTML = ''; todas = null;
      var lista = mapa[cg.value] || [];
      wrap.hidden = !cg.value;
      if (!cg.value) { oculto.value = ''; return; }
      if (!lista.length) { chips.innerHTML = '<span class="text-muted">Este grado no tiene secciones habilitadas.</span>'; oculto.value = ''; resumen.textContent = ''; return; }
      if (lista.length > 1) {
        var t = chip('cs-todas', (cg.value === 'todos' ? 'Todas las secciones de todos los grados (' : 'Todas las secciones (') + lista.length + ')', null, 'chip-todas');
        todas = t.i;
        t.i.addEventListener('change', function () { $$('input[data-sec]', chips).forEach(function (c) { c.checked = t.i.checked; }); actualizar(); });
        chips.appendChild(t.d);
      }
      lista.forEach(function (a) {
        var c = chip('cs-' + a.id, 'Sección ' + a.cod, { 'data-sec': '1', 'data-cod': a.cod, value: a.id });
        c.i.checked = previas.indexOf(String(a.id)) > -1 || lista.length === 1;
        c.i.addEventListener('change', actualizar);
        chips.appendChild(c.d);
      });
      actualizar();
    }
    cg.addEventListener('change', function () { previas = []; pintar(); });
    pintar();
    var form = cobro.closest('form');
    if (form) form.addEventListener('submit', function (ev) {
      if (!oculto.value) { ev.preventDefault(); resumen.textContent = 'Seleccione al menos una sección.'; resumen.className = 'form-text text-danger'; }
    });
  }

  /* ---------- tutor: asignar estudiante (grado + buscador) ---------- */
  var as = $('#asignar-est');
  if (as) {
    var tutor = as.getAttribute('data-tutor');
    var sg = $('#as-grado'), sb = $('#as-buscar'), lista = $('#as-lista'), hid = $('#as-id'), sel = $('#as-sel'), bt = $('#as-btn'), tm = null, ctl2 = null;
    function elegir(it, el) {
      hid.value = it.id; bt.disabled = false;
      sel.textContent = 'Seleccionado: ' + it.nombre + ' (' + it.grado + ' ' + it.seccion + ')';
      $$('button', lista).forEach(function (b) { b.classList.remove('sel'); });
      el.classList.add('sel');
    }
    function cargar() {
      hid.value = ''; bt.disabled = true; sel.textContent = '';
      if (!sg.value) { lista.hidden = true; sb.disabled = true; return; }
      sb.disabled = false; lista.hidden = false;
      if (ctl2) ctl2.abort(); ctl2 = new AbortController();
      var u = '/api/estudiantes?grado=' + encodeURIComponent(sg.value) + '&tutor=' + encodeURIComponent(tutor) + '&q=' + encodeURIComponent(sb.value);
      fetch(u, { signal: ctl2.signal, credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (datos) {
        lista.innerHTML = '';
        if (!datos.length) { var p = document.createElement('div'); p.className = 'p-3 text-muted'; p.textContent = 'No hay estudiantes disponibles con esos datos.'; lista.appendChild(p); return; }
        datos.forEach(function (it) {
          var b = document.createElement('button'); b.type = 'button';
          var a = document.createElement('span'); a.textContent = it.nombre;
          var c = document.createElement('small'); c.textContent = 'Sección ' + it.seccion + ' · DNI ' + it.dni;
          b.appendChild(a); b.appendChild(c);
          b.addEventListener('click', function () { elegir(it, b); });
          lista.appendChild(b);
        });
      }).catch(function () {});
    }
    sg.addEventListener('change', function () { sb.value = ''; cargar(); });
    sb.addEventListener('input', function () { clearTimeout(tm); tm = setTimeout(cargar, 250); });
  }

  /* ---------- selector de tutor con buscador (alta de estudiante y expediente) ---------- */
  $$('.sel-tutor').forEach(function (box) {
    var api = box.getAttribute('data-api') || '/api/tutores';
    var excluir = box.getAttribute('data-excluir') || '0';
    var hid = $('.st-id', box), inp = $('.st-buscar', box), lista = $('.st-lista', box), sel = $('.st-sel', box);
    var form = box.closest('form'), btn = form ? $('.st-btn', form) : null, tm = null, ctl = null;
    if (btn) btn.disabled = !hid.value;
    function elegir(it) {
      hid.value = it.id; inp.value = ''; lista.hidden = true;
      sel.textContent = 'Tutor seleccionado: ' + it.nombre + ' (DNI ' + it.dni + ')';
      sel.className = 'st-sel small mt-2 text-primary';
      if (btn) btn.disabled = false;
    }
    function cargar() {
      if (ctl) ctl.abort(); ctl = new AbortController();
      fetch(api + '?estudiante=' + encodeURIComponent(excluir) + '&q=' + encodeURIComponent(inp.value), { signal: ctl.signal, credentials: 'same-origin' })
        .then(function (r) { return r.json(); }).then(function (datos) {
          lista.innerHTML = ''; lista.hidden = false;
          if (!datos.length) { var p = document.createElement('div'); p.className = 'p-3 text-muted'; p.textContent = 'No se encontraron tutores. Si aún no está registrado, créelo primero en Tutores.'; lista.appendChild(p); return; }
          datos.forEach(function (it) {
            var b = document.createElement('button'); b.type = 'button';
            var a = document.createElement('span'); a.textContent = it.nombre;
            var c = document.createElement('small'); c.textContent = 'DNI ' + it.dni + (it.tels ? ' · ' + it.tels : '');
            b.appendChild(a); b.appendChild(c); b.addEventListener('click', function () { elegir(it); }); lista.appendChild(b);
          });
        }).catch(function () {});
    }
    inp.addEventListener('focus', cargar);
    inp.addEventListener('input', function () { clearTimeout(tm); tm = setTimeout(cargar, 250); });
    inp.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') ev.preventDefault(); });
    document.addEventListener('click', function (ev) { if (!box.contains(ev.target)) lista.hidden = true; });
  });
})();
