"""Carrito (en la sesión), cupones, kits y checkout con pagos SIMULADOS."""
import re
import secrets

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect,
                   render_template, request, url_for)

import servicios as sv
from db import ahora, consulta, get_db, transaccion
from seguridad import login_required, quiere_json

bp = Blueprint("carrito", __name__)


class StockInsuficiente(Exception):
    pass


def _entero(valor, defecto=0):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def _responder(ok, mensaje, destino=None, estado=200, **extra):
    """Responde JSON a las llamadas fetch y redirige a los formularios normales."""
    if quiere_json():
        car = sv.carrito_sesion()
        return jsonify(ok=ok, mensaje=mensaje, cuenta=sv.cuenta_articulos(car), **extra), estado
    flash(mensaje, "ok" if ok else "error")
    return redirect(destino or url_for("carrito.ver"))


def _buscar(car, pid, kit):
    for it in car["items"]:
        if it["p"] == pid and it.get("k") == kit:
            return it
    return None


def _total_en_carrito(car, pid):
    return sum(it["c"] for it in car["items"] if it["p"] == pid)


# --------------------------------------------------------------------- ver

@bp.route("/carrito")
def ver():
    car = sv.carrito_sesion()
    uid = g.usuario["id"] if g.usuario else None
    resumen = sv.resumen_carrito(get_db(), car, uid)
    return render_template("carrito.html", r=resumen)


@bp.route("/carrito/agregar", methods=["POST"])
def agregar():
    pid = _entero(request.form.get("producto_id"))
    cant = max(1, _entero(request.form.get("cantidad"), 1))
    p = consulta("SELECT * FROM productos WHERE id = ? AND activo = 1", (pid,), uno=True)
    if not p:
        return _responder(False, "Ese producto no existe.", estado=404)
    destino = url_for("tienda.producto", slug=p["slug"])
    car = sv.carrito_sesion()
    ya = _total_en_carrito(car, pid)
    if p["existencias"] <= 0:
        return _responder(False, "{} está agotado.".format(p["nombre"]), destino, 409)
    if ya + cant > p["existencias"]:
        return _responder(False, "Solo hay {} pieza(s) de {} y ya tienes {} en el carrito.".format(
            p["existencias"], p["nombre"], ya), destino, 409)
    it = _buscar(car, pid, None)
    if it:
        it["c"] += cant
    else:
        car["items"].append({"p": pid, "c": cant, "k": None})
    sv.guardar_carrito(car)
    return _responder(True, "Agregaste {} × {} al carrito.".format(cant, p["nombre"]),
                      request.form.get("volver") == "carrito" and url_for("carrito.ver") or destino)


@bp.route("/carrito/actualizar", methods=["POST"])
def actualizar():
    pid = _entero(request.form.get("producto_id"))
    kit = _entero(request.form.get("kit_id")) or None
    cant = _entero(request.form.get("cantidad"), 1)
    car = sv.carrito_sesion()
    it = _buscar(car, pid, kit)
    if not it:
        return _responder(False, "Ese artículo ya no está en tu carrito.")
    if cant <= 0:
        car["items"].remove(it)
        sv.guardar_carrito(car)
        return _responder(True, "Quitamos el artículo del carrito.")
    p = consulta("SELECT nombre, existencias FROM productos WHERE id = ?", (pid,), uno=True)
    otros = _total_en_carrito(car, pid) - it["c"]
    if p is None or cant + otros > p["existencias"]:
        disponibles = max(0, (p["existencias"] if p else 0) - otros)
        return _responder(False, "Solo puedes pedir {} pieza(s) de {}.".format(
            disponibles, p["nombre"] if p else "este producto"), estado=409)
    it["c"] = cant
    sv.guardar_carrito(car)
    return _responder(True, "Cantidad actualizada.")


