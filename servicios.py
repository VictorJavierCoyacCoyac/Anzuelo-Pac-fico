"""Reglas de negocio compartidas por los blueprints.

Aquí viven los cálculos que nunca deben hacerse en el navegador: totales del
carrito, descuentos por kit, validación de cupones, inventario, cambios de
estado de pedidos y notificaciones de reabasto.
"""
import os
import re
import secrets
import unicodedata
from datetime import date, datetime, timedelta

from flask import current_app, session

from db import ahora

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MESES_CORTOS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

ESTADOS = ["Pendiente de pago", "Pagado", "En preparación", "Enviado", "Entregado"]
CANCELADO = "Cancelado"
TODOS_LOS_ESTADOS = ESTADOS + [CANCELADO]

ROLES_KIT = [("anzuelo", "Anzuelo"), ("linea", "Línea"),
             ("plomada", "Plomada o flotador"), ("senuelo", "Señuelo")]
NOMBRE_ROL = dict(ROLES_KIT)

METODOS_PAGO = {"tarjeta": "Tarjeta (prueba)", "oxxo": "OXXO (referencia)",
                "spei": "Transferencia SPEI", "tienda": "Pago al recoger"}


class ErrorNegocio(Exception):
    """Error con mensaje apto para mostrarse al usuario."""


# ---------------------------------------------------------------- utilidades

