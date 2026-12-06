-- Anzuelo Pacífico — esquema SQLite
-- Se ejecuta completo al crear la base (seed.py). Fechas en texto ISO 'AAAA-MM-DD HH:MM:SS'.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS notificaciones;
DROP TABLE IF EXISTS avisos_reabasto;
DROP TABLE IF EXISTS cupon_uso;
DROP TABLE IF EXISTS movimientos_inventario;
DROP TABLE IF EXISTS historial_pedido;
DROP TABLE IF EXISTS pagos;
DROP TABLE IF EXISTS detalle_pedido;
DROP TABLE IF EXISTS pedidos;
DROP TABLE IF EXISTS cupones;
DROP TABLE IF EXISTS temporadas;
DROP TABLE IF EXISTS kit_componentes;
DROP TABLE IF EXISTS kits_pez;
DROP TABLE IF EXISTS anzuelo_pez;
DROP TABLE IF EXISTS producto_imagenes;
DROP TABLE IF EXISTS peces;
DROP TABLE IF EXISTS productos;
DROP TABLE IF EXISTS categorias;
DROP TABLE IF EXISTS direcciones;
DROP TABLE IF EXISTS usuarios;

CREATE TABLE usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre        TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    telefono      TEXT,
    rol           TEXT NOT NULL DEFAULT 'cliente' CHECK (rol IN ('cliente', 'admin')),
    creado_en     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE direcciones (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id     INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    calle          TEXT NOT NULL,
    colonia        TEXT NOT NULL,
    ciudad         TEXT NOT NULL,
    estado         TEXT NOT NULL DEFAULT 'Sinaloa',
    cp             TEXT NOT NULL,
    referencias    TEXT,
    predeterminada INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE categorias (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    slug   TEXT NOT NULL UNIQUE,
    icono  TEXT
);

CREATE TABLE productos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria_id INTEGER NOT NULL REFERENCES categorias(id),
    sku          TEXT NOT NULL UNIQUE,
    nombre       TEXT NOT NULL,
    slug         TEXT NOT NULL UNIQUE,
    descripcion  TEXT,
    precio       REAL NOT NULL CHECK (precio >= 0),
    existencias  INTEGER NOT NULL DEFAULT 0 CHECK (existencias >= 0),
    stock_minimo INTEGER NOT NULL DEFAULT 5,
    imagen       TEXT,
    tipo_agua    TEXT CHECK (tipo_agua IN ('dulce', 'salada', 'ambas')),
    material     TEXT,
    tamano       TEXT,
    peso_g       REAL,
    destacado    INTEGER NOT NULL DEFAULT 0,
    activo       INTEGER NOT NULL DEFAULT 1,
    creado_en    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Galería de cada producto (fotos con su crédito). productos.imagen guarda la principal.
CREATE TABLE producto_imagenes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    ruta        TEXT NOT NULL,                -- dentro de static/
    orden       INTEGER NOT NULL DEFAULT 0,
    alt         TEXT,                         -- texto alternativo
    autor       TEXT,                         -- crédito (NULL = imagen propia)
    licencia    TEXT,
    fuente_url  TEXT,
    UNIQUE (producto_id, ruta)
);

CREATE TABLE peces (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre            TEXT NOT NULL,
    slug              TEXT NOT NULL UNIQUE,
    nombre_cientifico TEXT NOT NULL,
    descripcion       TEXT,
    carpeta_frames    TEXT NOT NULL,          -- p. ej. 'img/peces/pargo-lunarejo'
    ancho_px          INTEGER NOT NULL DEFAULT 150
);

CREATE TABLE anzuelo_pez (
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    pez_id      INTEGER NOT NULL REFERENCES peces(id) ON DELETE CASCADE,
    nivel       INTEGER NOT NULL CHECK (nivel BETWEEN 1 AND 3),
    motivo      TEXT,
    PRIMARY KEY (producto_id, pez_id)
);

-- Valor agregado (7A) que necesitan existir antes que pedidos/detalle
CREATE TABLE kits_pez (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    pez_id        INTEGER NOT NULL UNIQUE REFERENCES peces(id),
    nombre        TEXT NOT NULL,
    descuento_pct REAL NOT NULL DEFAULT 10 CHECK (descuento_pct >= 0 AND descuento_pct <= 50),
    activo        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE kit_componentes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    kit_id         INTEGER NOT NULL REFERENCES kits_pez(id) ON DELETE CASCADE,
    producto_id    INTEGER NOT NULL REFERENCES productos(id),
    rol            TEXT NOT NULL CHECK (rol IN ('anzuelo', 'linea', 'plomada', 'senuelo')),
    cantidad       INTEGER NOT NULL DEFAULT 1 CHECK (cantidad >= 1),
    orden          INTEGER NOT NULL DEFAULT 0,
    alternativa_de INTEGER REFERENCES kit_componentes(id) ON DELETE CASCADE
);

CREATE TABLE temporadas (
    pez_id     INTEGER NOT NULL REFERENCES peces(id) ON DELETE CASCADE,
    mes        INTEGER NOT NULL CHECK (mes BETWEEN 1 AND 12),
    intensidad INTEGER NOT NULL DEFAULT 0 CHECK (intensidad BETWEEN 0 AND 3),
    PRIMARY KEY (pez_id, mes)
);