@bp.route("/carrito/quitar", methods=["POST"])
def quitar():
    pid = _entero(request.form.get("producto_id"))
    kit = _entero(request.form.get("kit_id")) or None
    car = sv.carrito_sesion()
    if request.form.get("todo_el_kit") and kit:
        car["items"] = [it for it in car["items"] if it.get("k") != kit]
        mensaje = "Quitamos el equipo completo."
    else:
        car["items"] = [it for it in car["items"] if not (it["p"] == pid and it.get("k") == kit)]
        mensaje = "Quitamos el artículo del carrito."
        restantes = [it for it in car["items"] if kit and it.get("k") == kit]
        if kit and len(restantes) == 1:
            mensaje += " El equipo quedó con una sola pieza, así que ya no tiene descuento."
    sv.guardar_carrito(car)
    return _responder(True, mensaje)


@bp.route("/carrito/agregar-kit", methods=["POST"])
def agregar_kit():
    datos = request.get_json(silent=True) or request.form
    slug = datos.get("pez", "")
    if hasattr(datos, "getlist"):
        elegidos = [_entero(x) for x in datos.getlist("productos")]
    else:
        elegidos = [_entero(x) for x in datos.get("productos", [])]
    kit = sv.kit_de_pez(get_db(), slug)
    if not kit:
        return _responder(False, "No encontramos el equipo de ese pez.", estado=404)
    car = sv.carrito_sesion()
    agregadas, avisos = [], []
    for pieza in kit["piezas"]:
        pid = next((x for x in elegidos if x in pieza["_validos"]), None)
        if pid is None:
            continue                                       # el cliente la desmarcó
        p = consulta("SELECT * FROM productos WHERE id = ? AND activo = 1", (pid,), uno=True)
        if not p or p["existencias"] < pieza["cantidad"] + _total_en_carrito(car, pid):
            avisos.append("{} no tiene existencias suficientes.".format(p["nombre"] if p else "Una pieza"))
            continue
        it = _buscar(car, pid, kit["kit"]["id"])
        if it:
            it["c"] += pieza["cantidad"]
        else:
            car["items"].append({"p": pid, "c": pieza["cantidad"], "k": kit["kit"]["id"]})
        agregadas.append(p["nombre"])
    if not agregadas:
        return _responder(False, " ".join(avisos) or "Marca al menos una pieza del equipo.",
                          url_for("tienda.equipo", slug=slug), 409)
    sv.guardar_carrito(car)
    piezas_kit = len([it for it in car["items"] if it.get("k") == kit["kit"]["id"]])
    mensaje = "Agregaste el {} ({} pieza{}).".format(
        kit["kit"]["nombre"], len(agregadas), "" if len(agregadas) == 1 else "s")
    if piezas_kit >= 2:
        mensaje += " Tiene {:g} % de descuento.".format(kit["kit"]["descuento_pct"])
    else:
        mensaje += " Con una sola pieza no aplica el descuento del equipo."
    if avisos:
        mensaje += " " + " ".join(avisos)
    return _responder(True, mensaje, url_for("carrito.ver"), carrito=url_for("carrito.ver"))


# ------------------------------------------------------------------ cupones

@bp.route("/carrito/cupon", methods=["POST"])
def aplicar_cupon():
    codigo = (request.form.get("codigo") or "").strip().upper()
    car = sv.carrito_sesion()
    uid = g.usuario["id"] if g.usuario else None
    if not car["items"]:
        return _responder(False, "Tu carrito está vacío.")
    previo = car.get("cupon")
    car["cupon"] = codigo
    r = sv.resumen_carrito(get_db(), car, uid)
    if not r["cupon"]:
        car["cupon"] = previo if previo != codigo else None
        sv.guardar_carrito(car)
        return _responder(False, r["motivo_cupon"] or "No se pudo aplicar el cupón.")
    sv.guardar_carrito(car)
    return _responder(True, "Cupón {} aplicado: ahorras {}.".format(r["cupon"]["codigo"],
                                                                   sv.dinero(r["descuento_cupon"])))


