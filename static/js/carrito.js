/* Carrito y checkout. Los totales SIEMPRE los calcula el servidor; aquí solo se muestran. */
(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', function () {
    var AP = window.AP;

    /* Agregar al carrito sin recargar la página (si falla JS, el formulario funciona igual) */
    document.querySelectorAll('form[data-agregar]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var boton = form.querySelector('[type=submit]');
        boton.disabled = true;
        AP.enviar(form.action, new FormData(form)).then(function (r) {
          boton.disabled = false;
          if (r.ok) {
            AP.actualizarCarrito(r.cuenta);
            AP.toast(r.mensaje, 'ok', { url: '/carrito', texto: 'Ver carrito' });
          } else {
            AP.toast(r.mensaje || 'No se pudo agregar.', 'error');
          }
        }).catch(function () { boton.disabled = false; form.submit(); });
      });
    });

    /* En el carrito, cambiar la cantidad actualiza de inmediato */
    document.querySelectorAll('form[data-actualizar] input[name=cantidad]').forEach(function (input) {
      var t = null;
      input.addEventListener('change', function () {
        window.clearTimeout(t);
        t = window.setTimeout(function () { input.form.submit(); }, 350);
      });
    });

    /* ----------------------------- checkout ----------------------------- */
    var checkout = document.getElementById('form-checkout');
    if (!checkout) return;

    var bloqueDomicilio = document.getElementById('bloque-domicilio');
    var bloqueTienda = document.getElementById('bloque-tienda');
    var opcionTienda = document.querySelector('input[name=metodo][value=tienda]');
    var camposNueva = document.getElementById('direccion-nueva');
    var ciudadNueva = document.getElementById('d-ciudad');
    var temporizador = null;

    function valor(nombre) {
      var el = checkout.querySelector('input[name=' + nombre + ']:checked');
      return el ? el.value : '';
    }

    function refrescar() {
      var entrega = valor('entrega') || 'domicilio';
      bloqueDomicilio.classList.toggle('oculto', entrega !== 'domicilio');
      bloqueTienda.classList.toggle('oculto', entrega !== 'tienda');
      // "Pago al recoger" solo con recogida en tienda
      opcionTienda.disabled = entrega !== 'tienda';
      opcionTienda.closest('.opcion').classList.toggle('deshabilitada', entrega !== 'tienda');
      if (opcionTienda.disabled && opcionTienda.checked) {
        opcionTienda.checked = false;
      }
      var dir = valor('direccion_id');
      if (camposNueva) camposNueva.classList.toggle('oculto', entrega !== 'domicilio' || (dir && dir !== 'nueva'));
      var metodo = valor('metodo');
      document.querySelectorAll('[data-metodo]').forEach(function (b) {
        b.classList.toggle('oculto', b.dataset.metodo !== metodo);
      });
      // los campos de tarjeta solo son obligatorios si se paga con tarjeta
      document.querySelectorAll('[data-metodo=tarjeta] input').forEach(function (i) { i.required = metodo === 'tarjeta'; });
      if (camposNueva) {
        camposNueva.querySelectorAll('[data-requerido]').forEach(function (i) {
          i.required = !camposNueva.classList.contains('oculto');
        });
      }
      window.clearTimeout(temporizador);
      temporizador = window.setTimeout(function () { totales(entrega, dir); }, 250);
    }

    function totales(entrega, dir) {
      var q = '?entrega=' + encodeURIComponent(entrega);
      if (entrega === 'domicilio') {
        if (dir && dir !== 'nueva') q += '&direccion_id=' + encodeURIComponent(dir);
        else q += '&ciudad=' + encodeURIComponent(ciudadNueva ? ciudadNueva.value : '');
      }
      fetch('/checkout/resumen' + q, { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (t) {
          Object.keys(t).forEach(function (k) {
            var n = document.querySelector('[data-total="' + k + '"]');
            if (!n) return;
            if (k === 'envio') n.textContent = t[k] > 0 ? AP.dinero(t[k]) : 'Gratis';
            else if (k.indexOf('descuento') === 0) n.textContent = '−' + AP.dinero(t[k]);
            else n.textContent = AP.dinero(t[k]);
          });
          var nota = document.getElementById('nota-envio');
          if (nota) nota.classList.add('oculto');
        }).catch(function () {});
    }

    checkout.addEventListener('change', refrescar);
    if (ciudadNueva) ciudadNueva.addEventListener('input', refrescar);
    refrescar();

    // Formato del número de tarjeta (grupos de 4) y del vencimiento (MM/AA)
    var numero = document.getElementById('t-numero');
    if (numero) numero.addEventListener('input', function () {
      var d = numero.value.replace(/\D/g, '').slice(0, 19);
      numero.value = d.replace(/(.{4})/g, '$1 ').trim();
    });
    var venc = document.getElementById('t-vencimiento');
    if (venc) venc.addEventListener('input', function (e) {
      var d = venc.value.replace(/\D/g, '').slice(0, 4);
      venc.value = d.length > 2 ? d.slice(0, 2) + '/' + d.slice(2) : d;
      if (e.inputType === 'deleteContentBackward' && venc.value.slice(-1) === '/') venc.value = venc.value.slice(0, -1);
    });
    document.querySelectorAll('[data-llenar-tarjeta]').forEach(function (b) {
      b.addEventListener('click', function () {
        numero.value = b.dataset.llenarTarjeta;
        document.getElementById('t-titular').value = 'CLIENTE DE PRUEBA';
        var hoy = new Date();
        venc.value = '12/' + String((hoy.getFullYear() + 3) % 100).padStart(2, '0');
        document.getElementById('t-cvv').value = '123';
      });
    });

    checkout.addEventListener('submit', function () {
      var b = checkout.querySelector('[type=submit]');
      b.disabled = true;
      b.textContent = 'Procesando pago simulado…';
    });
  });
})();
