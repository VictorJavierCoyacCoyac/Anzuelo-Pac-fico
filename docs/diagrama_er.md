# Diagrama Entidad-Relación — Anzuelo Pacífico

Diagrama en **Mermaid** (`erDiagram`). Se puede ver en GitHub, en VS Code con la extensión de Mermaid o pegándolo en <https://mermaid.live> (para exportarlo como imagen al reporte).

```mermaid
erDiagram
    USUARIOS ||--o{ DIRECCIONES : "tiene"
    USUARIOS ||--o{ PEDIDOS : "realiza"
    USUARIOS ||--o{ HISTORIAL_PEDIDO : "registra cambios"
    USUARIOS ||--o{ MOVIMIENTOS_INVENTARIO : "registra"
    USUARIOS ||--o{ CUPON_USO : "usa"
    USUARIOS ||--o{ AVISOS_REABASTO : "pide aviso"
    USUARIOS ||--o{ NOTIFICACIONES : "recibe"

    CATEGORIAS ||--o{ PRODUCTOS : "agrupa"
    PRODUCTOS ||--o{ PRODUCTO_IMAGENES : "galería de fotos"
    PRODUCTOS ||--o{ ANZUELO_PEZ : "atrae (si es anzuelo)"
    PECES ||--o{ ANZUELO_PEZ : "es atraído por"
    PECES ||--|| KITS_PEZ : "tiene un kit"
    PECES ||--o{ TEMPORADAS : "temporada por mes"
    KITS_PEZ ||--o{ KIT_COMPONENTES : "se compone de"
    PRODUCTOS ||--o{ KIT_COMPONENTES : "es pieza de"
    KIT_COMPONENTES |o--o{ KIT_COMPONENTES : "alternativa de"

    DIRECCIONES |o--o{ PEDIDOS : "se envía a"
    PEDIDOS ||--|{ DETALLE_PEDIDO : "contiene"
    PRODUCTOS ||--o{ DETALLE_PEDIDO : "se vende en"
    KITS_PEZ |o--o{ DETALLE_PEDIDO : "línea vendida como kit"
    PEDIDOS ||--o{ PAGOS : "se paga con"
    PEDIDOS ||--o{ HISTORIAL_PEDIDO : "cambia de estado"
    PEDIDOS |o--o{ MOVIMIENTOS_INVENTARIO : "origina"
    PRODUCTOS ||--o{ MOVIMIENTOS_INVENTARIO : "se mueve"
    CUPONES |o--o{ PEDIDOS : "se aplica a"
    CUPONES ||--o{ CUPON_USO : "se usa"
    PEDIDOS ||--o| CUPON_USO : "registra uso"
    PRODUCTOS ||--o{ AVISOS_REABASTO : "en espera"

    USUARIOS {
        int id PK
        text nombre
        text email UK
        text password_hash
        text telefono
        text rol "cliente | admin"
        text creado_en
    }
    DIRECCIONES {
        int id PK
        int usuario_id FK
        text calle
        text colonia
        text ciudad
        text estado
        text cp
        text referencias
        int predeterminada
    }
    CATEGORIAS {
        int id PK
        text nombre
        text slug UK
        text icono
    }
    PRODUCTOS {
        int id PK
        int categoria_id FK
        text sku UK
        text nombre
        text slug UK
        text descripcion
        real precio "sin IVA, >= 0"
        int existencias ">= 0"
        int stock_minimo
        text imagen
        text tipo_agua "dulce | salada | ambas"
        text material
        text tamano
        real peso_g
        int destacado
        int activo
        text creado_en
    }
    PRODUCTO_IMAGENES {
        int id PK
        int producto_id FK
        text ruta
        int orden
        text alt
        text autor "NULL = propia"
        text licencia
        text fuente_url
    }
    PECES {
        int id PK
        text nombre
        text slug UK
        text nombre_cientifico
        text descripcion
        text carpeta_frames
        int ancho_px
    }
    ANZUELO_PEZ {
        int producto_id PK,FK
        int pez_id PK,FK
        int nivel "1 a 3"
        text motivo
    }
    KITS_PEZ {
        int id PK
        int pez_id FK,UK
        text nombre
        real descuento_pct "10 por omisión"
        int activo
    }
    KIT_COMPONENTES {
        int id PK
        int kit_id FK
        int producto_id FK
        text rol "anzuelo | linea | plomada | senuelo"
        int cantidad
        int orden
        int alternativa_de FK "NULL = pieza principal"
    }
    TEMPORADAS {
        int pez_id PK,FK
        int mes PK "1 a 12"
        int intensidad "0 a 3"
    }
    CUPONES {
        int id PK
        text codigo UK
        text descripcion
        text tipo "porcentaje | monto"
        real valor "> 0"
        real compra_minima
        text inicio
        text fin
        int usos_maximos "NULL = sin límite"
        int usos_por_cliente
        int solo_primera_compra
        int destacado
        int activo
    }
    PEDIDOS {
        int id PK
        text folio UK "AP-2026-00001"
        int usuario_id FK
        int direccion_id FK "NULL si recoge"
        text tipo_entrega "domicilio | tienda"
        text estado
        real subtotal
        real descuento_kit
        real descuento_cupon
        int cupon_id FK
        real iva
        real envio
        real total
        text guia_envio
        text creado_en
        text actualizado_en
    }
    DETALLE_PEDIDO {
        int id PK
        int pedido_id FK
        int producto_id FK
        int cantidad
        real precio_unitario
        real subtotal
        int kit_pez_id FK "NULL si no es kit"
        real descuento
    }
    PAGOS {
        int id PK
        int pedido_id FK
        text metodo "tarjeta | oxxo | spei | tienda"
        text estado "pendiente | aprobado | cancelado"
        text referencia
        text marca_tarjeta
        text ultimos4
        text token "tok_ + 24"
        real monto
        text vence_en
        text creado_en
    }
    HISTORIAL_PEDIDO {
        int id PK
        int pedido_id FK
        text estado_anterior
        text estado_nuevo
        int usuario_id FK
        text nota
        text creado_en
    }
    MOVIMIENTOS_INVENTARIO {
        int id PK
        int producto_id FK
        text tipo "entrada | venta | ajuste | devolucion"
        int cantidad "con signo"
        int existencia_resultante
        text motivo
        int usuario_id FK
        int pedido_id FK
        text creado_en
    }
    CUPON_USO {
        int id PK
        int cupon_id FK
        int usuario_id FK
        int pedido_id FK,UK
        real descuento
        text creado_en
    }
    AVISOS_REABASTO {
        int id PK
        int producto_id FK
        int usuario_id FK
        text creado_en
        text notificado_en
        int cancelado
    }
    NOTIFICACIONES {
        int id PK
        int usuario_id FK
        text mensaje
        text enlace
        int leida
        text creado_en
    }
```

**Notas de lectura**

- `||--o{` = uno a muchos (opcional del lado “muchos”); `||--||` = uno a uno; `|o` = el lado “uno” es opcional (la llave foránea admite NULL).
- `ANZUELO_PEZ` resuelve la relación **muchos a muchos** entre anzuelos (productos) y peces; guarda además el nivel de atracción y el motivo.
- `KIT_COMPONENTES.alternativa_de` es una relación **recursiva**: una pieza puede ser la alternativa de otra pieza del mismo kit (se ofrece cuando la principal se agota).
- `AVISOS_REABASTO` tiene una restricción única `(producto_id, usuario_id)`: un aviso activo por cliente y producto.