@bp.route("/carrito/cupon/quitar", methods=["POST"])
def quitar_cupon():
    car = sv.carrito_sesion()
    car["cupon"] = None
    sv.guardar_carrito(car)
    return _responder(True, "Quitamos el cupón.")


# ----------------------------------------------------------------- checkout

def _direcciones():
    return consulta("SELECT * FROM direcciones WHERE usuario_id = ? ORDER BY predeterminada DESC, id DESC",
                    (g.usuario["id"],))


@bp.route("/checkout/resumen")
@login_required
def resumen_checkout():
    """Totales para el paso de entrega (lo usa carrito.js; el cálculo es del servidor)."""
    entrega = request.args.get("entrega", "domicilio")
    ciudad = request.args.get("ciudad")
    dir_id = _entero(request.args.get("direccion_id"))
    if dir_id:
        d = consulta("SELECT ciudad FROM direcciones WHERE id = ? AND usuario_id = ?",
                     (dir_id, g.usuario["id"]), uno=True)
        ciudad = d["ciudad"] if d else ciudad
    r = sv.resumen_carrito(get_db(), sv.carrito_sesion(), g.usuario["id"], entrega, ciudad or "")
    return jsonify({k: r[k] for k in ("subtotal", "descuento_kit", "descuento_cupon", "iva",
                                      "envio", "total")})


@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    db = get_db()
    car = sv.carrito_sesion()
    uid = g.usuario["id"]
    if not car["items"]:
        flash("Tu carrito está vacío.", "info")
        return redirect(url_for("tienda.catalogo"))

    form = request.form
    errores = []
    if request.method == "POST":
        entrega = form.get("entrega")
        metodo = form.get("metodo")
        direccion_id, ciudad, nueva = None, None, None
        if entrega not in ("domicilio", "tienda"):
            errores.append("Elige si quieres envío a domicilio o recoger en tienda.")
        if metodo not in sv.METODOS_PAGO:
            errores.append("Elige un método de pago.")
        if metodo == "tienda" and entrega != "tienda":
            errores.append("El pago al recoger solo está disponible si recoges en tienda.")

        if entrega == "domicilio":
            sel = form.get("direccion_id", "nueva")
            if sel != "nueva":
                d = consulta("SELECT * FROM direcciones WHERE id = ? AND usuario_id = ?",
                             (_entero(sel), uid), uno=True)
                if not d:
                    errores.append("Elige una dirección válida.")
                else:
                    direccion_id, ciudad = d["id"], d["ciudad"]
            else:
                nueva = {k: (form.get(k) or "").strip() for k in
                         ("calle", "colonia", "ciudad", "estado", "cp", "referencias")}
                faltan = [k for k in ("calle", "colonia", "ciudad", "estado", "cp") if not nueva[k]]
                if faltan:
                    errores.append("Completa la dirección: falta " + ", ".join(faltan) + ".")
                elif not re.match(r"^\d{5}$", nueva["cp"]):
                    errores.append("El código postal debe tener 5 dígitos.")
                ciudad = nueva["ciudad"]

        tarjeta = None
        if metodo == "tarjeta" and not errores:
            tarjeta, error = sv.validar_tarjeta(form.get("numero"), form.get("titular"),
                                                form.get("vencimiento"), form.get("cvv"))
            if error:
                errores.append(error)

        r = sv.resumen_carrito(db, car, uid, entrega, ciudad if entrega == "domicilio" else None)
        if car.get("cupon") and not r["cupon"]:
            errores.append("Quitamos el cupón {}: {}".format(car["cupon"], r["motivo_cupon"]))
            car["cupon"] = None
            sv.guardar_carrito(car)
        if r["hay_excedentes"]:
            errores.append("Algunos artículos ya no tienen existencias suficientes; revisa tu carrito.")
        if not r["lineas"]:
            errores.append("Tu carrito ya no tiene productos disponibles.")

        if not errores:
            try:
                folio = _crear_pedido(db, uid, entrega, metodo, direccion_id, nueva, r, tarjeta)
            except StockInsuficiente as e:
                errores.append("No alcanzó el inventario de {}. Ajusta la cantidad e inténtalo de nuevo.".format(e))
            else:
                sv.guardar_carrito({"items": [], "cupon": None})
                return redirect(url_for("carrito.confirmacion", folio=folio))

    entrega = form.get("entrega", "domicilio")
    r = sv.resumen_carrito(db, car, uid, entrega, None)
    return render_template("checkout.html", r=r, direcciones=_direcciones(), errores=errores,
                           form=form, tienda=current_app.config["TIENDA_DIRECCION"])