CREATE TABLE cupones (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo              TEXT NOT NULL UNIQUE COLLATE NOCASE,
    descripcion         TEXT,
    tipo                TEXT NOT NULL CHECK (tipo IN ('porcentaje', 'monto')),
    valor               REAL NOT NULL CHECK (valor > 0),
    compra_minima       REAL NOT NULL DEFAULT 0,
    inicio              TEXT,                 -- 'AAAA-MM-DD'
    fin                 TEXT,                 -- 'AAAA-MM-DD' (incluido)
    usos_maximos        INTEGER,              -- NULL = sin límite
    usos_por_cliente    INTEGER NOT NULL DEFAULT 1,
    solo_primera_compra INTEGER NOT NULL DEFAULT 0,
    destacado           INTEGER NOT NULL DEFAULT 0,
    activo              INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE pedidos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    folio           TEXT NOT NULL UNIQUE,
    usuario_id      INTEGER NOT NULL REFERENCES usuarios(id),
    direccion_id    INTEGER REFERENCES direcciones(id),
    tipo_entrega    TEXT NOT NULL CHECK (tipo_entrega IN ('domicilio', 'tienda')),
    estado          TEXT NOT NULL CHECK (estado IN ('Pendiente de pago', 'Pagado', 'En preparación',
                                                    'Enviado', 'Entregado', 'Cancelado')),
    subtotal        REAL NOT NULL,
    descuento_kit   REAL NOT NULL DEFAULT 0,
    descuento_cupon REAL NOT NULL DEFAULT 0,
    cupon_id        INTEGER REFERENCES cupones(id),
    iva             REAL NOT NULL,
    envio           REAL NOT NULL,
    total           REAL NOT NULL,
    guia_envio      TEXT,
    creado_en       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    actualizado_en  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE detalle_pedido (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id       INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    producto_id     INTEGER NOT NULL REFERENCES productos(id),
    cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario REAL NOT NULL,
    subtotal        REAL NOT NULL,
    kit_pez_id      INTEGER REFERENCES kits_pez(id),
    descuento       REAL NOT NULL DEFAULT 0
);

CREATE TABLE pagos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id     INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    metodo        TEXT NOT NULL CHECK (metodo IN ('tarjeta', 'oxxo', 'spei', 'tienda')),
    estado        TEXT NOT NULL CHECK (estado IN ('pendiente', 'aprobado', 'cancelado')),
    referencia    TEXT,                       -- OXXO: 14 dígitos · SPEI: concepto
    marca_tarjeta TEXT,
    ultimos4      TEXT,
    token         TEXT,                       -- 'tok_' + 24 caracteres; nunca el número completo
    monto         REAL NOT NULL,
    vence_en      TEXT,                       -- OXXO: 48 h después de crear el pedido
    creado_en     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE historial_pedido (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id       INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    estado_anterior TEXT,
    estado_nuevo    TEXT NOT NULL,
    usuario_id      INTEGER REFERENCES usuarios(id),
    nota            TEXT,
    creado_en       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE movimientos_inventario (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id           INTEGER NOT NULL REFERENCES productos(id),
    tipo                  TEXT NOT NULL CHECK (tipo IN ('entrada', 'venta', 'ajuste', 'devolucion')),
    cantidad              INTEGER NOT NULL,   -- con signo: + entra, - sale
    existencia_resultante INTEGER NOT NULL,
    motivo                TEXT,
    usuario_id            INTEGER REFERENCES usuarios(id),
    pedido_id             INTEGER REFERENCES pedidos(id),
    creado_en             TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE cupon_uso (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    cupon_id   INTEGER NOT NULL REFERENCES cupones(id),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    pedido_id  INTEGER NOT NULL UNIQUE REFERENCES pedidos(id) ON DELETE CASCADE,
    descuento  REAL NOT NULL,
    creado_en  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE avisos_reabasto (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id   INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    usuario_id    INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    creado_en     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    notificado_en TEXT,
    cancelado     INTEGER NOT NULL DEFAULT 0,
    UNIQUE (producto_id, usuario_id)
);

CREATE TABLE notificaciones (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    mensaje    TEXT NOT NULL,
    enlace     TEXT,
    leida      INTEGER NOT NULL DEFAULT 0,
    creado_en  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Índices
CREATE INDEX idx_productos_categoria ON productos(categoria_id);
CREATE INDEX idx_producto_imagenes   ON producto_imagenes(producto_id, orden);
CREATE INDEX idx_pedidos_usuario     ON pedidos(usuario_id);
CREATE INDEX idx_pedidos_estado      ON pedidos(estado);
CREATE INDEX idx_detalle_pedido      ON detalle_pedido(pedido_id);
CREATE INDEX idx_movimientos_prod    ON movimientos_inventario(producto_id);
CREATE INDEX idx_historial_pedido    ON historial_pedido(pedido_id);
CREATE INDEX idx_kit_comp_kit        ON kit_componentes(kit_id);
CREATE INDEX idx_notif_usuario       ON notificaciones(usuario_id, leida);
CREATE INDEX idx_avisos_producto     ON avisos_reabasto(producto_id);
