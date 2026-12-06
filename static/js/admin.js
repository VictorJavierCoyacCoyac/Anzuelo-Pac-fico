/* Panel de administración: ayudas de formulario (todo se valida otra vez en el servidor). */
(function () {
  'use strict';

  function slugify(t) {
    return t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
      .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  }

  document.addEventListener('DOMContentLoaded', function () {
    /* Producto: slug automático y sección de peces solo para anzuelos */
    var form = document.getElementById('form-producto');
    if (form) {
      var nombre = document.getElementById('nombre');
      var slug = document.getElementById('slug');
      var cat = document.getElementById('categoria_id');
      var peces = document.getElementById('seccion-peces');
      nombre.addEventListener('input', function () {
        if (slug.dataset.auto === 'si') slug.value = slugify(nombre.value);
      });
      slug.addEventListener('input', function () { slug.dataset.auto = 'no'; });
      function alternarPeces() {
        var op = cat.options[cat.selectedIndex];
        peces.classList.toggle('oculto', !op || op.dataset.slug !== 'anzuelos');
      }
      cat.addEventListener('change', alternarPeces);
      alternarPeces();
      var archivo = document.getElementById('imagen_archivo');
      var elegir = document.getElementById('imagen');
      var vista = document.getElementById('vista-imagen');
      if (elegir && vista) elegir.addEventListener('change', function () {
        if (elegir.value) vista.src = '/static/' + elegir.value;
      });
      if (archivo) archivo.addEventListener('change', function () {
        if (archivo.files[0] && archivo.files[0].size > 2 * 1024 * 1024) {
          window.alert('La imagen pesa más de 2 MB.');
          archivo.value = '';
        }
      });
    }

    /* Movimiento de inventario: ayuda según el tipo */
    var mov = document.getElementById('form-movimiento');
    if (mov) {
      var ayuda = document.getElementById('ayuda-cantidad');
      var cantidad = document.getElementById('cantidad');
      var refrescar = function () {
        var tipo = mov.querySelector('input[name=tipo]:checked').value;
        ayuda.textContent = tipo === 'entrada' ? 'Piezas que llegaron (número positivo).'
          : 'Usa un número negativo para restar (p. ej. −2 por merma) o positivo para sumar.';
        cantidad.min = tipo === 'entrada' ? '1' : '';
      };
      mov.addEventListener('change', refrescar);
      refrescar();
    }

    /* Pedido: número de guía al pasar a "Enviado" y confirmación al cancelar */
    var est = document.getElementById('form-estado');
    if (est) {
      var sel = document.getElementById('nuevo-estado');
      var campoGuia = document.getElementById('campo-guia');
      var guia = document.getElementById('guia');
      var cambiar = function () {
        var enviado = sel.value === 'Enviado';
        campoGuia.classList.toggle('oculto', !enviado);
        guia.required = enviado;
      };
      sel.addEventListener('change', cambiar);
      cambiar();
      est.addEventListener('submit', function (e) {
        if (sel.value === 'Cancelado' && !window.confirm(est.dataset.confirmarCancelar)) e.preventDefault();
      });
    }
  });
})();