def _crear_pedido(db, uid, entrega, metodo, direccion_id, nueva, r, tarjeta):
    """Crea el pedido y descuenta el inventario en UNA transacción (BEGIN IMMEDIATE)."""
    momento = ahora()
    if metodo == "tarjeta":
        estado, estado_pago = "Pagado", "aprobado"
        nota = "Pago con {} terminación {} aprobado (simulado).".format(tarjeta["marca"], tarjeta["ultimos4"])
    elif metodo == "tienda":
        estado, estado_pago, nota = "Pendiente de pago", "pendiente", "Pagará al recoger en tienda."
    elif metodo == "oxxo":
        estado, estado_pago, nota = "Pendiente de pago", "pendiente", "Referencia OXXO generada; vence en 48 h."
    else:
        estado, estado_pago, nota = "Pendiente de pago", "pendiente", "Esperando transferencia SPEI."

    with transaccion(db):
        if entrega == "domicilio" and nueva:
            hay = db.execute("SELECT COUNT(*) FROM direcciones WHERE usuario_id = ?", (uid,)).fetchone()[0]
            cur = db.execute(
                """INSERT INTO direcciones (usuario_id, calle, colonia, ciudad, estado, cp, referencias, predeterminada)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (uid, nueva["calle"], nueva["colonia"], nueva["ciudad"], nueva["estado"], nueva["cp"],
                 nueva["referencias"] or None, 0 if hay else 1))
            direccion_id = cur.lastrowid
        cur = db.execute(
            """INSERT INTO pedidos (folio, usuario_id, direccion_id, tipo_entrega, estado, subtotal,
                   descuento_kit, descuento_cupon, cupon_id, iva, envio, total, creado_en, actualizado_en)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("TMP-" + secrets.token_hex(8), uid, direccion_id if entrega == "domicilio" else None,
             entrega, estado, r["subtotal"], r["descuento_kit"], r["descuento_cupon"],
             r["cupon"]["id"] if r["cupon"] else None, r["iva"], r["envio"], r["total"],
             momento, momento))
        pedido_id = cur.lastrowid
        folio = "AP-{}-{:05d}".format(momento[:4], pedido_id)
        db.execute("UPDATE pedidos SET folio = ? WHERE id = ?", (folio, pedido_id))

        for l in r["lineas"]:
            p = l["producto"]
            upd = db.execute("UPDATE productos SET existencias = existencias - ? "
                             "WHERE id = ? AND existencias >= ?", (l["cantidad"], p["id"], l["cantidad"]))
            if upd.rowcount != 1:
                raise StockInsuficiente(p["nombre"])
            restante = db.execute("SELECT existencias FROM productos WHERE id = ?", (p["id"],)).fetchone()[0]
            db.execute("""INSERT INTO detalle_pedido (pedido_id, producto_id, cantidad, precio_unitario,
                              subtotal, kit_pez_id, descuento) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                       (pedido_id, p["id"], l["cantidad"], l["precio"], l["subtotal"],
                        l["kit_id"], l["descuento"]))
            sv.registrar_movimiento(db, p["id"], "venta", -l["cantidad"], restante,
                                    "Venta {}".format(folio), uid, pedido_id)

        referencia = vence = None
        if metodo == "oxxo":
            referencia, vence = sv.referencia_oxxo(), sv.en_horas(48)
        elif metodo == "spei":
            referencia = folio.replace("-", "")
        db.execute("""INSERT INTO pagos (pedido_id, metodo, estado, referencia, marca_tarjeta, ultimos4,
                          token, monto, vence_en, creado_en) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                   (pedido_id, metodo, estado_pago, referencia,
                    tarjeta and tarjeta["marca"], tarjeta and tarjeta["ultimos4"],
                    tarjeta and tarjeta["token"], r["total"], vence, momento))
        db.execute("""INSERT INTO historial_pedido (pedido_id, estado_anterior, estado_nuevo, usuario_id,
                          nota, creado_en) VALUES (?, NULL, ?, ?, ?, ?)""",
                   (pedido_id, estado, uid, nota, momento))
        if r["cupon"]:
            db.execute("""INSERT INTO cupon_uso (cupon_id, usuario_id, pedido_id, descuento, creado_en)
                          VALUES (?, ?, ?, ?, ?)""",
                       (r["cupon"]["id"], uid, pedido_id, r["descuento_cupon"], momento))
    return folio