def slugify(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", "-", texto).strip("-").lower()
    return texto or "producto"


def dinero(valor):
    return "${:,.2f}".format(float(valor or 0))


def redondear(valor):
    return round(float(valor) + 1e-9, 2)


def es_culiacan(ciudad):
    return slugify(ciudad) == slugify(current_app.config["CIUDAD_ENVIO_GRATIS"])


def insignia_existencias(existencias):
    """(texto, clase CSS) de la insignia de existencias."""
    n = int(existencias or 0)
    if n <= 0:
        return "Agotado", "agotado"
    if n == 1:
        return "Última pieza", "pocas"
    if n <= 3:
        return "Últimas {} piezas".format(n), "pocas"
    return "Disponible", "disponible"


def mes_actual():
    return date.today().month


# ------------------------------------------------------------- peces / frames

def galeria_producto(db, p):
    """Imágenes del producto en orden; la principal (productos.imagen) siempre va primero."""
    filas = [dict(r) for r in db.execute(
        "SELECT ruta, alt, autor, licencia, fuente_url FROM producto_imagenes "
        "WHERE producto_id = ? ORDER BY orden, id", (p["id"],))]
    principal = [f for f in filas if f["ruta"] == p["imagen"]]
    resto = [f for f in filas if f["ruta"] != p["imagen"]]
    if not principal:
        principal = [{"ruta": p["imagen"], "alt": p["nombre"], "autor": None,
                      "licencia": None, "fuente_url": None}]
    return principal + resto


def frames_de_pez(pez):
    """Rutas (relativas a /static) de los 4 frames de nado y el 'interesado'.

    Se acepta .png o .svg con el mismo nombre: si el alumno pone un PNG, gana.
    """
    carpeta = pez["carpeta_frames"]
    base = os.path.join(current_app.static_folder, carpeta)

    def ruta(nombre):
        for ext in (".png", ".svg"):
            if os.path.isfile(os.path.join(base, nombre + ext)):
                return "{}/{}{}".format(carpeta, nombre, ext)
        return "{}/{}.svg".format(carpeta, nombre)

    nado = [ruta("nado-{}".format(i)) for i in range(1, 5)]
    return nado, ruta("interesado")


def intensidades_mes(db, mes):
    """{pez_id: intensidad} para un mes."""
    return {r["pez_id"]: r["intensidad"] for r in
            db.execute("SELECT pez_id, intensidad FROM temporadas WHERE mes = ?", (mes,))}


def ids_en_temporada(db, mes=None):
    mes = mes or mes_actual()
    return {pid for pid, i in intensidades_mes(db, mes).items() if i >= 2}


def peces_en_temporada(db, mes=None):
    """Peces con intensidad >= 2 en el mes, con su mejor anzuelo."""
    mes = mes or mes_actual()
    filas = db.execute(
        """SELECT p.*, t.intensidad FROM peces p
           JOIN temporadas t ON t.pez_id = p.id AND t.mes = ?
           WHERE t.intensidad >= 2
           ORDER BY t.intensidad DESC, p.nombre""", (mes,)).fetchall()
    res = []
    for f in filas:
        d = dict(f)
        d["frames"], d["frame_interesado"] = frames_de_pez(f)
        d["mejor_anzuelo"] = mejor_anzuelo(db, f["id"])
        res.append(d)
    return res


def mejor_anzuelo(db, pez_id):
    return db.execute(
        """SELECT pr.*, ap.nivel, ap.motivo FROM anzuelo_pez ap
           JOIN productos pr ON pr.id = ap.producto_id
           WHERE ap.pez_id = ? AND pr.activo = 1
           ORDER BY ap.nivel DESC, pr.precio ASC LIMIT 1""", (pez_id,)).fetchone()


# ---------------------------------------------------------------------- kits

def kit_de_pez(db, slug_pez):
    """Arma el kit de un pez resolviendo piezas agotadas con su alternativa.

    Devuelve None si el pez no existe o no tiene kit activo.
    """
    pez = db.execute("SELECT * FROM peces WHERE slug = ?", (slug_pez,)).fetchone()
    if not pez:
        return None
    kit = db.execute("SELECT * FROM kits_pez WHERE pez_id = ? AND activo = 1",
                     (pez["id"],)).fetchone()
    if not kit:
        return None
    comps = db.execute(
        """SELECT kc.*, pr.nombre, pr.slug, pr.precio, pr.existencias, pr.imagen, pr.activo
           FROM kit_componentes kc JOIN productos pr ON pr.id = kc.producto_id
           WHERE kc.kit_id = ? ORDER BY kc.orden, kc.id""", (kit["id"],)).fetchall()
    principales = [c for c in comps if c["alternativa_de"] is None]
    orden_rol = {r: i for i, (r, _) in enumerate(ROLES_KIT)}
    principales.sort(key=lambda c: (orden_rol.get(c["rol"], 9), c["orden"]))

    piezas = []
    for c in principales:
        alternativas = [a for a in comps if a["alternativa_de"] == c["id"]]
        elegido, sustituye = c, None
        if not c["activo"] or c["existencias"] < c["cantidad"]:
            disponibles = [a for a in alternativas
                           if a["activo"] and a["existencias"] >= a["cantidad"]]
            if disponibles:
                elegido, sustituye = disponibles[0], c
        disponible = bool(elegido["activo"] and elegido["existencias"] >= elegido["cantidad"])
        piezas.append({
            "componente_id": elegido["id"],
            "rol": c["rol"],
            "rol_nombre": NOMBRE_ROL.get(c["rol"], c["rol"]),
            "cantidad": elegido["cantidad"],
            "disponible": disponible,
            "producto": {
                "id": elegido["producto_id"], "nombre": elegido["nombre"],
                "slug": elegido["slug"], "precio": elegido["precio"],
                "existencias": elegido["existencias"], "imagen": elegido["imagen"],
            },
            "sustituye_a": ({"nombre": sustituye["nombre"], "slug": sustituye["slug"]}
                            if sustituye else None),
            # ids válidos para este rol (principal + alternativas)
            "_validos": [c["producto_id"]] + [a["producto_id"] for a in alternativas],
        })
    nado, interesado = frames_de_pez(pez)
    return {
        "kit": {"id": kit["id"], "nombre": kit["nombre"],
                "descuento_pct": kit["descuento_pct"]},
        "pez": {"id": pez["id"], "slug": pez["slug"], "nombre": pez["nombre"],
                "cientifico": pez["nombre_cientifico"], "frames": nado,
                "frame_interesado": interesado},
        "piezas": piezas,
    }


def kit_para_json(kit):
    """Quita los campos internos antes de mandar el kit al navegador."""
    copia = dict(kit)
    copia["piezas"] = [{k: v for k, v in p.items() if not k.startswith("_")}
                       for p in kit["piezas"]]
    return copia


# ------------------------------------------------------------------- carrito

def carrito_sesion():
    car = session.get("carrito")
    if not isinstance(car, dict):
        car = {"items": [], "cupon": None}
    car.setdefault("items", [])
    car.setdefault("cupon", None)
    return car


def guardar_carrito(car):
    session["carrito"] = car
    session.modified = True


def cuenta_articulos(car=None):
    car = car or carrito_sesion()
    return sum(int(i.get("c", 0)) for i in car["items"])


def validar_cupon(db, codigo, usuario_id, base):
    """Devuelve (cupon, None) si aplica, o (None, motivo) si se rechaza."""
    codigo = (codigo or "").strip()
    if not codigo:
        return None, "Escribe un código de cupón."
    c = db.execute("SELECT * FROM cupones WHERE codigo = ?", (codigo,)).fetchone()
    if not c:
        return None, "El cupón «{}» no existe.".format(codigo.upper())
    if not c["activo"]:
        return None, "El cupón {} no está activo.".format(c["codigo"])
    hoy = date.today().isoformat()
    if c["inicio"] and hoy < c["inicio"]:
        return None, "El cupón {} todavía no está vigente: empieza el {}.".format(
            c["codigo"], fecha_larga(c["inicio"]))
    if c["fin"] and hoy > c["fin"]:
        return None, "El cupón {} venció el {}.".format(c["codigo"], fecha_larga(c["fin"]))
    if base + 1e-9 < c["compra_minima"]:
        return None, ("El cupón {} requiere una compra mínima de {} (tu subtotal con "
                      "descuentos es de {}).").format(c["codigo"], dinero(c["compra_minima"]),
                                                      dinero(base))
    if c["usos_maximos"] is not None:
        usados = db.execute("SELECT COUNT(*) FROM cupon_uso WHERE cupon_id = ?",
                            (c["id"],)).fetchone()[0]
        if usados >= c["usos_maximos"]:
            return None, "El cupón {} ya alcanzó su límite de usos.".format(c["codigo"])
    if usuario_id:
        propios = db.execute("SELECT COUNT(*) FROM cupon_uso WHERE cupon_id = ? AND usuario_id = ?",
                             (c["id"], usuario_id)).fetchone()[0]
        if propios >= c["usos_por_cliente"]:
            return None, "Ya usaste el cupón {} en un pedido anterior.".format(c["codigo"])
        if c["solo_primera_compra"]:
            previos = db.execute(
                "SELECT COUNT(*) FROM pedidos WHERE usuario_id = ? AND estado <> ?",
                (usuario_id, CANCELADO)).fetchone()[0]
            if previos:
                return None, "El cupón {} es solo para tu primera compra.".format(c["codigo"])
    return c, None


def descuento_de_cupon(cupon, base):
    if cupon["tipo"] == "porcentaje":
        return redondear(base * cupon["valor"] / 100.0)
    return redondear(min(cupon["valor"], base))


def resumen_carrito(db, car, usuario_id=None, entrega=None, ciudad=None):
    """Calcula el carrito completo en el servidor.

    Orden: subtotal → descuento por kit → descuento por cupón → IVA 16 % → envío.
    Los precios del catálogo están capturados sin IVA.
    """
    cfg = current_app.config
    items = car.get("items", [])
    ids = sorted({int(i["p"]) for i in items})
    productos = {}
    if ids:
        marcas = ",".join("?" * len(ids))
        for r in db.execute("SELECT * FROM productos WHERE activo = 1 AND id IN ({})".format(marcas), ids):
            productos[r["id"]] = r

    lineas = []
    for it in items:
        p = productos.get(int(it["p"]))
        if not p:
            continue
        cant = int(it["c"])
        lineas.append({
            "producto": p, "cantidad": cant, "kit_id": it.get("k"),
            "precio": p["precio"], "subtotal": redondear(p["precio"] * cant),
            "descuento": 0.0, "excede": cant > p["existencias"],
        })

    grupos = []
    for kit_id in sorted({l["kit_id"] for l in lineas if l["kit_id"]}):
        kit = db.execute("""SELECT k.*, pe.nombre AS pez_nombre, pe.slug AS pez_slug
                            FROM kits_pez k JOIN peces pe ON pe.id = k.pez_id
                            WHERE k.id = ?""", (kit_id,)).fetchone()
        piezas = [l for l in lineas if l["kit_id"] == kit_id]
        aplica = bool(kit and kit["activo"] and len(piezas) >= 2)
        if aplica:
            for l in piezas:
                l["descuento"] = redondear(l["subtotal"] * kit["descuento_pct"] / 100.0)
        grupos.append({
            "kit_id": kit_id, "kit": kit, "lineas": piezas, "aplica": aplica,
            "subtotal": redondear(sum(l["subtotal"] for l in piezas)),
            "descuento": redondear(sum(l["descuento"] for l in piezas)),
        })
    sueltas = [l for l in lineas if not l["kit_id"]]

    subtotal = redondear(sum(l["subtotal"] for l in lineas))
    descuento_kit = redondear(sum(l["descuento"] for l in lineas))
    base = redondear(subtotal - descuento_kit)

    cupon, motivo_cupon, descuento_cupon = None, None, 0.0
    if car.get("cupon") and lineas:
        cupon, motivo_cupon = validar_cupon(db, car["cupon"], usuario_id, base)
        if cupon:
            descuento_cupon = descuento_de_cupon(cupon, base)

    gravable = redondear(base - descuento_cupon)
    iva = redondear(gravable * cfg["IVA"])

    envio_estimado = ciudad is None and entrega != "tienda"
    if not lineas or entrega == "tienda":
        envio = 0.0
    elif ciudad is None or es_culiacan(ciudad):
        envio = 0.0 if gravable >= cfg["ENVIO_GRATIS_DESDE"] else cfg["COSTO_ENVIO"]
    else:
        envio = cfg["COSTO_ENVIO"]

    total = redondear(gravable + iva + envio)
    return {
        "lineas": lineas, "grupos": grupos, "sueltas": sueltas,
        "subtotal": subtotal, "descuento_kit": descuento_kit,
        "cupon": cupon, "codigo_cupon": car.get("cupon"), "motivo_cupon": motivo_cupon,
        "descuento_cupon": descuento_cupon, "base_iva": gravable, "iva": iva,
        "envio": envio, "envio_estimado": envio_estimado, "total": total,
        "articulos": sum(l["cantidad"] for l in lineas),
        "hay_excedentes": any(l["excede"] for l in lineas),
        "falta_para_envio_gratis": max(0.0, redondear(cfg["ENVIO_GRATIS_DESDE"] - gravable)),
    }


# ---------------------------------------------------------------- inventario

def registrar_movimiento(db, producto_id, tipo, cantidad, resultante, motivo=None,
                         usuario_id=None, pedido_id=None):
    db.execute(
        """INSERT INTO movimientos_inventario
           (producto_id, tipo, cantidad, existencia_resultante, motivo, usuario_id, pedido_id, creado_en)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (producto_id, tipo, cantidad, resultante, motivo, usuario_id, pedido_id, ahora()))


def notificar_reabasto(db, producto_id):
    """Crea una notificación interna para cada cliente en espera del producto."""
    p = db.execute("SELECT id, nombre, slug, existencias FROM productos WHERE id = ?",
                   (producto_id,)).fetchone()
    if not p or p["existencias"] <= 0:
        return 0
    avisos = db.execute(
        """SELECT id, usuario_id FROM avisos_reabasto
           WHERE producto_id = ? AND notificado_en IS NULL AND cancelado = 0""",
        (producto_id,)).fetchall()
    momento = ahora()
    for a in avisos:
        crear_notificacion(db, a["usuario_id"], "¡Ya llegó {}!".format(p["nombre"]),
                           "/producto/{}".format(p["slug"]))
        db.execute("UPDATE avisos_reabasto SET notificado_en = ? WHERE id = ?", (momento, a["id"]))
    return len(avisos)


def crear_notificacion(db, usuario_id, mensaje, enlace=None):
    db.execute("INSERT INTO notificaciones (usuario_id, mensaje, enlace, creado_en) VALUES (?, ?, ?, ?)",
               (usuario_id, mensaje, enlace, ahora()))


def movimiento_manual(db, producto_id, tipo, cantidad, motivo, usuario_id):
    """Entrada de mercancía (suma) o ajuste (con signo). Devuelve avisos notificados."""
    p = db.execute("SELECT existencias FROM productos WHERE id = ?", (producto_id,)).fetchone()
    if not p:
        raise ErrorNegocio("El producto no existe.")
    if tipo == "entrada" and cantidad <= 0:
        raise ErrorNegocio("La entrada debe ser de al menos 1 pieza.")
    if tipo == "ajuste" and cantidad == 0:
        raise ErrorNegocio("El ajuste no puede ser de 0 piezas.")
    if tipo == "ajuste" and not (motivo or "").strip():
        raise ErrorNegocio("Todo ajuste necesita un motivo.")
    nueva = p["existencias"] + cantidad
    if nueva < 0:
        raise ErrorNegocio("El ajuste dejaría existencias negativas ({}).".format(nueva))
    db.execute("UPDATE productos SET existencias = ? WHERE id = ?", (nueva, producto_id))
    registrar_movimiento(db, producto_id, tipo, cantidad, nueva, motivo, usuario_id)
    if nueva > 0:
        return notificar_reabasto(db, producto_id)   # solo avisa a quien sigue en espera
    return 0


# ------------------------------------------------------------------- pagos

def luhn_valido(numero):
    if not numero.isdigit() or not 13 <= len(numero) <= 19:
        return False
    total, alterna = 0, False
    for d in reversed(numero):
        n = int(d)
        if alterna:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        alterna = not alterna
    return total % 10 == 0


def marca_tarjeta(numero):
    if numero.startswith("4"):
        return "Visa"
    if numero[:2] in ("34", "37"):
        return "American Express"
    if 51 <= int(numero[:2] or 0) <= 55 or 2221 <= int(numero[:4] or 0) <= 2720:
        return "Mastercard"
    return "Tarjeta"


def validar_tarjeta(numero, nombre, vencimiento, cvv):
    """Valida el formulario de tarjeta de prueba. Devuelve (datos, error)."""
    numero = re.sub(r"[\s-]", "", numero or "")
    if not (nombre or "").strip():
        return None, "Escribe el nombre como aparece en la tarjeta."
    if not luhn_valido(numero):
        return None, "El número de tarjeta no es válido (falla la verificación de Luhn)."
    m = re.match(r"^\s*(\d{1,2})\s*/\s*(\d{2}|\d{4})\s*$", vencimiento or "")
    if not m:
        return None, "Escribe el vencimiento como MM/AA."
    mes, anio = int(m.group(1)), int(m.group(2))
    anio = anio + 2000 if anio < 100 else anio
    hoy = date.today()
    if not 1 <= mes <= 12 or (anio, mes) < (hoy.year, hoy.month):
        return None, "La tarjeta está vencida o la fecha no es válida."
    if not re.match(r"^\d{3,4}$", cvv or ""):
        return None, "El CVV debe tener 3 o 4 dígitos."
    if numero == "4000000000000002":
        return None, ("Pago rechazado: el banco emisor declinó la tarjeta (simulación de "
                      "rechazo). Prueba con otra tarjeta u otro método de pago.")
    if numero != "4242424242424242":
        return None, ("En el modo de prueba solo se acepta la tarjeta 4242 4242 4242 4242. "
                      "No escribas tarjetas reales.")
    return {"marca": marca_tarjeta(numero), "ultimos4": numero[-4:],
            "token": "tok_" + secrets.token_hex(12)}, None


def referencia_oxxo():
    return "".join(str(secrets.randbelow(10)) for _ in range(14))


# Interleaved 2 of 5 (ITF): sirve para referencias numéricas de longitud par.
_ITF = {"0": "nnwwn", "1": "wnnnw", "2": "nwnnw", "3": "wwnnn", "4": "nnwnw",
        "5": "wnwnn", "6": "nwwnn", "7": "nnnww", "8": "wnnwn", "9": "nwnwn"}


def barras_itf(digitos, estrecha=2, ancha=5):
    """Lista de (x, ancho) de las barras negras y el ancho total del código."""
    if len(digitos) % 2:
        digitos = "0" + digitos
    modulos = [("b", estrecha), ("e", estrecha), ("b", estrecha), ("e", estrecha)]
    for i in range(0, len(digitos), 2):
        barras, espacios = _ITF[digitos[i]], _ITF[digitos[i + 1]]
        for b, e in zip(barras, espacios):
            modulos.append(("b", ancha if b == "w" else estrecha))
            modulos.append(("e", ancha if e == "w" else estrecha))
    modulos += [("b", ancha), ("e", estrecha), ("b", estrecha)]
    x, res = 10, []
    for tipo, w in modulos:
        if tipo == "b":
            res.append((x, w))
        x += w
    return res, x + 10


# ------------------------------------------------------------------ pedidos

def siguientes_estados(pedido):
    """Estados a los que el admin puede mover un pedido."""
    estado = pedido["estado"]
    if estado in ("Entregado", CANCELADO):
        return []
    i = ESTADOS.index(estado)
    opciones = [ESTADOS[i + 1]]
    if pedido["tipo_entrega"] == "tienda" and estado == "En preparación":
        opciones = ["Entregado"]          # en tienda no hay envío
    return opciones + [CANCELADO]


def cambiar_estado(db, pedido, nuevo, usuario_id, nota=None, guia=None):
    """Cambia el estado de un pedido dentro de la transacción actual."""
    if nuevo not in siguientes_estados(pedido):
        raise ErrorNegocio("No se puede pasar de «{}» a «{}».".format(pedido["estado"], nuevo))
    momento = ahora()
    if nuevo == "Enviado":
        guia = (guia or "").strip()
        if pedido["tipo_entrega"] == "domicilio" and not guia:
            raise ErrorNegocio("Escribe el número de guía para marcar el pedido como enviado.")
        db.execute("UPDATE pedidos SET guia_envio = ? WHERE id = ?", (guia or None, pedido["id"]))
    if nuevo == "Pagado":
        db.execute("UPDATE pagos SET estado = 'aprobado' WHERE pedido_id = ?", (pedido["id"],))
    if nuevo == CANCELADO:
        for d in db.execute("SELECT producto_id, cantidad FROM detalle_pedido WHERE pedido_id = ?",
                            (pedido["id"],)).fetchall():
            db.execute("UPDATE productos SET existencias = existencias + ? WHERE id = ?",
                       (d["cantidad"], d["producto_id"]))
            resultante = db.execute("SELECT existencias FROM productos WHERE id = ?",
                                    (d["producto_id"],)).fetchone()[0]
            registrar_movimiento(db, d["producto_id"], "devolucion", d["cantidad"], resultante,
                                 "Cancelación del pedido {}".format(pedido["folio"]),
                                 usuario_id, pedido["id"])
            if resultante - d["cantidad"] <= 0 < resultante:
                notificar_reabasto(db, d["producto_id"])
        db.execute("DELETE FROM cupon_uso WHERE pedido_id = ?", (pedido["id"],))
        db.execute("UPDATE pagos SET estado = 'cancelado' WHERE pedido_id = ?", (pedido["id"],))
    db.execute("UPDATE pedidos SET estado = ?, actualizado_en = ? WHERE id = ?",
               (nuevo, momento, pedido["id"]))
    db.execute("""INSERT INTO historial_pedido
                  (pedido_id, estado_anterior, estado_nuevo, usuario_id, nota, creado_en)
                  VALUES (?, ?, ?, ?, ?, ?)""",
               (pedido["id"], pedido["estado"], nuevo, usuario_id, nota or None, momento))
    crear_notificacion(db, pedido["usuario_id"],
                       "Tu pedido {} ahora está: {}.".format(pedido["folio"], nuevo),
                       "/cuenta/pedidos/{}".format(pedido["folio"]))


# ------------------------------------------------------------------- fechas

def a_fecha(texto):
    if not texto:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto[:19], fmt)
        except ValueError:
            continue
    return None


def fecha_larga(texto):
    f = a_fecha(texto) if isinstance(texto, str) else texto
    if not f:
        return ""
    return "{} de {} de {}".format(f.day, MESES[f.month - 1], f.year)


def fecha_hora(texto):
    f = a_fecha(texto) if isinstance(texto, str) else texto
    if not f:
        return ""
    return "{:02d}/{}/{} {:02d}:{:02d}".format(f.day, MESES_CORTOS[f.month - 1].lower(),
                                               f.year, f.hour, f.minute)


def en_horas(horas):
    return (datetime.now() + timedelta(hours=horas)).strftime("%Y-%m-%d %H:%M:%S")
