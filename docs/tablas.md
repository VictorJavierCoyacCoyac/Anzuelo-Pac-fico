# Tablas de la base de datos — Anzuelo Pacífico

Motor: **SQLite 3** (módulo `sqlite3` de Python). Esquema completo en [`schema.sql`](../schema.sql); diagrama en [`diagrama_er.md`](diagrama_er.md).

Convenciones: llaves primarias `id` enteras autoincrementales; fechas en texto ISO (`AAAA-MM-DD HH:MM:SS`, hora local); banderas booleanas como `INTEGER` 0/1; montos en pesos mexicanos (`REAL`), **sin IVA** en el catálogo. Se activa `PRAGMA foreign_keys = ON` en cada conexión.

Índices: `productos(categoria_id)`, `pedidos(usuario_id)`, `pedidos(estado)`, `detalle_pedido(pedido_id)` y, además, `producto_imagenes(producto_id, orden)`, `movimientos_inventario(producto_id)`, `historial_pedido(pedido_id)`, `kit_componentes(kit_id)`, `notificaciones(usuario_id, leida)` y `avisos_reabasto(producto_id)`.

---

## Núcleo de la tienda

### `usuarios`
Clientes y administradores.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | Identificador |
| nombre | TEXT | Nombre completo |
| email | TEXT UNIQUE | Correo (sin distinguir mayúsculas); se usa para iniciar sesión |
| password_hash | TEXT | Hash PBKDF2-SHA256 (600 000 iteraciones) de la contraseña; nunca texto plano |
| telefono | TEXT | Opcional |
| rol | TEXT | `cliente` o `admin` (CHECK) |
| creado_en | TEXT | Fecha de registro |

### `direcciones`
Direcciones de entrega de cada cliente (se guardan al pagar con una dirección nueva).

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| usuario_id | FK → usuarios | Dueño de la dirección |
| calle, colonia, ciudad, estado, cp | TEXT | Domicilio; `cp` de 5 dígitos |
| referencias | TEXT | Indicaciones para el repartidor |
| predeterminada | INTEGER | 1 = se muestra primero |

### `categorias`
Anzuelos, Señuelos, Cañas, Carretes, Líneas, Accesorios y Kits.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| nombre | TEXT | Nombre visible |
| slug | TEXT UNIQUE | Parte de la URL (`/catalogo?cat=anzuelos`) |
| icono | TEXT | Ruta del ícono SVG |

### `productos`
Catálogo con inventario en tiempo real.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| categoria_id | FK → categorias | |
| sku | TEXT UNIQUE | Clave de producto (p. ej. `ANZ-CIR-40`) |
| nombre, slug | TEXT | Nombre y URL amigable (`slug` único) |
| descripcion | TEXT | |
| precio | REAL | Precio sin IVA, `CHECK (precio >= 0)` |
| existencias | INTEGER | Piezas disponibles, `CHECK (existencias >= 0)` |
| stock_minimo | INTEGER | Debajo de este número se genera la alerta |
| imagen | TEXT | Ruta dentro de `static/` |
| tipo_agua | TEXT | `dulce`, `salada` o `ambas` |
| material, tamano, peso_g | | Ficha técnica |
| destacado | INTEGER | 1 = aparece en el inicio |
| activo | INTEGER | 0 = oculto (no se borra para conservar el historial de ventas) |
| creado_en | TEXT | Para ordenar “más nuevo” |

### `producto_imagenes`
Galería de fotos de cada producto (las cañas y carretes tienen varias). `productos.imagen` guarda la principal, que es la que se usa en el catálogo, el carrito y los kits.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| producto_id | FK → productos | Se borra junto con el producto (`ON DELETE CASCADE`) |
| ruta | TEXT | Ruta dentro de `static/` (p. ej. `img/fotos/can-spn-21-1.jpg`) |
| orden | INTEGER | Orden en la galería |
| alt | TEXT | Texto alternativo para lectores de pantalla |
| autor, licencia, fuente_url | TEXT | Crédito de la foto (Wikimedia Commons); NULL si la imagen es propia o la subió el administrador |
| — | UNIQUE(producto_id, ruta) | La misma foto no se repite en un producto |

### `pedidos`
Encabezado de cada compra.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| folio | TEXT UNIQUE | `AP-AAAA-NNNNN` |
| usuario_id | FK → usuarios | Cliente |
| direccion_id | FK → direcciones, NULL | NULL cuando se recoge en tienda |
| tipo_entrega | TEXT | `domicilio` o `tienda` |
| estado | TEXT | `Pendiente de pago`, `Pagado`, `En preparación`, `Enviado`, `Entregado` o `Cancelado` |
| subtotal | REAL | Suma de precio × cantidad |
| descuento_kit | REAL | Descuento por “Arma tu equipo” |
| descuento_cupon | REAL | Descuento del cupón |
| cupon_id | FK → cupones, NULL | Cupón aplicado |
| iva | REAL | 16 % calculado **después** de los descuentos |
| envio | REAL | 0 en tienda o en Culiacán desde $799; si no, $99 |
| total | REAL | subtotal − descuentos + IVA + envío |
| guia_envio | TEXT | Número de guía al pasar a “Enviado” |
| creado_en, actualizado_en | TEXT | |

### `detalle_pedido`
Líneas de cada pedido (precio congelado al momento de la compra).

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| pedido_id | FK → pedidos | |
| producto_id | FK → productos | |
| cantidad | INTEGER | > 0 |
| precio_unitario | REAL | Precio sin IVA al comprar |
| subtotal | REAL | precio_unitario × cantidad |
| kit_pez_id | FK → kits_pez, NULL | Si la línea se vendió como parte de un kit |
| descuento | REAL | Descuento de kit aplicado a la línea |

