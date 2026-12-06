/* Laboratorio de Anzuelos — animación de la pecera (JavaScript sin dependencias).
 *
 * - Un bucle con requestAnimationFrame mueve a los peces.
 * - Otro temporizador (setInterval) cambia el `src` entre los frames de nado.
 * - Al pasar el mouse sobre el anzuelo (o tocarlo / hacer clic) los peces nadan
 *   hacia él; los de ★★★ llegan primero y quedan más cerca, los de ★ dudan.
 * - Con prefers-reduced-motion no hay desplazamientos: solo cambia el frame.
 */
(function () {
  'use strict';

  var nodoDatos = document.getElementById('datos-lab');
  if (!nodoDatos) return;
  var datos = JSON.parse(nodoDatos.textContent);
  var AP = window.AP || {};

  var pecera = document.getElementById('pecera');
  var sedal = document.getElementById('sedal');
  var anzueloBtn = document.getElementById('anzuelo-colgado');
  var anzueloImg = document.getElementById('anzuelo-colgado-img');
  var vacia = document.getElementById('pecera-vacia');
  var contTarjetas = document.getElementById('peces-tarjetas');
  var titulo = document.getElementById('titulo-peces');
  var enlaceProducto = document.getElementById('enlace-producto');
  var botonesAnzuelo = Array.prototype.slice.call(document.querySelectorAll('.anzuelo-tarjeta'));

  var consultaReducido = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  function reducido() { return !!(consultaReducido && consultaReducido.matches); }

  // Retraso de salida y "rigidez" del easing por nivel de atracción
  var RETRASO = { 3: 0, 2: 0.35, 1: 0.8 };
  var RIGIDEZ = { 3: 3.0, 2: 1.9, 1: 1.2 };
  var DISTANCIA = { 3: 6, 2: 62, 1: 135 };        // px (a escala 1) entre la boca y el anzuelo
  var CICLO_NADO = 140, CICLO_RAPIDO = 85;          // ms por frame

  var peces = [];
  var W = 0, H = 0, escala = 1;
  var gancho = { x: 0, y: 0, top: 0 };
  var hover = false, clic = false, atrayendo = false, inicioAtraccion = 0;
  var raf = null, ultimo = 0, tiempo = 0;
  var turno = 0;                       // invalida cargas viejas si el usuario cambia rápido de anzuelo
  var anzueloActual = null;

  /* ------------------------------------------------------------ medidas */

  function medir() {
    var r = pecera.getBoundingClientRect();
    W = r.width; H = r.height;
    escala = Math.max(0.55, Math.min(1.1, W / 900));
    var anchoAnzuelo = anzueloImg.getBoundingClientRect().width || 60;
    var altoAnzuelo = anchoAnzuelo * 1.5;
    gancho.top = Math.round(H * 0.16);
    gancho.x = W / 2;
    gancho.y = gancho.top + altoAnzuelo * 0.78;   // la curva del anzuelo, donde "muerden"
    anzueloBtn.style.left = gancho.x + 'px';
    anzueloBtn.style.top = gancho.top + 'px';
    sedal.style.left = gancho.x + 'px';
    sedal.style.height = (gancho.top + 6) + 'px';
    peces.forEach(function (p) { dimensionar(p); limitar(p); });
  }

  function dimensionar(p) {
    p.ancho = Math.round(p.datos.ancho * escala);
    p.alto = Math.round(p.ancho * p.proporcion);
    p.el.style.width = p.ancho + 'px';
  }

  function limitar(p) {
    p.x = Math.max(-p.ancho * 0.1, Math.min(W - p.ancho * 0.9, p.x));
    p.y = Math.max(4, Math.min(H * 0.86 - p.alto, p.y));
    p.baseY = Math.max(H * 0.2, Math.min(H * 0.84 - p.alto, p.baseY));
  }

  /* ------------------------------------------------------------ carga */

  function precargar(urls) {
    return Promise.all(urls.map(function (u) {
      return new Promise(function (ok) {
        var im = new Image();
        im.onload = function () { ok(im); };
        im.onerror = function () { ok(im); };
        im.src = u;
      });
    }));
  }

  function seleccionarAnzuelo(boton) {
    if (!boton) return;
    var mio = ++turno;
    botonesAnzuelo.forEach(function (b) { b.setAttribute('aria-pressed', b === boton ? 'true' : 'false'); });
    anzueloActual = { id: boton.dataset.id, nombre: boton.dataset.nombre, slug: boton.dataset.slug };
    anzueloImg.src = boton.dataset.img;
    anzueloImg.alt = boton.dataset.nombre;
    anzueloBtn.classList.remove('oculto');
    sedal.classList.remove('oculto');
    medir();
    vacia.textContent = 'Cargando peces…';
    vacia.classList.remove('oculto');
    titulo.textContent = 'Peces que atrae: ' + boton.dataset.nombre;
    enlaceProducto.href = '/producto/' + encodeURIComponent(boton.dataset.slug);
    enlaceProducto.hidden = false;
    hover = false; clic = false; atrayendo = false;
    anzueloBtn.setAttribute('aria-pressed', 'false');
    anzueloBtn.classList.remove('activo');
    actualizarUrl({ modo: 'anzuelo', anzuelo: boton.dataset.id });

    fetch(datos.api_peces + boton.dataset.id + '/peces', { headers: { 'Accept': 'application/json' } })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (lista) {
        var urls = [];
        lista.forEach(function (d) { urls = urls.concat(d.frames, [d.frame_interesado]); });
        return precargar(urls).then(function (imgs) { return { lista: lista, imgs: imgs }; });
      })
      .then(function (res) {
        if (mio !== turno) return;          // el usuario ya eligió otro anzuelo
        crearPeces(res.lista, res.imgs);
        pintarTarjetas(res.lista);
        vacia.classList.add('oculto');
      })
      .catch(function () {
        if (mio !== turno) return;
        vacia.textContent = 'No pudimos cargar los peces. Revisa tu conexión e inténtalo de nuevo.';
      });
  }

  /* ------------------------------------------------------------ peces */

  function crearPeces(lista, imgs) {
    peces.forEach(function (p) { p.el.remove(); });
    peces = [];
    medir();
    var n = lista.length;
    lista.forEach(function (d, i) {
      var el = document.createElement('div');
      el.className = 'pez';
      el.dataset.id = d.id;
      var img = document.createElement('img');
      img.src = d.frames[0];
      img.alt = '';
      img.draggable = false;
      var reaccion = document.createElement('span');
      reaccion.className = 'reaccion' + (d.nivel === 3 ? ' corazon' : '');
      reaccion.textContent = d.nivel === 3 ? '♥ ♥' : (d.nivel === 2 ? '!' : '?');
      reaccion.setAttribute('aria-hidden', 'true');
      el.appendChild(img);
      el.appendChild(reaccion);
      pecera.appendChild(el);

      var primero = imgs[i * 5];
      var proporcion = (primero && primero.naturalWidth) ? primero.naturalHeight / primero.naturalWidth : 120 / 220;
      var p = {
        el: el, img: img, reaccion: reaccion, datos: d, proporcion: proporcion,
        frame: 0, acumulado: Math.random() * CICLO_NADO, interesado: false,
        dir: Math.random() < 0.5 ? 1 : -1, velocidad: (32 + Math.random() * 26),
        fase: Math.random() * Math.PI * 2, amplitud: 1, x: 0, y: 0, baseY: 0,
        lado: i % 2 === 0 ? -1 : 1, fila: Math.floor(i / 2)
      };
      dimensionar(p);
      // reparte a los peces por franjas para que no se encimen al empezar
      var franja = (H * 0.62 - p.alto) / Math.max(1, n);
      p.baseY = H * 0.22 + franja * i + Math.random() * franja * 0.5;
      p.y = p.baseY;
      p.x = (W - p.ancho) * ((i + 0.5) / n) + (Math.random() - 0.5) * 60;
      limitar(p);
      peces.push(p);
    });
    if (reducido()) colocarFijos();
    pintar();
    arrancar();
  }

  /* Sin movimiento: cada pez se queda quieto en su lugar alrededor del anzuelo */
  function colocarFijos() {
    peces.forEach(function (p, i) {
      var izquierda = i % 2 === 0;
      var fila = Math.floor(i / 2);
      p.dir = izquierda ? 1 : -1;
      p.x = izquierda ? W * 0.08 + fila * 14 : W * 0.92 - p.ancho - fila * 14;
      p.y = H * 0.24 + fila * (p.alto + 18);
      limitar(p);
    });
  }

  function destino(p) {
    // Punto donde quiere quedar la boca del pez, alrededor del anzuelo
    var nivel = p.datos.nivel;
    var filas = [0.1, 0.62, -0.42, 1.05, -0.85];
    var dy = filas[p.fila % filas.length] * Math.max(40, H * 0.16);
    var r = (DISTANCIA[nivel] + p.fila * 10) * escala;
    var bx = gancho.x + p.lado * r;
    if (nivel === 1) {
      // duda: avanza y retrocede un poco
      bx += p.lado * (Math.sin(tiempo * 2.1 + p.fase) * 0.5 + 0.5) * 48 * escala;
    }
    var by = gancho.y + dy;
    // La boca está en ~95 % del ancho (mirando a la derecha) y ~55 % del alto
    var mira = -p.lado;                 // a la izquierda del anzuelo mira a la derecha
    var x = mira === 1 ? bx - p.ancho * 0.95 : bx - p.ancho * 0.05;
    var y = by - p.alto * 0.55;
    x = Math.max(-p.ancho * 0.1, Math.min(W - p.ancho * 0.9, x));
    y = Math.max(4, Math.min(H * 0.86 - p.alto, y));
    return { x: x, y: y, mira: mira };
  }

  function paso(t) {
    var dt = Math.min(0.05, (t - (ultimo || t)) / 1000);
    ultimo = t;
    tiempo += dt;
    if (!reducido()) {
      peces.forEach(function (p) { atrayendo ? acercar(p, dt) : nadarLibre(p, dt); });
      pintar();
    }
    raf = window.requestAnimationFrame(paso);
  }

  function nadarLibre(p, dt) {
    p.amplitud = Math.min(1, p.amplitud + dt * 0.8);
    p.x += p.dir * p.velocidad * escala * dt;
    if (p.x <= -p.ancho * 0.05) { p.x = -p.ancho * 0.05; p.dir = 1; }
    if (p.x >= W - p.ancho * 0.95) { p.x = W - p.ancho * 0.95; p.dir = -1; }
    if (Math.random() < dt * 0.04) p.dir *= -1;      // de vez en cuando cambia de rumbo
    p.y = p.baseY + Math.sin(tiempo * 0.9 + p.fase) * 10 * escala * p.amplitud;
  }

  function acercar(p, dt) {
    var nivel = p.datos.nivel;
    if (tiempo - inicioAtraccion < RETRASO[nivel]) {   // los de menor nivel tardan en decidirse
      nadarLibre(p, dt);
      return;
    }
    var d = destino(p);
    var k = 1 - Math.exp(-RIGIDEZ[nivel] * dt);
    var dx = d.x - p.x, dy = d.y - p.y;
    p.x += dx * k;
    p.y += dy * k;
    var distancia = Math.sqrt(dx * dx + dy * dy);
    // gira hacia el anzuelo cuando ya va hacia él
    p.dir = Math.abs(dx) > 25 ? (dx > 0 ? 1 : -1) : d.mira;
    var cerca = distancia < 26 * escala;
    if (nivel === 1) cerca = distancia < 60 * escala && Math.cos(tiempo * 2.1 + p.fase) < 0;
    ponerInteresado(p, cerca);
  }

  function ponerInteresado(p, si) {
    if (p.interesado === si) return;
    p.interesado = si;
    p.el.classList.toggle('interesado', si);
    p.img.src = si ? p.datos.frame_interesado : p.datos.frames[p.frame];
  }

  function pintar() {
    peces.forEach(function (p) {
      p.el.style.transform = 'translate(' + p.x.toFixed(1) + 'px,' + p.y.toFixed(1) + 'px)';
      p.img.style.transform = p.dir < 0 ? 'scaleX(-1)' : 'none';
    });
  }

  /* Temporizador de frames: alterna nado-1..4 (más rápido cuando acelera) */
  var PASO_FRAMES = 35;
  window.setInterval(function () {
    if (reducido() || document.hidden) return;
    peces.forEach(function (p) {
      if (p.interesado) return;
      p.acumulado += PASO_FRAMES;
      var ciclo = atrayendo ? CICLO_RAPIDO : CICLO_NADO;
      if (p.acumulado >= ciclo) {
        p.acumulado = 0;
        p.frame = (p.frame + 1) % p.datos.frames.length;
        p.img.src = p.datos.frames[p.frame];
      }
    });
  }, PASO_FRAMES);

  function arrancar() {
    if (raf === null) { ultimo = 0; raf = window.requestAnimationFrame(paso); }
  }

  /* ------------------------------------------------------- interacción */

  function actualizarAtraccion() {
    var nuevo = hover || clic;
    anzueloBtn.setAttribute('aria-pressed', clic ? 'true' : 'false');
    anzueloBtn.classList.toggle('activo', nuevo);
    if (nuevo === atrayendo) return;
    atrayendo = nuevo;
    if (atrayendo) {
      inicioAtraccion = tiempo;
      if (reducido()) peces.forEach(function (p) { ponerInteresado(p, true); });
    } else {
      peces.forEach(function (p) {
        ponerInteresado(p, false);
        p.baseY = p.y; p.amplitud = 0;                 // retoma el nado sin saltos
        p.dir = p.x + p.ancho / 2 < gancho.x ? -1 : 1;  // se aleja del anzuelo
        limitar(p);
      });
    }
  }

  anzueloBtn.addEventListener('pointerenter', function (e) {
    if (e.pointerType === 'mouse') { hover = true; actualizarAtraccion(); }
  });
  anzueloBtn.addEventListener('pointerleave', function (e) {
    if (e.pointerType === 'mouse') { hover = false; actualizarAtraccion(); }
  });
  anzueloBtn.addEventListener('click', function () {
    clic = !clic;
    if (!clic) hover = false;          // "volver a hacer clic" los libera aunque el mouse siga encima
    actualizarAtraccion();
  });

  botonesAnzuelo.forEach(function (b) {
    b.addEventListener('click', function () { seleccionarAnzuelo(b); });
  });

  if (window.ResizeObserver) {
    new ResizeObserver(function () { if (peces.length) { medir(); if (reducido()) colocarFijos(); pintar(); } }).observe(pecera);
  } else {
    window.addEventListener('resize', function () { medir(); pintar(); });
  }
  if (consultaReducido && consultaReducido.addEventListener) {
    consultaReducido.addEventListener('change', function () { if (reducido()) { colocarFijos(); pintar(); } });
  }

  /* ------------------------------------------------------ tarjetas */

  function el(tag, clase, texto) {
    var n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto !== undefined) n.textContent = texto;
    return n;
  }

  function estrellas(nivel) {
    var s = el('span', 'estrellas');
    s.setAttribute('aria-label', 'Atracción ' + nivel + ' de 3');
    for (var i = 0; i < 3; i++) s.appendChild(el('span', i < nivel ? '' : 'apagada', '★'));
    return s;
  }

  function pintarTarjetas(lista) {
    contTarjetas.textContent = '';
    if (!lista.length) {
      contTarjetas.appendChild(el('p', 'texto-gris', 'Este anzuelo todavía no tiene peces asignados.'));
      return;
    }
    lista.forEach(function (d) {
      var t = el('article', 'pez-tarjeta');
      t.dataset.id = d.id;
      var cab = el('div', 'cabeza');
      var img = el('img', 'mini-animada');
      img.src = d.frames[0];
      img.alt = '';
      img.width = 92; img.height = 50;
      img.dataset.frames = d.frames.join('|');
      var tx = el('div');
      var h3 = el('h3', '', d.nombre + ' ');
      if (d.en_temporada) h3.appendChild(el('span', 'insignia temporada', 'En temporada'));
      tx.appendChild(h3);
      tx.appendChild(el('p', 'cientifico', d.cientifico));
      tx.appendChild(estrellas(d.nivel));
      cab.appendChild(img);
      cab.appendChild(tx);
      t.appendChild(cab);
      t.appendChild(el('p', 'motivo', d.motivo || ''));
      var btn = el('a', 'btn btn-coral btn-chico', 'Arma tu equipo para este pez');
      btn.href = datos.url_equipo.replace('SLUG', encodeURIComponent(d.slug));
      btn.dataset.kit = d.slug;
      t.appendChild(btn);
      t.addEventListener('mouseenter', function () { resaltar(d.id, true); });
      t.addEventListener('mouseleave', function () { resaltar(d.id, false); });
      t.addEventListener('focusin', function () { resaltar(d.id, true); });
      t.addEventListener('focusout', function () { resaltar(d.id, false); });
      contTarjetas.appendChild(t);
    });
    if (AP.animarMiniaturas) AP.animarMiniaturas(contTarjetas);
  }

  function resaltar(id, si) {
    peces.forEach(function (p) { if (String(p.datos.id) === String(id)) p.el.classList.toggle('resaltado', si); });
    var t = contTarjetas.querySelector('[data-id="' + id + '"]');
    if (t) t.classList.toggle('resaltado', si);
  }

  /* ------------------------------------------------------ modo "Por pez" */

  var seccionAnzuelo = document.getElementById('modo-anzuelo');
  var seccionPez = document.getElementById('modo-pez');
  var botonesModo = Array.prototype.slice.call(document.querySelectorAll('[data-modo]'));
  var botonesPez = Array.prototype.slice.call(document.querySelectorAll('.pez-boton'));
  var resultadoPez = document.getElementById('resultado-pez');
  var ranking = document.getElementById('ranking');
  var tituloRanking = document.getElementById('titulo-ranking');
  var kitEnLinea = document.getElementById('kit-en-linea');

  function cambiarModo(modo) {
    botonesModo.forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.modo === modo ? 'true' : 'false'); });
    seccionAnzuelo.classList.toggle('oculto', modo !== 'anzuelo');
    seccionPez.classList.toggle('oculto', modo !== 'pez');
    if (modo === 'anzuelo') {
      if (!anzueloActual) seleccionarAnzuelo(botonesAnzuelo[0]);
      else { medir(); pintar(); }
      actualizarUrl({ modo: 'anzuelo', anzuelo: anzueloActual && anzueloActual.id });
    } else {
      var activo = botonesPez.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; })[0];
      actualizarUrl({ modo: 'pez', pez: activo && activo.dataset.slug });
    }
  }

  botonesModo.forEach(function (b) { b.addEventListener('click', function () { cambiarModo(b.dataset.modo); }); });

  function seleccionarPez(boton) {
    botonesPez.forEach(function (b) { b.setAttribute('aria-pressed', b === boton ? 'true' : 'false'); });
    var slug = boton.dataset.slug;
    var nombre = boton.textContent.replace('En temporada', '').trim();
    actualizarUrl({ modo: 'pez', pez: slug });
    resultadoPez.classList.remove('oculto');
    tituloRanking.textContent = 'Anzuelos que atraen al ' + nombre.toLowerCase();
    ranking.textContent = '';
    ranking.appendChild(el('p', 'texto-gris', 'Cargando…'));
    fetch(datos.api_anzuelos.replace('SLUG', encodeURIComponent(slug)), { headers: { 'Accept': 'application/json' } })
      .then(function (r) { return r.json(); })
      .then(function (lista) {
        ranking.textContent = '';
        if (!lista.length) { ranking.appendChild(el('p', 'texto-gris', 'Aún no hay anzuelos registrados para este pez.')); return; }
        lista.forEach(function (a, i) {
          var item = el('article', 'ranking-item');
          item.appendChild(el('span', 'pos', String(i + 1)));
          var img = el('img');
          img.src = a.imagen; img.alt = ''; img.width = 60; img.height = 90;
          item.appendChild(img);
          var info = el('div');
          var link = el('a', '', a.nombre);
          link.href = a.url;
          var h = el('h3'); h.appendChild(link);
          info.appendChild(h);
          info.appendChild(estrellas(a.nivel));
          info.appendChild(el('p', 'chico mb0', a.motivo || ''));
          item.appendChild(info);
          var acc = el('div', 'acciones');
          acc.appendChild(el('div', 'precio', '$' + Number(a.precio).toLocaleString('es-MX', { minimumFractionDigits: 2 })));
          var ver = el('button', 'btn btn-borde btn-chico', 'Ver en la pecera');
          ver.type = 'button';
          ver.addEventListener('click', function () {
            var b = botonesAnzuelo.filter(function (x) { return x.dataset.id === String(a.id); })[0];
            cambiarModo('anzuelo');
            if (b) seleccionarAnzuelo(b);
            pecera.scrollIntoView({ behavior: reducido() ? 'auto' : 'smooth', block: 'center' });
          });
          acc.appendChild(ver);
          item.appendChild(acc);
          ranking.appendChild(item);
        });
      })
      .catch(function () { ranking.textContent = 'No pudimos cargar los anzuelos.'; });
    if (window.Kit) window.Kit.renderEn(kitEnLinea, slug);
  }

  botonesPez.forEach(function (b) { b.addEventListener('click', function () { seleccionarPez(b); }); });

  function actualizarUrl(params) {
    if (!window.history || !window.history.replaceState) return;
    var q = [];
    Object.keys(params).forEach(function (k) { if (params[k]) q.push(k + '=' + encodeURIComponent(params[k])); });
    window.history.replaceState(null, '', window.location.pathname + (q.length ? '?' + q.join('&') : ''));
  }

  /* ------------------------------------------------------ inicio */

  if (datos.modo === 'pez') {
    var inicial = botonesPez.filter(function (b) { return b.dataset.slug === datos.pez_inicial; })[0];
    if (inicial) seleccionarPez(inicial);
  } else {
    var elegido = botonesAnzuelo.filter(function (b) { return b.dataset.id === String(datos.anzuelo_inicial); })[0];
    seleccionarAnzuelo(elegido || botonesAnzuelo[0]);
  }
})();
