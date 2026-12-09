<p align="center"><img src="static/img/logo.png" alt="Anzuelo Pacífico" width="360"></p>

# Anzuelo Pacífico — tienda en línea de artículos de pesca

*“El anzuelo correcto para cada pez del Pacífico.”*

**Autor:** Victor Coyac

Una tienda en línea pensada para los pescadores de Sinaloa. Trae catálogo con inventario en tiempo real, carrito, pago simulado (tarjeta, OXXO, SPEI o pago al recoger) y panel de administración. Además tiene unos extras: el **Laboratorio de Anzuelos** con peces animados, los kits **“Arma tu equipo”**, el calendario **“¿Qué pica este mes?”**, cupones y la lista de espera **“Avísame cuando llegue”**.

Está hecha con Python + Flask + SQLite y JavaScript puro, sin bibliotecas. Las fotos de producto tienen licencia libre y las ilustraciones SVG son propias. Tampoco depende de nada externo: no usa CDN, fuentes de Google ni servicios de terceros.

## Cómo echarla a andar

Solo necesitas **Python 3.8 o más nuevo** (Linux, macOS o WSL).

```bash
bash run.sh
```

El script se encarga de todo: revisa tu versión de Python, crea el entorno virtual `.venv`, instala Flask y Flask-WTF, genera un `.env` con una `SECRET_KEY` aleatoria, arma la base `anzuelo.db` con datos de demostración (solo la primera vez) y levanta el servidor. Al arrancar te enseña dos direcciones:

```
Local:      http://localhost:5000
En tu red:  http://192.168.x.x:5000   ← para abrirla desde el celular en la misma red WiFi
```

Para detenerla, **Ctrl+C**. Si quieres usar otro intérprete: `PYTHON=python3.9 bash run.sh`.

