# Decisiones de implementación

La especificación pide anotar aquí lo que no estaba definido y cómo se resolvió (siempre con la opción más simple que cumpliera el objetivo).

## Base de datos
1. **Columnas adicionales** a las de la especificación, necesarias para reconstruir un pedido sin recalcular:
   - `pedidos.descuento_kit`, `pedidos.descuento_cupon`, `pedidos.cupon_id`.
   - `detalle_pedido.kit_pez_id` y `detalle_pedido.descuento` (qué líneas se vendieron como kit y cuánto se les descontó).
   - `pagos.vence_en` (vencimiento de la referencia OXXO).
   - `cupones.solo_primera_compra` (lo pide la regla de `PRIMERAPESCA`).
   - `cupon_uso.pedido_id` único: un cupón por pedido; al cancelar se borra el uso y el cupón vuelve a estar disponible.
2. `movimientos_inventario.cantidad` lleva **signo** (+ entra, − sale) y guarda `existencia_resultante`, para que el kárdex se lea sin cálculos.
3. Restricciones `CHECK` en estados, métodos de pago, roles, `precio >= 0` y `existencias >= 0`, como segunda barrera además de la validación en Python.
4. Fechas como texto ISO en hora local (SQLite no tiene tipo fecha).
5. Productos que ya tienen ventas no se borran: se **desactivan** (`activo = 0`) para no romper el historial.

## Reglas de negocio
6. El envío gratis desde $799 se evalúa sobre el monto **después de descuentos y antes de IVA** (el mismo monto con el que se muestran los precios del catálogo).
7. La compra mínima de un cupón se compara con el subtotal ya con el descuento por kit.
8. El descuento por kit (10 %) aplica cuando el cliente se lleva **2 o más piezas** del mismo equipo; si quita piezas hasta quedar con una, el descuento desaparece.
9. Si una pieza del kit está agotada, se ofrece automáticamente su **alternativa** (`alternativa_de`) con un aviso “Sustituye a…”. Si no hay alternativa con existencias, la pieza aparece desmarcada y deshabilitada.
10. El inventario se aparta **al crear el pedido** (incluso OXXO/SPEI pendientes de pago) con `UPDATE … WHERE existencias >= ?` dentro de una transacción `BEGIN IMMEDIATE`. Así dos compras simultáneas nunca venden la misma última pieza. Cancelar devuelve el inventario.
11. Folio `AP-AAAA-NNNNN`, consecutivo por año.
12. Recoger en tienda omite el estado “Enviado” (Preparación → Entregado). “Pago al recoger” solo se habilita con entrega en tienda.
13. Al pasar a “Enviado” el número de guía es obligatorio.
14. Las notificaciones son **internas** (campana del menú), porque el sitio debe funcionar sin internet; no se envían correos.
15. Calendario de temporadas: temporada alta = intensidad 3, temporada = 2; las especies que se pescan todo el año pero tienen temporada alta valen 1 el resto del año. El texto aclara que es **información orientativa con fines didácticos**.
16. El filtro “por pez” del catálogo incluye los anzuelos que atraen a ese pez **y** las piezas de su kit (línea, plomada, señuelo).
17. El laboratorio muestra los anzuelos en el orden de clases A–F de la especificación; los anzuelos nuevos creados desde el panel aparecen después con la siguiente letra.

## Pagos simulados
18. Tarjeta: se valida con el algoritmo de **Luhn**, vencimiento futuro y CVV de 3–4 dígitos. Solo se aprueba `4242 4242 4242 4242`; `4000 0000 0000 0002` simula un rechazo del banco; cualquier otra tarjeta válida recibe un mensaje de “modo de prueba”. Se guarda únicamente marca, últimos 4 dígitos y un token `tok_` + 24 hex.
19. OXXO: referencia de 14 dígitos con código de barras **ITF (Interleaved 2 of 5)** dibujado en SVG por el servidor; vence en 48 h.
20. SPEI: CLABE ficticia `646180157000000004` y el folio como concepto.

## Seguridad
21. Cerrar sesión es **POST** con token CSRF (un GET no puede cerrar la sesión desde otro sitio); un GET a `/cuenta/logout` muestra una página de confirmación.
22. Límite de intentos de login **en memoria** (5 fallos por IP o por correo → 5 minutos). Es suficiente para un servidor de un solo proceso; se reinicia al reiniciar el servidor.
23. La CSP no permite estilos ni scripts en línea: los datos para JavaScript van en `<script type="application/json">` y las barras/gráficas usan clases o SVG.
24. Imágenes subidas desde el panel: solo **PNG, JPG o WEBP**, máximo 2 MB, verificadas por su contenido (firma del archivo) y guardadas con nombre aleatorio en `static/img/productos/subidas/`.
25. `SECRET_KEY` se lee de `.env` (lo crea `run.sh`). Si falta, se genera una temporal y se avisa en consola (las sesiones se pierden al reiniciar).
26. Se usa el servidor de desarrollo de Werkzeug (`threaded=True`) porque basta para una demostración local con `bash run.sh`; no se agregó un servidor WSGI para no sumar dependencias.