# ------------------------------------------------------------- confirmación

def pedido_del_usuario(folio):
    """Un cliente solo ve sus pedidos (404 si es de otro); el admin ve todos."""
    p = consulta("SELECT * FROM pedidos WHERE folio = ?", (folio,), uno=True)
    if not p or (p["usuario_id"] != g.usuario["id"] and g.usuario["rol"] != "admin"):
        abort(404)
    return p


def datos_pedido(p):
    detalle = consulta("""SELECT d.*, pr.nombre, pr.slug, pr.imagen, pr.sku, k.nombre AS kit_nombre
                          FROM detalle_pedido d JOIN productos pr ON pr.id = d.producto_id
                          LEFT JOIN kits_pez k ON k.id = d.kit_pez_id
                          WHERE d.pedido_id = ? ORDER BY d.kit_pez_id IS NULL, d.kit_pez_id, d.id""",
                       (p["id"],))
    pago = consulta("SELECT * FROM pagos WHERE pedido_id = ? ORDER BY id DESC LIMIT 1", (p["id"],), uno=True)
    historial = consulta("""SELECT h.*, u.nombre AS usuario_nombre, u.rol AS usuario_rol
                            FROM historial_pedido h LEFT JOIN usuarios u ON u.id = h.usuario_id
                            WHERE h.pedido_id = ? ORDER BY h.creado_en, h.id""", (p["id"],))
    direccion = consulta("SELECT * FROM direcciones WHERE id = ?", (p["direccion_id"],), uno=True) \
        if p["direccion_id"] else None
    cupon = consulta("SELECT codigo FROM cupones WHERE id = ?", (p["cupon_id"],), uno=True) \
        if p["cupon_id"] else None
    barras = ancho = None
    if pago and pago["metodo"] == "oxxo" and pago["referencia"]:
        barras, ancho = sv.barras_itf(pago["referencia"])
    alcanzados = {h["estado_nuevo"] for h in historial}
    return {"detalle": detalle, "pago": pago, "historial": historial, "direccion": direccion,
            "cupon": cupon, "barras": barras, "ancho_barras": ancho, "alcanzados": alcanzados,
            "estados": sv.ESTADOS, "clabe": current_app.config["CLABE_FICTICIA"],
            "banco": current_app.config["BANCO_FICTICIO"],
            "tienda": current_app.config["TIENDA_DIRECCION"]}


@bp.route("/pedido/<folio>/confirmacion")
@login_required
def confirmacion(folio):
    p = pedido_del_usuario(folio)
    return render_template("confirmacion.html", p=p, **datos_pedido(p))
