<p align="center"><img src="static/img/logo.png" alt="Anzuelo Pacífico" width="360"></p>

# Anzuelo Pacífico — tienda en línea de artículos de pesca

*“El anzuelo correcto para cada pez del Pacífico.”*

**Autor:** Victor Coyac

> Los pagos son **simulados**: no se cobra dinero real ni se envían productos.

Tienda B2C para pescadores de Sinaloa: catálogo con inventario en tiempo real, carrito, pago simulado (tarjeta, OXXO, SPEI o pago al recoger), panel de administración, **Laboratorio de Anzuelos** con peces animados, kits **“Arma tu equipo”**, calendario **“¿Qué pica este mes?”**, cupones y lista de espera **“Avísame cuando llegue”**.

Hecho con Python + Flask + SQLite, JavaScript sin bibliotecas, fotos de producto con licencia libre e ilustraciones SVG propias. **Funciona sin internet**: no usa CDN, fuentes externas ni servicios de terceros.

## Cómo ejecutarlo

Requisitos: **Python 3.8 o superior** (Linux, macOS o WSL; en Windows nativo ver abajo).

```bash
bash run.sh
```

El script verifica la versión de Python, crea el entorno virtual `.venv`, instala Flask y Flask-WTF, genera `.env` con una `SECRET_KEY` aleatoria, crea la base `anzuelo.db` con datos de demostración (solo la primera vez) y arranca el servidor. Al iniciar muestra dos direcciones:

```
Local:      http://localhost:5000
En tu red:  http://192.168.x.x:5000   ← para abrirlo desde el celular en la misma red WiFi
```

Detener con **Ctrl+C**. Para usar otro intérprete: `PYTHON=python3.9 bash run.sh`.

**Windows sin WSL** (PowerShell, una sola vez y luego solo la última línea):
```powershell
py -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python seed.py
.venv\Scripts\python app.py
```

### Instalación sin internet
En una computadora con internet: `pip download -d vendor -r requirements.txt`. Copia la carpeta `vendor/` dentro del proyecto; `run.sh` la detecta e instala desde ahí.

## Usuarios de prueba

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@anzuelopacifico.test` | `Admin2026!` |
| Cliente (con pedidos y avisos) | `cliente@anzuelopacifico.test` | `Cliente2026!` |
| Clientes extra | `maria@`, `jose@`, `luis@anzuelopacifico.test` | `Cliente2026!` |

## Pagos simulados

| Método | Cómo probarlo | Resultado |
|---|---|---|
| Tarjeta aprobada | `4242 4242 4242 4242`, cualquier fecha futura y CVV de 3 dígitos | Pedido **Pagado** |
| Tarjeta rechazada | `4000 0000 0000 0002` | Mensaje de rechazo, no se crea el pedido |
| OXXO | — | Referencia de 14 dígitos con código de barras; vence en 48 h; pedido **Pendiente de pago** |
| SPEI | — | CLABE y concepto ficticios; pedido **Pendiente de pago** |
| Pago al recoger | Solo con “Recoger en tienda” | Pedido **Pendiente de pago** |

El administrador marca como pagados los pedidos de OXXO, SPEI y tienda desde **Panel → Pedidos**. Nunca se guarda el número completo de la tarjeta ni el CVV: solo marca, últimos 4 dígitos y un token `tok_…`.

## Cupones

| Código | Descuento | Condiciones |
|---|---|---|
| `PRIMERAPESCA` | 15 % | Compra mínima $300, solo primera compra |
| `ENVIOGRATIS` | $99 | Compra mínima $500, 2 usos por cliente |
| `TEMPORADADORADO` | 10 % | Vigente del 1 de junio al 30 de noviembre (sirve para ver el mensaje de cupón vencido) |

## Reglas de negocio

- Precios del catálogo **sin IVA**. Orden del cálculo: subtotal → descuento por kit (10 % con 2 o más piezas del equipo) → cupón → IVA 16 % → envío.
- Envío: **gratis** al recoger en tienda o en Culiacán desde **$799** (monto ya con descuentos, antes de IVA); en otro caso **$99**.
- El inventario se descuenta al crear el pedido y se devuelve si se cancela. Nunca se vende más de lo que hay.
- Productos agotados: botón **“Avísame cuando llegue”**; al registrar una entrada de mercancía se notifica a la lista de espera (campana del menú).

## Comandos útiles

```bash
.venv/bin/python seed.py --reset                       # reiniciar los datos de demostración
.venv/bin/python -m unittest discover -s pruebas -v    # 23 pruebas de aceptación (usan una BD temporal)
.venv/bin/python herramientas/generar_svg.py --todo    # regenerar las ilustraciones SVG
```

### HTTPS opcional (red local)
```bash
mkdir -p certs && openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
  -keyout certs/key.pem -out certs/cert.pem -subj "/CN=anzuelo.local"
HTTPS=1 bash run.sh
```
Con `HTTPS=1` las cookies de sesión llevan la bandera `Secure`. El navegador mostrará una advertencia por ser un certificado autofirmado.

## Fotos de los productos
Los 40 productos tienen **fotos reales** (74 en total; las cañas y los carretes traen 2 o 3) tomadas de **Wikimedia Commons** y **Openverse/Flickr** con licencias libres (dominio público, CC0, CC BY, CC BY-SA y algunas CC BY-NC para uso no comercial). Son fotos ilustrativas del tipo de artículo, no del modelo exacto. Los autores y licencias se muestran bajo cada foto y en la página **/creditos** (enlazada en el pie).

- Archivos: `static/img/fotos/<sku>-<n>.jpg` (800×600, 4:3) y `static/img/fotos/fotos.json` con alt, autor, licencia y enlace de cada una. `seed.py` las carga en la tabla `producto_imagenes`.
- Si un SKU no aparece en `fotos.json`, el producto usa su ilustración SVG.
- Desde **Panel → Productos → Editar → Galería de fotos** se pueden subir más fotos, elegir la principal o quitarlas.

## Imágenes propias de los peces
Cada pez tiene su carpeta en `static/img/peces/<pez>/` con `nado-1` … `nado-4` e `interesado`. Si colocas archivos **.png** con esos nombres, se usan en lugar de los .svg sin cambiar código. Igual con los anzuelos grandes en `static/img/anzuelos/<sku>.png`.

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

Documentación de la base de datos: [`docs/diagrama_er.md`](docs/diagrama_er.md) y [`docs/tablas.md`](docs/tablas.md). Decisiones tomadas donde la especificación no era explícita: [`DECISIONES.md`](DECISIONES.md).

## Seguridad implementada
Contraseñas con hash PBKDF2-SHA256 · token CSRF en todos los formularios y peticiones `fetch` · consultas SQL parametrizadas · escape automático de plantillas · cookies `HttpOnly` y `SameSite=Lax` · sesión de 2 h · bloqueo de 5 min tras 5 intentos de login fallidos · Content-Security-Policy estricta (sin scripts ni estilos en línea) · `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` · validación de archivos subidos por contenido (PNG/JPG/WEBP, máx. 2 MB) · protección contra redirecciones abiertas · verificación de que cada cliente solo vea sus pedidos.

## Limitaciones
Es un prototipo académico: servidor de desarrollo de Flask (no apto para producción), pagos y envíos simulados, notificaciones solo dentro del sitio (sin correo) y el bloqueo de intentos de login se guarda en memoria (se reinicia al reiniciar el servidor). La información de temporadas y atracción de peces es orientativa y con fines didácticos.
