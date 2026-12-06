/* "Arma tu equipo": panel del kit por especie (diálogo o en línea).
 * El navegador solo muestra precios; el descuento real lo calcula el servidor.
 */
(function () {
  'use strict';

  var Kit = window.Kit = {};

  function el(tag, clase, texto) {
    var n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto !== undefined) n.textContent = texto;
    return n;
  }

  function cargar(slug) {
    return fetch('/api/kits/' + encodeURIComponent(slug), { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' })
      .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'Error'); return d; }); });
  }

  function render(cont, datos, alAgregar) {
    var AP = window.AP;
    cont.textContent = '';
    var pct = Number(datos.kit.descuento_pct);
    var intro = el('p', 'chico texto-gris',
      'Desmarca lo que ya tengas. Con 2 piezas o más obtienes ' + pct + ' % de descuento en el equipo. Precios sin IVA.');
    cont.appendChild(intro);

    var casillas = [];
    datos.piezas.forEach(function (p) {
      var fila = el('label', 'pieza' + (p.disponible ? '' : ' no-disponible'));
      var cb = el('input');
      cb.type = 'checkbox';
      cb.value = p.producto.id;
      cb.checked = p.disponible;
      cb.disabled = !p.disponible;
      cb.dataset.precio = p.producto.precio;
      cb.dataset.cantidad = p.cantidad;
      casillas.push(cb);
      fila.appendChild(cb);
      var img = el('img');
      img.src = p.producto.imagen_url;
      img.alt = '';
      img.width = 72; img.height = 54;
      fila.appendChild(img);
      var info = el('div');
      info.appendChild(el('div', 'rol', p.rol_nombre));
      var a = el('a', '', p.producto.nombre);
      a.href = p.producto.url;
      info.appendChild(a);
      if (p.sustituye_a) info.appendChild(el('div', 'sustituye', 'Sustituye a «' + p.sustituye_a.nombre + '» (agotado)'));
      if (p.disponible) {
        info.appendChild(el('div', 'chico texto-gris', p.producto.existencias + ' en existencia'));
      } else {
        var na = el('div', 'chico');
        na.appendChild(el('span', 'insignia agotado', 'No disponible'));
        var av = el('button', 'btn-texto chico', 'Avísame cuando llegue');
        av.type = 'button';
        av.addEventListener('click', function (e) {
          e.preventDefault();
          AP.enviar(p.producto.avisame_url).then(function (r) {
            if (r.ok) { av.textContent = 'Te avisaremos ✓'; av.disabled = true; AP.toast(r.mensaje); }
          });
        });
        na.appendChild(av);
        info.appendChild(na);
      }
      fila.appendChild(info);
      fila.appendChild(el('strong', 'precio-pieza', AP.dinero(p.producto.precio * p.cantidad)));
      cont.appendChild(fila);
    });

    var tot = el('div', 'kit-totales');
    var izquierda = el('div');
    var normal = el('div', 'normal');
    var final = el('div', 'final');
    var nota = el('div');
    izquierda.appendChild(normal);
    izquierda.appendChild(final);
    izquierda.appendChild(nota);
    tot.appendChild(izquierda);
    var boton = el('button', 'btn btn-coral', 'Agregar equipo al carrito');
    boton.type = 'button';
    tot.appendChild(boton);
    cont.appendChild(tot);

    function recalcular() {
      var marcadas = casillas.filter(function (c) { return c.checked; });
      var suma = marcadas.reduce(function (s, c) { return s + Number(c.dataset.precio) * Number(c.dataset.cantidad); }, 0);
      var aplica = marcadas.length >= 2;
      var conDescuento = aplica ? Math.round(suma * (1 - pct / 100) * 100) / 100 : suma;
      normal.textContent = aplica ? AP.dinero(suma) : '';
      final.textContent = AP.dinero(conDescuento);
      nota.className = aplica ? 'ahorro' : 'sin-descuento';
      nota.textContent = aplica ? 'Ahorras ' + AP.dinero(suma - conDescuento)
        : (marcadas.length ? 'Con menos de 2 piezas no aplica el descuento.' : 'Marca al menos una pieza.');
      boton.disabled = marcadas.length === 0;
    }
    casillas.forEach(function (c) { c.addEventListener('change', recalcular); });
    recalcular();

    boton.addEventListener('click', function () {
      var ids = casillas.filter(function (c) { return c.checked; }).map(function (c) { return Number(c.value); });
      boton.disabled = true;
      AP.enviar('/carrito/agregar-kit', { pez: datos.pez.slug, productos: ids }).then(function (r) {
        boton.disabled = false;
        if (r.ok) {
          AP.actualizarCarrito(r.cuenta);
          AP.toast(r.mensaje, 'ok', { url: '/carrito', texto: 'Ver carrito' });
          if (alAgregar) alAgregar();
        } else {
          AP.toast(r.mensaje || 'No se pudo agregar el equipo.', 'error');
        }
      }).catch(function () { boton.disabled = false; AP.toast('Sin conexión con la tienda.', 'error'); });
    });
  }

  Kit.renderEn = function (cont, slug, alAgregar) {
    cont.textContent = 'Cargando equipo…';
    return cargar(slug).then(function (d) { render(cont, d, alAgregar); return d; })
      .catch(function (e) { cont.textContent = e.message; });
  };

  Kit.abrir = function (slug) {
    var dlg = document.getElementById('dialogo-kit');
    var cont = document.getElementById('kit-contenido');
    document.getElementById('kit-titulo').textContent = 'Arma tu equipo';
    document.getElementById('kit-subtitulo').textContent = '';
    dlg.showModal();
    Kit.renderEn(cont, slug, function () { dlg.close(); }).then(function (d) {
      if (!d || !d.kit) return;
      document.getElementById('kit-titulo').textContent = d.kit.nombre;
      document.getElementById('kit-subtitulo').textContent = d.pez.cientifico;
      var img = document.getElementById('kit-pez-img');
      img.src = d.pez.frames[0];
      img.dataset.frames = d.pez.frames.join('|');
      delete img.dataset.animando;
      if (window.AP.animarMiniaturas) window.AP.animarMiniaturas(dlg);
    });
  };

  // Cualquier enlace o botón con data-kit="<slug-pez>" abre el panel (sin JS, el enlace lleva a /equipo/<slug>)
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-kit]');
    if (!b) return;
    var dlg = document.getElementById('dialogo-kit');
    if (!dlg || typeof dlg.showModal !== 'function') return;
    e.preventDefault();
    Kit.abrir(b.dataset.kit);
  });

  // Página /equipo/<slug>: totales en vivo del formulario del servidor
  document.addEventListener('DOMContentLoaded', function () {
    var form = document.getElementById('form-equipo');
    if (!form) return;
    var pct = Number(form.dataset.pct);
    var casillas = Array.prototype.slice.call(form.querySelectorAll('input[name=productos]'));
    function recalcular() {
      var marcadas = casillas.filter(function (c) { return c.checked; });
      var suma = marcadas.reduce(function (s, c) { return s + Number(c.dataset.precio) * Number(c.dataset.cantidad); }, 0);
      var aplica = marcadas.length >= 2;
      var final = aplica ? Math.round(suma * (1 - pct / 100) * 100) / 100 : suma;
      document.getElementById('eq-normal').textContent = aplica ? window.AP.dinero(suma) : '';
      document.getElementById('eq-final').textContent = window.AP.dinero(final);
      var nota = document.getElementById('eq-nota');
      nota.className = aplica ? 'ahorro' : 'sin-descuento';
      nota.textContent = aplica ? 'Ahorras ' + window.AP.dinero(suma - final)
        : (marcadas.length ? 'Con menos de 2 piezas no aplica el descuento.' : 'Marca al menos una pieza.');
    }
    casillas.forEach(function (c) { c.addEventListener('change', recalcular); });
    recalcular();
  });
})();