## Usuarios de prueba

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@anzuelopacifico.test` | `Admin2026!` |
| Cliente (ya tiene pedidos y avisos) | `cliente@anzuelopacifico.test` | `Cliente2026!` |
| Clientes extra | `maria@`, `jose@`, `luis@anzuelopacifico.test` | `Cliente2026!` |

También puedes crear tu propia cuenta desde **Crear cuenta**; hay un botón que la llena con datos inventados.

## Pagos de prueba

| Método | Cómo probarlo | Qué pasa |
|---|---|---|
| Tarjeta aprobada | `4242 4242 4242 4242`, cualquier fecha futura y un CVV de 3 dígitos | El pedido queda **Pagado** |
| Tarjeta rechazada | `4000 0000 0000 0002` | Sale el mensaje de rechazo y no se crea el pedido |
| OXXO | — | Te da una referencia de 14 dígitos con código de barras que vence en 48 h; el pedido queda **Pendiente de pago** |
| SPEI | — | Te da una CLABE y un concepto ficticios; el pedido queda **Pendiente de pago** |
| Pago al recoger | Solo si eliges “Recoger en tienda” | El pedido queda **Pendiente de pago** |

Los pedidos de OXXO, SPEI y tienda los marca como pagados el administrador en **Panel → Pedidos**. De la tarjeta nunca se guarda el número completo ni el CVV: solo la marca, los últimos 4 dígitos y un token `tok_…`.

## Cupones

| Código | Descuento | Condiciones |
|---|---|---|
| `PRIMERAPESCA` | 15 % | Compra mínima de $300, solo en tu primera compra |
| `ENVIOGRATIS` | $99 | Compra mínima de $500, 2 usos por cliente |
| `TEMPORADADORADO` | 10 % | Vale del 1 de junio al 30 de noviembre (sirve para ver el mensaje de cupón vencido) |

## Cómo se calculan las cosas

- Los precios del catálogo van **sin IVA**. El cálculo va en este orden: subtotal → descuento por kit (10 % si llevas 2 o más piezas del equipo) → cupón → IVA 16 % → envío.
- El envío es **gratis** si recoges en tienda, o en Culiacán a partir de **$799** (con descuentos ya aplicados y antes de IVA). Si no, cuesta **$99**.
- El inventario se descuenta en cuanto se crea el pedido y regresa si se cancela, así que nunca se vende más de lo que hay.
- Si algo está agotado aparece el botón **“Avísame cuando llegue”**. Cuando el admin registra una entrada de mercancía, a todos los de la lista de espera les llega el aviso (en la campanita del menú).

## Comandos útiles

```bash
.venv/bin/python seed.py --reset                       # reinicia los datos de demostración
.venv/bin/python -m unittest discover -s pruebas -v    # corre las 23 pruebas de aceptación (usan una BD temporal)
.venv/bin/python herramientas/generar_svg.py --todo    # vuelve a generar las ilustraciones SVG
```

## Fotos de los productos

Los 40 productos tienen **fotos reales**, 74 en total, porque las cañas y los carretes traen 2 o 3. Salieron de **Wikimedia Commons** y **Openverse/Flickr** con licencias libres (dominio público, CC0, CC BY, CC BY-SA y algunas CC BY-NC, que son solo para uso no comercial). Ojo: muestran el tipo de artículo, no el modelo exacto. El autor y la licencia de cada foto aparecen debajo de ella y en la página **/creditos** (está enlazada en el pie).

- Las fotos viven en `static/img/fotos/<sku>-<n>.jpg` (800×600, 4:3). En `static/img/fotos/fotos.json` está el alt, autor, licencia y enlace de cada una, y `seed.py` las carga a la tabla `producto_imagenes`.
- Si un SKU no aparece en `fotos.json`, el producto usa su ilustración SVG.
- En **Panel → Productos → Editar → Galería de fotos** puedes subir más fotos, escoger la principal o quitarlas.

## Peces e ilustraciones

Los peces, los anzuelos grandes del laboratorio, los iconos de categoría y las ilustraciones de respaldo de los productos no se sacaron de ningún lado: son SVG dibujados por código en `herramientas/generar_svg.py`, con formas geométricas y la paleta de la tienda. Cada pez tiene 4 cuadros de nado y uno de “interesado”, y `static/js/laboratorio.js` los anima: va alternando los cuadros y los mueve por la pecera.

¿Quieres usar tus propios dibujos? Cada pez tiene su carpeta en `static/img/peces/<pez>/` con `nado-1` … `nado-4` e `interesado`. Si pones archivos **.png** con esos nombres, se usan en lugar de los .svg sin tocar código. Lo mismo con los anzuelos grandes en `static/img/anzuelos/<sku>.png`.

## Estructura

```
app.py            arranque, cabeceras de seguridad, manejo de errores
config.py         configuración y constantes de negocio
db.py             conexión SQLite y transacciones
servicios.py      lógica de negocio (carrito, cupones, kits, inventario, pagos)
seguridad.py      sesión, permisos, límite de intentos de login
seed.py           datos de demostración          schema.sql   esquema de la BD
blueprints/       tienda, carrito/checkout, cuenta, admin
templates/        páginas Jinja2                 static/      CSS, JS e imágenes SVG
pruebas/          pruebas de aceptación          docs/        diagrama E-R y tablas
herramientas/     generador de ilustraciones SVG
```

La base de datos está documentada en [`docs/diagrama_er.md`](docs/diagrama_er.md) y [`docs/tablas.md`](docs/tablas.md). Las decisiones que tomé donde la especificación no decía nada están en [`DECISIONES.md`](DECISIONES.md).

## Seguridad

Contraseñas con hash PBKDF2-SHA256 · token CSRF en todos los formularios y peticiones `fetch` · consultas SQL parametrizadas · escape automático en las plantillas · cookies `HttpOnly` y `SameSite=Lax` · sesión de 2 h · bloqueo de 5 min después de 5 intentos de login fallidos · Content-Security-Policy estricta (nada de scripts ni estilos en línea) · `X-Frame-Options: DENY`, `nosniff` y `Referrer-Policy` · los archivos subidos se validan por su contenido (PNG/JPG/WEBP, máx. 2 MB) · protección contra redirecciones abiertas · cada cliente solo puede ver sus propios pedidos.