## Archivos y páginas adicionales
27. Además de los archivos de la especificación se agregaron:
   - `servicios.py` (lógica de negocio compartida) y `seguridad.py` (sesión, permisos y límite de intentos), para no repetir código en los blueprints.
   - `static/js/comun.js` (CSRF, avisos tipo *toast*, menú móvil, contadores de cantidad).
   - `templates/equipo.html`: página `/equipo/<pez>` que funciona **sin JavaScript** como alternativa al diálogo del kit.
   - `templates/admin/kit.html`, `admin/movimiento.html` y `admin/temporadas.html`: edición de kits, registro de entradas/ajustes y edición del calendario.
   - `herramientas/generar_svg.py`: genera todas las ilustraciones (logo, íconos, 40 productos, 6 anzuelos y 12 peces × 5 cuadros). Las imágenes son propias y no dependen de internet.
   - `pruebas/test_aceptacion.py`: 23 pruebas automáticas (las 20 de la sección 14, 2 de la galería de fotos y 1 del registro sencillo).
28. Los cuadros de los peces se buscan primero como `.png` y luego como `.svg`, para poder sustituir las ilustraciones por dibujos propios sin tocar código.
29. Tipografía: fuentes del sistema (`system-ui`, Segoe UI, Roboto…), ya que no se permiten fuentes externas.

## Fotos de productos (segunda versión)
30. Las ilustraciones SVG de los productos se reemplazaron por **fotos reales** con licencia libre, porque en una tienda en línea la foto real genera más confianza. Se eligieron a mano entre unas 2 000 candidatas de Wikimedia Commons (por categorías curadas, no por búsqueda de texto) y de Openverse (fotos de Flickr). Se excluyeron las licencias **ND** (sin obras derivadas) porque las fotos se recortan; las **NC** se aceptaron por ser un proyecto escolar sin fines de lucro.
31. Son fotos **ilustrativas del tipo de artículo**, no del modelo exacto (no existen fotos libres de “Anzuelo Kahle 1/0 paq. 12”); la página de créditos lo aclara.
32. Todas se normalizan a **800×600 (4:3) JPG**. Las fotos verticales o muy panorámicas no se recortan: se centran sobre una versión difuminada de la misma foto, para que el catálogo se vea parejo sin cortar el producto.
33. Nueva tabla `producto_imagenes` (galería con crédito por foto). `productos.imagen` se conserva como la foto **principal** para no cambiar el catálogo, el carrito ni los kits.
34. Las cañas y carretes llevan 2–3 fotos (producto completo, detalle del carrete o mango, y en uso); el resto 1–2.
35. Las licencias CC BY piden reconocer al autor: se muestra “Foto: autor · licencia” bajo la foto de la ficha y una tabla completa en `/creditos`. El logo, los íconos, los anzuelos del laboratorio y los peces animados siguen siendo ilustraciones propias (los peces necesitan cuadros dibujados para animarse).
36. La prueba de “sin recursos externos” ahora revisa solo lo que el navegador **descarga** (`src` y `<link href>`); los enlaces `<a>` a las páginas de origen de las fotos sí se permiten.


## Logo definitivo
37. El logo dibujado por el generador se reemplazó por el logo del equipo (`logo.png`, la bolsa con el pez vela). Se le quitó el fondo beige: en la bolsa solo el fondo exterior (para conservar el pez y las olas, que son del mismo tono) y en el texto también los huecos de las letras. Queda en `static/img/logo.png` (400×176, transparente); el ícono de la pestaña y de “agregar a inicio” en celular es la bolsa sola (`logo-icono.png`, `logo-icono-180.png`). En el pie, que es azul oscuro, el logo va sobre un recuadro beige para que el texto se lea.

## Ajustes finales
38. Se quitó del pie el recuadro “Proyecto académico”. Se conserva en el pie el enlace **Créditos de fotos**, porque varias licencias (CC BY y CC BY-SA) exigen reconocer al autor. El aviso de **modo de prueba** del pago se mantiene para que nadie escriba una tarjeta real.
39. **Registro sencillo** para la simulación: solo nombre, correo y contraseña (sin teléfono ni “repite la contraseña”), con botón para mostrar la contraseña y otro para **llenar con datos ficticios** (nombre, correo `@prueba.test` y contraseña visible para anotarla). El mismo formulario aparece junto a “Iniciar sesión”, así quien llega al pago sin cuenta la crea ahí y regresa al pago con su carrito. La regla de contraseña (8 caracteres con letras y números) y el hash no cambian.

