/* Utilidades comunes: menú, avisos (toast), peticiones con CSRF y miniaturas animadas. */
(function () {
  'use strict';

  var AP = window.AP = window.AP || {};

  AP.csrf = function () {
    var m = document.querySelector('meta[name="csrf-token"]');
    return m ? m.getAttribute('content') : '';
  };

  /* POST con token CSRF en la cabecera X-CSRFToken. `cuerpo` puede ser FormData u objeto (JSON). */
  AP.enviar = function (url, cuerpo) {
    var opciones = {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-CSRFToken': AP.csrf(), 'X-Requested-With': 'fetch', 'Accept': 'application/json' }
    };
    if (cuerpo instanceof FormData) {
      opciones.body = cuerpo;
    } else if (cuerpo) {
      opciones.headers['Content-Type'] = 'application/json';
      opciones.body = JSON.stringify(cuerpo);
    }
    return fetch(url, opciones).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (datos) {
        datos._estado = r.status;
        if (r.status === 401 && datos.login) {
          window.location.href = datos.login + '?next=' + encodeURIComponent(window.location.pathname + window.location.search);
        }
        return datos;
      });
    });
  };

  var temporizadorToast = null;
  AP.toast = function (mensaje, tipo, enlace) {
    var t = document.getElementById('toast');
    if (!t) return;
    t.textContent = '';
    t.className = 'toast' + (tipo === 'error' ? ' error' : '');
    var s = document.createElement('span');
    s.textContent = mensaje;
    t.appendChild(s);
    if (enlace) {
      var a = document.createElement('a');
      a.href = enlace.url;
      a.textContent = enlace.texto;
      t.appendChild(a);
    }
    window.requestAnimationFrame(function () { t.classList.add('visible'); });
    window.clearTimeout(temporizadorToast);
    temporizadorToast = window.setTimeout(function () { t.classList.remove('visible'); }, 4500);
  };

  AP.actualizarCarrito = function (cuenta) {
    var c = document.getElementById('contador-carrito');
    if (!c || typeof cuenta !== 'number') return;
    c.textContent = cuenta;
    c.classList.toggle('vacio', cuenta === 0);
    c.classList.remove('brinca');
    void c.offsetWidth;
    c.classList.add('brinca');
  };

  AP.dinero = function (n) {
    return '$' + Number(n || 0).toLocaleString('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  /* --------- miniaturas de peces: alternan sus frames cada 140 ms --------- */
  var reducido = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  var minis = [];
  AP.animarMiniaturas = function (raiz) {
    (raiz || document).querySelectorAll('img[data-frames]').forEach(function (img) {
      if (img.dataset.animando) return;
      img.dataset.animando = '1';
      var frames = img.dataset.frames.split('|');
      frames.forEach(function (u) { var i = new Image(); i.src = u; });   // precarga
      minis.push({ img: img, frames: frames, i: Math.floor(Math.random() * frames.length) });
    });
  };
  window.setInterval(function () {
    if (document.hidden || (reducido && reducido.matches)) return;
    minis = minis.filter(function (m) { return m.img.isConnected; });
    minis.forEach(function (m) {
      m.i = (m.i + 1) % m.frames.length;
      m.img.src = m.frames[m.i];
    });
  }, 140);

  document.addEventListener('DOMContentLoaded', function () {
    AP.animarMiniaturas(document);

    // menú hamburguesa
    var ham = document.querySelector('.hamburguesa');
    var menu = document.getElementById('menu-principal');
    if (ham && menu) {
      ham.addEventListener('click', function () {
        var abierto = menu.classList.toggle('abierto');
        ham.setAttribute('aria-expanded', abierto ? 'true' : 'false');
      });
    }
    document.querySelectorAll('.abrir-sub').forEach(function (b) {
      b.addEventListener('click', function () {
        var li = b.closest('.con-sub');
        var abierto = li.classList.toggle('abierto');
        b.setAttribute('aria-expanded', abierto ? 'true' : 'false');
      });
    });

    // paneles que se colapsan (filtros en móvil)
    document.querySelectorAll('[data-alternar]').forEach(function (b) {
      b.addEventListener('click', function () {
        var panel = document.getElementById(b.dataset.alternar);
        var colapsado = panel.classList.toggle('colapsado');
        b.setAttribute('aria-expanded', colapsado ? 'false' : 'true');
        b.textContent = colapsado ? 'Mostrar filtros' : 'Ocultar filtros';
      });
    });

    // selects que envían su formulario al cambiar
    document.querySelectorAll('[data-autoenviar]').forEach(function (s) {
      s.addEventListener('change', function () { s.form.submit(); });
    });

    // botones − / + de cantidad
    document.querySelectorAll('[data-cantidad]').forEach(function (caja) {
      var input = caja.querySelector('input');
      caja.querySelectorAll('[data-paso]').forEach(function (b) {
        b.addEventListener('click', function () {
          var min = Number(input.min || 0), max = Number(input.max || 9999);
          var v = Math.max(min, Math.min(max, (Number(input.value) || 0) + Number(b.dataset.paso)));
          input.value = v;
          input.dispatchEvent(new Event('change', { bubbles: true }));
        });
      });
    });

    // formularios que piden confirmación
    document.querySelectorAll('form[data-confirmar]').forEach(function (f) {
      f.addEventListener('submit', function (e) {
        if (!window.confirm(f.dataset.confirmar)) e.preventDefault();
      });
    });

    // registro: mostrar u ocultar la contraseña
    document.querySelectorAll('[data-ver-password]').forEach(function (b) {
      var input = b.parentNode.querySelector('input');
      b.addEventListener('click', function () {
        var ver = input.type === 'password';
        input.type = ver ? 'text' : 'password';
        b.textContent = ver ? 'Ocultar' : 'Mostrar';
        b.setAttribute('aria-pressed', ver ? 'true' : 'false');
      });
    });

    // registro: datos ficticios para la simulación
    var NOMBRES = ['Ana Beltrán', 'Carlos Inzunza', 'Lucía Félix', 'Jorge Zazueta', 'Sofía Quintero', 'Miguel Osuna'];
    document.querySelectorAll('[data-llenar-registro]').forEach(function (b) {
      b.addEventListener('click', function () {
        var f = b.closest('form');
        var n = Math.floor(1000 + Math.random() * 9000);
        var nombre = NOMBRES[n % NOMBRES.length];
        f.querySelector('[name=nombre]').value = nombre;
        f.querySelector('[name=email]').value = nombre.split(' ')[0].toLowerCase()
          .normalize('NFD').replace(/[\u0300-\u036f]/g, '') + n + '@prueba.test';
        var pw = f.querySelector('[name=password]');
        pw.value = 'Pesca' + n;
        pw.type = 'text';                        // que se vea para poder anotarla
        var ver = f.querySelector('[data-ver-password]');
        if (ver) { ver.textContent = 'Ocultar'; ver.setAttribute('aria-pressed', 'true'); }
        AP.toast('Datos de prueba listos. Anota la contraseña: ' + pw.value);
      });
    });

    // galería de fotos en la ficha del producto
    document.querySelectorAll('.galeria-miniaturas').forEach(function (grupo) {
      var cont = grupo.closest('.detalle-imagen');
      var img = cont.querySelector('[data-galeria-principal]');
      var credito = cont.querySelector('[data-galeria-credito]');
      var minis = Array.prototype.slice.call(grupo.querySelectorAll('.miniatura'));
      function mostrar(m) {
        img.src = m.dataset.ruta;
        img.alt = m.dataset.alt;
        credito.textContent = '';
        if (m.dataset.credito) {
          credito.appendChild(document.createTextNode('Foto: '));
          var a = document.createElement('a');
          a.href = m.dataset.fuente; a.rel = 'noopener'; a.target = '_blank';
          a.textContent = m.dataset.credito;
          credito.appendChild(a);
          credito.appendChild(document.createTextNode(' · ' + m.dataset.licencia));
        }
        minis.forEach(function (x) { x.setAttribute('aria-current', x === m ? 'true' : 'false'); });
      }
      minis.forEach(function (m, i) {
        m.addEventListener('click', function (e) { e.preventDefault(); mostrar(m); });
        m.addEventListener('keydown', function (e) {
          var paso = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
          if (!paso) return;
          e.preventDefault();
          var sig = minis[(i + paso + minis.length) % minis.length];
          sig.focus(); mostrar(sig);
        });
      });
    });

    // cerrar diálogos
    document.querySelectorAll('[data-cerrar-dialogo]').forEach(function (b) {
      b.addEventListener('click', function () { var d = b.closest('dialog'); if (d) d.close(); });
    });
    document.querySelectorAll('dialog').forEach(function (d) {
      d.addEventListener('click', function (e) { if (e.target === d) d.close(); });   // clic en el fondo
    });
  });
})();