### `pagos`
Pago **simulado** de cada pedido.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| pedido_id | FK → pedidos | |
| metodo | TEXT | `tarjeta`, `oxxo`, `spei` o `tienda` |
| estado | TEXT | `pendiente`, `aprobado` o `cancelado` |
| referencia | TEXT | OXXO: 14 dígitos · SPEI: concepto de pago |
| marca_tarjeta, ultimos4 | TEXT | Solo marca y últimos 4 dígitos |
| token | TEXT | `tok_` + 24 caracteres aleatorios. **Nunca** se guarda el número completo ni el CVV |
| monto | REAL | Total cobrado |
| vence_en | TEXT | Vencimiento de la referencia OXXO (48 h) |
| creado_en | TEXT | |

### `historial_pedido`
Bitácora de cambios de estado (línea de tiempo del cliente y auditoría del administrador).

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| pedido_id | FK → pedidos | |
| estado_anterior | TEXT | NULL en el primer registro |
| estado_nuevo | TEXT | |
| usuario_id | FK → usuarios | Quién hizo el cambio |
| nota | TEXT | Comentario (p. ej. número de guía) |
| creado_en | TEXT | |

### `movimientos_inventario`
Kardex: cada cambio de existencias deja rastro.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| producto_id | FK → productos | |
| tipo | TEXT | `entrada`, `venta`, `ajuste` o `devolucion` |
| cantidad | INTEGER | Con signo: positivo entra, negativo sale |
| existencia_resultante | INTEGER | Existencias después del movimiento |
| motivo | TEXT | Obligatorio en ajustes |
| usuario_id | FK → usuarios | |
| pedido_id | FK → pedidos, NULL | Venta o devolución que lo originó |
| creado_en | TEXT | |

## Laboratorio de Anzuelos

### `peces`
Las 12 especies del Pacífico mexicano.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| nombre | TEXT | Nombre común |
| slug | TEXT UNIQUE | Nombre de la carpeta de frames |
| nombre_cientifico | TEXT | |
| descripcion | TEXT | |
| carpeta_frames | TEXT | `img/peces/<slug>` con `nado-1..4` e `interesado` (.svg o .png) |
| ancho_px | INTEGER | Ancho base del pez en la pecera |

### `anzuelo_pez`
Relación muchos a muchos entre anzuelos y peces.

| Columna | Tipo | Descripción |
|---|---|---|
| producto_id | PK, FK → productos | El anzuelo |
| pez_id | PK, FK → peces | |
| nivel | INTEGER | Atracción de 1 (★) a 3 (★★★) |
| motivo | TEXT | Frase de por qué lo atrae |

## Funciones de valor agregado

### `kits_pez`
Un kit “Arma tu equipo” por especie.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| pez_id | FK → peces, UNIQUE | Una especie = un kit |
| nombre | TEXT | “Equipo para Róbalo” |
| descuento_pct | REAL | 10 % por omisión (aplica con 2 piezas o más) |
| activo | INTEGER | |

### `kit_componentes`
Piezas del kit y sus alternativas.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| kit_id | FK → kits_pez | |
| producto_id | FK → productos | |
| rol | TEXT | `anzuelo`, `linea`, `plomada` (plomada o flotador) o `senuelo` |
| cantidad | INTEGER | Piezas por kit |
| orden | INTEGER | Orden de presentación |
| alternativa_de | FK → kit_componentes, NULL | Si no es NULL, esta pieza sustituye a la indicada cuando se agota |

### `temporadas`
Calendario “¿Qué pica este mes?” (12 especies × 12 meses = 144 filas).

| Columna | Tipo | Descripción |
|---|---|---|
| pez_id | PK, FK → peces | |
| mes | PK, INTEGER | 1 a 12 |
| intensidad | INTEGER | 0 fuera de temporada, 1 baja, 2 media, 3 alta |

### `cupones`
Promociones de marketing digital.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| codigo | TEXT UNIQUE | Sin distinguir mayúsculas |
| descripcion | TEXT | Texto de la banda promocional |
| tipo | TEXT | `porcentaje` o `monto` |
| valor | REAL | > 0 |
| compra_minima | REAL | Sobre el subtotal ya con descuento por kit |
| inicio, fin | TEXT | Vigencia (`AAAA-MM-DD`, fin incluido) |
| usos_maximos | INTEGER, NULL | Límite total; NULL = sin límite |
| usos_por_cliente | INTEGER | |
| solo_primera_compra | INTEGER | 1 = solo si el cliente no tiene pedidos previos |
| destacado | INTEGER | Se muestra en el inicio |
| activo | INTEGER | |

### `cupon_uso`
Cada uso de un cupón (se borra si el pedido se cancela, para liberar el uso).

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| cupon_id | FK → cupones | |
| usuario_id | FK → usuarios | |
| pedido_id | FK → pedidos, UNIQUE | Un cupón por pedido |
| descuento | REAL | Monto descontado |
| creado_en | TEXT | |

### `avisos_reabasto`
Lista de espera “Avísame cuando llegue”.

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| producto_id | FK → productos | Producto agotado |
| usuario_id | FK → usuarios | |
| creado_en | TEXT | |
| notificado_en | TEXT, NULL | Se llena al llegar mercancía |
| cancelado | INTEGER | El cliente canceló el aviso |
| — | UNIQUE(producto_id, usuario_id) | Un aviso por cliente y producto |

### `notificaciones`
Avisos internos que se ven en la campana del menú (el sitio funciona sin internet, por eso no se mandan correos).

| Columna | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | |
| usuario_id | FK → usuarios | Destinatario |
| mensaje | TEXT | “¡Ya llegó Chaleco salvavidas para adulto!” |
| enlace | TEXT | Ruta interna a la que lleva |
| leida | INTEGER | 0/1 |
| creado_en | TEXT | |
