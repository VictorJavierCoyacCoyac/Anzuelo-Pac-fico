"""Panel de administración: dashboard, productos, inventario, pedidos y valor agregado."""
import os
import re
import secrets
from datetime import date

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, url_for)

import servicios as sv
from blueprints.carrito import datos_pedido
from db import ahora, consulta, ejecutar, get_db, transaccion
from seguridad import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")

TIPOS_AGUA = [("salada", "Agua salada"), ("dulce", "Agua dulce"), ("ambas", "Ambas")]
FIRMAS_IMAGEN = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg"}


@bp.before_request
@admin_required
def _solo_admin():
    """Todo el blueprint exige rol admin (403 para clientes)."""
    return None


def _entero(valor, defecto=0):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def _real(valor, defecto=None):
    try:
        return float(str(valor).replace(",", "").replace("$", ""))
    except (TypeError, ValueError):
        return defecto


# ---------------------------------------------------------------- dashboard

@bp.route("")
@bp.route("/")
def dashboard():
    hoy = date.today()
    no_cancelado = "estado <> 'Cancelado'"
    ventas_dia = consulta("SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total FROM pedidos "
                          "WHERE " + no_cancelado + " AND date(creado_en) = ?", (hoy.isoformat(),), uno=True)
    ventas_mes = consulta("SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total FROM pedidos "
                          "WHERE " + no_cancelado + " AND strftime('%Y-%m', creado_en) = ?",
                          (hoy.strftime("%Y-%m"),), uno=True)
    conteo = {r["estado"]: r["n"] for r in
              consulta("SELECT estado, COUNT(*) AS n FROM pedidos GROUP BY estado")}
    por_estado = [(e, conteo.get(e, 0)) for e in sv.TODOS_LOS_ESTADOS]
    bajo_minimo = consulta("""SELECT * FROM productos WHERE activo = 1 AND existencias < stock_minimo
                              ORDER BY existencias, nombre""")
    top = consulta("""SELECT pr.nombre, pr.slug, SUM(d.cantidad) AS piezas, SUM(d.subtotal - d.descuento) AS importe
                      FROM detalle_pedido d JOIN pedidos p ON p.id = d.pedido_id
                      JOIN productos pr ON pr.id = d.producto_id
                      WHERE p.estado <> 'Cancelado' GROUP BY pr.id ORDER BY piezas DESC, importe DESC LIMIT 5""")
    kits = consulta("""SELECT pe.nombre AS pez, COUNT(DISTINCT d.pedido_id) AS kits, SUM(d.descuento) AS ahorro
                       FROM detalle_pedido d JOIN pedidos p ON p.id = d.pedido_id
                       JOIN kits_pez k ON k.id = d.kit_pez_id JOIN peces pe ON pe.id = k.pez_id
                       WHERE p.estado <> 'Cancelado' GROUP BY k.id ORDER BY kits DESC, pe.nombre""")
    cupones = consulta("""SELECT c.codigo, c.activo, COUNT(u.id) AS usos, COALESCE(SUM(u.descuento), 0) AS descuento
                          FROM cupones c LEFT JOIN cupon_uso u ON u.cupon_id = c.id
                          GROUP BY c.id ORDER BY usos DESC, c.codigo""")
    espera = consulta("""SELECT pr.nombre, pr.slug, pr.id, pr.existencias, COUNT(a.id) AS en_espera
                         FROM avisos_reabasto a JOIN productos pr ON pr.id = a.producto_id
                         WHERE a.notificado_en IS NULL AND a.cancelado = 0
                         GROUP BY pr.id ORDER BY en_espera DESC, pr.nombre LIMIT 5""")
    recientes = consulta("""SELECT p.*, u.nombre AS cliente FROM pedidos p JOIN usuarios u ON u.id = p.usuario_id
                            ORDER BY p.creado_en DESC, p.id DESC LIMIT 6""")
    return render_template("admin/dashboard.html", ventas_dia=ventas_dia, ventas_mes=ventas_mes,
                           por_estado=por_estado, bajo_minimo=bajo_minimo, top=top, kits=kits,
                           cupones=cupones, espera=espera, recientes=recientes,
                           max_top=max([t["piezas"] for t in top] or [1]),
                           max_estado=max([n for _, n in por_estado] or [1]) or 1,
                           mes_nombre=sv.MESES[hoy.month - 1])


# ---------------------------------------------------------------- productos

def _imagenes_disponibles():
    res = []
    for carpeta in ("productos", "fotos"):
        for raiz, _dirs, archivos in os.walk(os.path.join(current_app.static_folder, "img", carpeta)):
            for a in archivos:
                if a.lower().endswith((".svg", ".png", ".jpg", ".jpeg", ".webp")):
                    rel = os.path.relpath(os.path.join(raiz, a), current_app.static_folder)
                    res.append(rel.replace(os.sep, "/"))
    return sorted(res)


def _guardar_subida(archivo, slug):
    """Acepta PNG, JPG o WEBP (no SVG: podría llevar scripts). Valida la firma del archivo."""
    cabecera = archivo.stream.read(12)
    archivo.stream.seek(0)
    ext = None
    for firma, e in FIRMAS_IMAGEN.items():
        if cabecera.startswith(firma):
            ext = e
    if cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WEBP":
        ext = "webp"
    if not ext:
        return None
    os.makedirs(current_app.config["CARPETA_SUBIDAS"], exist_ok=True)
    nombre = "{}-{}.{}".format(slug, secrets.token_hex(4), ext)
    archivo.save(os.path.join(current_app.config["CARPETA_SUBIDAS"], nombre))
    return "img/productos/subidas/" + nombre


@bp.route("/productos")
def productos():
    q = request.args.get("q", "").strip()
    cat = request.args.get("cat", "")
    where, params = ["1 = 1"], []
    if q:
        where.append("(pr.nombre LIKE ? OR pr.sku LIKE ?)")
        params += ["%" + q + "%"] * 2
    if cat:
        where.append("c.slug = ?")
        params.append(cat)
    lista = consulta("""SELECT pr.*, c.nombre AS categoria FROM productos pr
                        JOIN categorias c ON c.id = pr.categoria_id WHERE """ + " AND ".join(where) +
                     " ORDER BY c.id, pr.nombre", params)
    return render_template("admin/productos.html", productos=lista, q=q, cat=cat,
                           categorias=consulta("SELECT * FROM categorias ORDER BY id"))


@bp.route("/productos/nuevo", methods=["GET", "POST"])
@bp.route("/productos/<int:pid>/editar", methods=["GET", "POST"])
def producto_form(pid=None):
    db = get_db()
    p = None
    if pid:
        p = consulta("SELECT * FROM productos WHERE id = ?", (pid,), uno=True)
        if not p:
            abort(404)
    categorias = consulta("SELECT * FROM categorias ORDER BY id")
    peces = consulta("SELECT * FROM peces ORDER BY nombre")
    relaciones = {r["pez_id"]: r for r in consulta("SELECT * FROM anzuelo_pez WHERE producto_id = ?", (pid or 0,))}
    errores = []
    f = request.form
    if request.method == "POST":
        datos = {
            "nombre": (f.get("nombre") or "").strip(),
            "sku": (f.get("sku") or "").strip().upper(),
            "slug": sv.slugify(f.get("slug") or f.get("nombre")),
            "categoria_id": _entero(f.get("categoria_id")),
            "descripcion": (f.get("descripcion") or "").strip(),
            "precio": _real(f.get("precio")),
            "stock_minimo": _entero(f.get("stock_minimo"), -1),
            "tipo_agua": f.get("tipo_agua") or None,
            "material": (f.get("material") or "").strip() or None,
            "tamano": (f.get("tamano") or "").strip() or None,
            "peso_g": _real(f.get("peso_g")),
            "destacado": 1 if f.get("destacado") else 0,
            "activo": 1 if f.get("activo") else 0,
            "imagen": f.get("imagen") or (p["imagen"] if p else None),
        }
        existencias = _entero(f.get("existencias"), -1) if not p else p["existencias"]
        if len(datos["nombre"]) < 3:
            errores.append("El nombre es obligatorio.")
        if not re.match(r"^[A-Z0-9-]{3,20}$", datos["sku"]):
            errores.append("El SKU debe tener de 3 a 20 letras, números o guiones.")
        if not any(c["id"] == datos["categoria_id"] for c in categorias):
            errores.append("Elige una categoría.")
        if datos["precio"] is None or datos["precio"] < 0:
            errores.append("El precio debe ser un número mayor o igual a 0.")
        if datos["stock_minimo"] < 0:
            errores.append("El mínimo de existencias debe ser 0 o más.")
        if existencias < 0:
            errores.append("Las existencias iniciales deben ser 0 o más.")
        if datos["tipo_agua"] not in (None, "salada", "dulce", "ambas"):
            errores.append("Tipo de agua no válido.")
        if datos["imagen"] and datos["imagen"] not in _imagenes_disponibles():
            errores.append("La imagen elegida no existe.")
        if consulta("SELECT 1 FROM productos WHERE sku = ? AND id <> ?", (datos["sku"], pid or 0), uno=True):
            errores.append("Ya hay otro producto con ese SKU.")
        if consulta("SELECT 1 FROM productos WHERE slug = ? AND id <> ?", (datos["slug"], pid or 0), uno=True):
            errores.append("Ya hay otro producto con ese slug (cambia el nombre o el slug).")
        archivo = request.files.get("imagen_archivo")
        if not errores and archivo and archivo.filename:
            ruta = _guardar_subida(archivo, datos["slug"])
            if not ruta:
                errores.append("La imagen debe ser PNG, JPG o WEBP.")
            else:
                datos["imagen"] = ruta
        if not errores and not datos["imagen"]:
            errores.append("Elige o sube una imagen.")

        es_anzuelo = any(c["id"] == datos["categoria_id"] and c["slug"] == "anzuelos" for c in categorias)
        nuevas_rel = []
        if es_anzuelo:
            for pez in peces:
                nivel = _entero(f.get("nivel_{}".format(pez["id"])))
                if 1 <= nivel <= 3:
                    nuevas_rel.append((pez["id"], nivel, (f.get("motivo_{}".format(pez["id"])) or "").strip() or None))

        if not errores:
            with transaccion(db):
                columnas = list(datos.keys())
                if p:
                    db.execute("UPDATE productos SET " + ", ".join(c + " = ?" for c in columnas) + " WHERE id = ?",
                               [datos[c] for c in columnas] + [pid])
                else:
                    cur = db.execute("INSERT INTO productos (" + ", ".join(columnas) + ", existencias, creado_en) "
                                     "VALUES (" + ", ".join("?" * len(columnas)) + ", ?, ?)",
                                     [datos[c] for c in columnas] + [existencias, ahora()])
                    pid = cur.lastrowid
                    if existencias:
                        sv.registrar_movimiento(db, pid, "entrada", existencias, existencias,
                                                "Inventario inicial", g.usuario["id"])
                db.execute("DELETE FROM anzuelo_pez WHERE producto_id = ?", (pid,))
                for pez_id, nivel, motivo in nuevas_rel:
                    db.execute("INSERT INTO anzuelo_pez (producto_id, pez_id, nivel, motivo) VALUES (?, ?, ?, ?)",
                               (pid, pez_id, nivel, motivo))
            flash("Producto «{}» guardado.".format(datos["nombre"]), "ok")
            return redirect(url_for("admin.productos"))
    galeria = sv.galeria_producto(db, p) if p else []
    ids = {r["ruta"]: r["id"] for r in consulta("SELECT id, ruta FROM producto_imagenes WHERE producto_id = ?",
                                                (pid,))} if p else {}
    for im in galeria:
        im["id"] = ids.get(im["ruta"])
    return render_template("admin/producto_form.html", p=p, f=f if request.method == "POST" else None,
                           galeria=galeria,
                           categorias=categorias, peces=peces, relaciones=relaciones,
                           imagenes=_imagenes_disponibles(), tipos_agua=TIPOS_AGUA, errores=errores)


@bp.route("/productos/<int:pid>/imagenes", methods=["POST"])
def imagen_agregar(pid):
    p = consulta("SELECT * FROM productos WHERE id = ?", (pid,), uno=True)
    if not p:
        abort(404)
    archivo = request.files.get("archivo")
    ruta = _guardar_subida(archivo, p["slug"]) if archivo and archivo.filename else None
    if not ruta:
        flash("Elige una imagen PNG, JPG o WEBP (máx. 2 MB).", "error")
    else:
        db = get_db()
        with transaccion(db):
            # si el producto no tenía galería, la imagen principal actual entra primero
            if not consulta("SELECT 1 FROM producto_imagenes WHERE producto_id = ?", (pid,), uno=True) and p["imagen"]:
                db.execute("INSERT INTO producto_imagenes (producto_id, ruta, orden, alt) VALUES (?, ?, 0, ?)",
                           (pid, p["imagen"], p["nombre"]))
            orden = db.execute("SELECT COALESCE(MAX(orden), -1) + 1 FROM producto_imagenes WHERE producto_id = ?",
                               (pid,)).fetchone()[0]
            alt = (request.form.get("alt") or "").strip()[:150] or p["nombre"]
            db.execute("INSERT INTO producto_imagenes (producto_id, ruta, orden, alt) VALUES (?, ?, ?, ?)",
                       (pid, ruta, orden, alt))
        flash("Foto agregada a la galería.", "ok")
    return redirect(url_for("admin.producto_form", pid=pid) + "#galeria")


@bp.route("/productos/<int:pid>/imagenes/<int:iid>/<accion>", methods=["POST"])
def imagen_accion(pid, iid, accion):
    im = consulta("SELECT * FROM producto_imagenes WHERE id = ? AND producto_id = ?", (iid, pid), uno=True)
    if not im or accion not in ("principal", "quitar"):
        abort(404)
    db = get_db()
    with transaccion(db):
        if accion == "principal":
            db.execute("UPDATE productos SET imagen = ? WHERE id = ?", (im["ruta"], pid))
            flash("Foto principal actualizada.", "ok")
        else:
            db.execute("DELETE FROM producto_imagenes WHERE id = ?", (iid,))
            actual = db.execute("SELECT imagen FROM productos WHERE id = ?", (pid,)).fetchone()[0]
            if actual == im["ruta"]:
                otra = db.execute("SELECT ruta FROM producto_imagenes WHERE producto_id = ? ORDER BY orden, id LIMIT 1",
                                  (pid,)).fetchone()
                if otra:
                    db.execute("UPDATE productos SET imagen = ? WHERE id = ?", (otra[0], pid))
                else:
                    flash("Era la única foto de la galería: el producto la conserva como imagen principal.", "info")
            flash("Foto quitada de la galería.", "ok")
    return redirect(url_for("admin.producto_form", pid=pid) + "#galeria")


@bp.route("/productos/<int:pid>/activo", methods=["POST"])
def producto_activo(pid):
    p = consulta("SELECT nombre, activo FROM productos WHERE id = ?", (pid,), uno=True)
    if not p:
        abort(404)
    ejecutar("UPDATE productos SET activo = ? WHERE id = ?", (0 if p["activo"] else 1, pid))
    flash("«{}» ahora está {}.".format(p["nombre"], "oculto" if p["activo"] else "visible en la tienda"), "ok")
    return redirect(request.referrer or url_for("admin.productos"))


# --------------------------------------------------------------- inventario

@bp.route("/inventario")
def inventario():
    orden = request.args.get("orden", "estado")
    ordenes = {
        "estado": "(pr.existencias = 0) DESC, (pr.existencias < pr.stock_minimo) DESC, pr.nombre",
        "espera": "en_espera DESC, pr.existencias, pr.nombre",
        "existencias": "pr.existencias, pr.nombre",
        "nombre": "pr.nombre",
    }
    lista = consulta("""SELECT pr.*, c.nombre AS categoria,
                          (SELECT COUNT(*) FROM avisos_reabasto a WHERE a.producto_id = pr.id
                             AND a.notificado_en IS NULL AND a.cancelado = 0) AS en_espera
                        FROM productos pr JOIN categorias c ON c.id = pr.categoria_id
                        WHERE pr.activo = 1 ORDER BY """ + ordenes.get(orden, ordenes["estado"]))
    movimientos = consulta("""SELECT m.*, pr.nombre, u.nombre AS usuario FROM movimientos_inventario m
                              JOIN productos pr ON pr.id = m.producto_id
                              LEFT JOIN usuarios u ON u.id = m.usuario_id
                              ORDER BY m.creado_en DESC, m.id DESC LIMIT 15""")
    return render_template("admin/inventario.html", productos=lista, orden=orden, movimientos=movimientos)


@bp.route("/inventario/<int:pid>/movimiento", methods=["GET", "POST"])
def movimiento(pid):
    db = get_db()
    p = consulta("SELECT * FROM productos WHERE id = ?", (pid,), uno=True)
    if not p:
        abort(404)
    error = None
    if request.method == "POST":
        tipo = request.form.get("tipo")
        cantidad = _entero(request.form.get("cantidad"))
        motivo = (request.form.get("motivo") or "").strip()
        if tipo not in ("entrada", "ajuste"):
            error = "Tipo de movimiento no válido."
        else:
            try:
                with transaccion(db):
                    avisados = sv.movimiento_manual(db, pid, tipo, cantidad,
                                                    motivo or ("Entrada de mercancía" if tipo == "entrada" else ""),
                                                    g.usuario["id"])
            except sv.ErrorNegocio as e:
                error = str(e)
            else:
                msg = "Movimiento registrado para «{}».".format(p["nombre"])
                if avisados:
                    msg += " Se notificó a {} cliente(s) en espera.".format(avisados)
                flash(msg, "ok")
                return redirect(url_for("admin.inventario"))
    historial = consulta("""SELECT m.*, u.nombre AS usuario FROM movimientos_inventario m
                            LEFT JOIN usuarios u ON u.id = m.usuario_id
                            WHERE m.producto_id = ? ORDER BY m.creado_en DESC, m.id DESC LIMIT 30""", (pid,))
    en_espera = consulta("""SELECT COUNT(*) FROM avisos_reabasto WHERE producto_id = ?
                            AND notificado_en IS NULL AND cancelado = 0""", (pid,), uno=True)[0]
    return render_template("admin/movimiento.html", p=p, historial=historial, error=error,
                           en_espera=en_espera, tipo=request.values.get("tipo", "entrada"))


# ------------------------------------------------------------------ pedidos

@bp.route("/pedidos")
def pedidos():
    estado = request.args.get("estado", "")
    desde, hasta = request.args.get("desde", ""), request.args.get("hasta", "")
    where, params = ["1 = 1"], []
    if estado in sv.TODOS_LOS_ESTADOS:
        where.append("p.estado = ?")
        params.append(estado)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", desde):
        where.append("date(p.creado_en) >= ?")
        params.append(desde)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", hasta):
        where.append("date(p.creado_en) <= ?")
        params.append(hasta)
    lista = consulta("""SELECT p.*, u.nombre AS cliente, u.email, pg.metodo FROM pedidos p
                        JOIN usuarios u ON u.id = p.usuario_id LEFT JOIN pagos pg ON pg.pedido_id = p.id
                        WHERE """ + " AND ".join(where) + " ORDER BY p.creado_en DESC, p.id DESC", params)
    return render_template("admin/pedidos.html", pedidos=lista, estado=estado, desde=desde, hasta=hasta,
                           estados=sv.TODOS_LOS_ESTADOS)


@bp.route("/pedidos/<folio>")
def pedido(folio):
    p = consulta("SELECT * FROM pedidos WHERE folio = ?", (folio,), uno=True)
    if not p:
        abort(404)
    cliente = consulta("SELECT nombre, email, telefono FROM usuarios WHERE id = ?", (p["usuario_id"],), uno=True)
    return render_template("admin/pedido.html", p=p, cliente=cliente,
                           siguientes=sv.siguientes_estados(p), **datos_pedido(p))


@bp.route("/pedidos/<folio>/estado", methods=["POST"])
def pedido_estado(folio):
    db = get_db()
    try:
        with transaccion(db):
            p = db.execute("SELECT * FROM pedidos WHERE folio = ?", (folio,)).fetchone()
            if not p:
                abort(404)
            nuevo = request.form.get("estado")
            sv.cambiar_estado(db, p, nuevo, g.usuario["id"], request.form.get("nota"), request.form.get("guia"))
    except sv.ErrorNegocio as e:
        flash(str(e), "error")
    else:
        extra = " Se devolvió el inventario y se liberó el cupón." if nuevo == sv.CANCELADO else ""
        flash("El pedido {} pasó a «{}».{}".format(folio, nuevo, extra), "ok")
    return redirect(url_for("admin.pedido", folio=folio))


# ------------------------------------------------------------------ cupones

@bp.route("/cupones")
def cupones():
    lista = consulta("""SELECT c.*, COUNT(u.id) AS usos, COALESCE(SUM(u.descuento), 0) AS descuento_total
                        FROM cupones c LEFT JOIN cupon_uso u ON u.cupon_id = c.id
                        GROUP BY c.id ORDER BY c.activo DESC, c.codigo""")
    return render_template("admin/cupones.html", cupones=lista, hoy=date.today().isoformat())


@bp.route("/cupones/nuevo", methods=["GET", "POST"])
@bp.route("/cupones/<int:cid>/editar", methods=["GET", "POST"])
def cupon_form(cid=None):
    c = None
    if cid:
        c = consulta("SELECT * FROM cupones WHERE id = ?", (cid,), uno=True)
        if not c:
            abort(404)
    errores, f = [], request.form
    if request.method == "POST":
        datos = {
            "codigo": re.sub(r"\s+", "", (f.get("codigo") or "").upper()),
            "descripcion": (f.get("descripcion") or "").strip() or None,
            "tipo": f.get("tipo"),
            "valor": _real(f.get("valor")),
            "compra_minima": _real(f.get("compra_minima"), 0) or 0,
            "inicio": f.get("inicio") or None,
            "fin": f.get("fin") or None,
            "usos_maximos": _entero(f.get("usos_maximos"), 0) or None,
            "usos_por_cliente": max(1, _entero(f.get("usos_por_cliente"), 1)),
            "solo_primera_compra": 1 if f.get("solo_primera_compra") else 0,
            "destacado": 1 if f.get("destacado") else 0,
            "activo": 1 if f.get("activo") else 0,
        }
        if not re.match(r"^[A-Z0-9]{4,20}$", datos["codigo"]):
            errores.append("El código debe tener de 4 a 20 letras o números, sin espacios.")
        if datos["tipo"] not in ("porcentaje", "monto"):
            errores.append("Elige el tipo de descuento.")
        if datos["valor"] is None or datos["valor"] <= 0:
            errores.append("El valor debe ser mayor que 0.")
        elif datos["tipo"] == "porcentaje" and datos["valor"] > 90:
            errores.append("Un descuento porcentual no puede pasar de 90 %.")
        for campo in ("inicio", "fin"):
            if datos[campo] and not re.match(r"^\d{4}-\d{2}-\d{2}$", datos[campo]):
                errores.append("La fecha de {} no es válida.".format(campo))
        if datos["inicio"] and datos["fin"] and datos["fin"] < datos["inicio"]:
            errores.append("La fecha de fin debe ser posterior al inicio.")
        if consulta("SELECT 1 FROM cupones WHERE codigo = ? AND id <> ?", (datos["codigo"], cid or 0), uno=True):
            errores.append("Ya existe un cupón con ese código.")
        if not errores:
            cols = list(datos.keys())
            if c:
                ejecutar("UPDATE cupones SET " + ", ".join(k + " = ?" for k in cols) + " WHERE id = ?",
                         [datos[k] for k in cols] + [cid])
            else:
                ejecutar("INSERT INTO cupones (" + ", ".join(cols) + ") VALUES (" + ", ".join("?" * len(cols)) + ")",
                         [datos[k] for k in cols])
            flash("Cupón {} guardado.".format(datos["codigo"]), "ok")
            return redirect(url_for("admin.cupones"))
    return render_template("admin/cupon_form.html", c=c, f=f if request.method == "POST" else None,
                           errores=errores)


@bp.route("/cupones/<int:cid>/activo", methods=["POST"])
def cupon_activo(cid):
    c = consulta("SELECT codigo, activo FROM cupones WHERE id = ?", (cid,), uno=True)
    if not c:
        abort(404)
    ejecutar("UPDATE cupones SET activo = ? WHERE id = ?", (0 if c["activo"] else 1, cid))
    flash("Cupón {} {}.".format(c["codigo"], "desactivado" if c["activo"] else "activado"), "ok")
    return redirect(url_for("admin.cupones"))


# --------------------------------------------------------------------- kits

@bp.route("/kits")
def kits():
    lista = consulta("""SELECT k.*, pe.nombre AS pez, pe.slug AS pez_slug FROM kits_pez k
                        JOIN peces pe ON pe.id = k.pez_id ORDER BY pe.nombre""")
    db = get_db()
    resueltos = {k["id"]: sv.kit_de_pez(db, k["pez_slug"]) for k in lista}
    return render_template("admin/kits.html", kits=lista, resueltos=resueltos)


@bp.route("/kits/<int:kid>", methods=["GET", "POST"])
def kit(kid):
    k = consulta("""SELECT k.*, pe.nombre AS pez, pe.slug AS pez_slug FROM kits_pez k
                    JOIN peces pe ON pe.id = k.pez_id WHERE k.id = ?""", (kid,), uno=True)
    if not k:
        abort(404)
    if request.method == "POST":
        accion = request.form.get("accion")
        if accion == "datos":
            nombre = (request.form.get("nombre") or "").strip()
            pct = _real(request.form.get("descuento_pct"), -1)
            if not nombre or not 0 <= pct <= 50:
                flash("Escribe un nombre y un descuento entre 0 y 50 %.", "error")
            else:
                ejecutar("UPDATE kits_pez SET nombre = ?, descuento_pct = ?, activo = ? WHERE id = ?",
                         (nombre, pct, 1 if request.form.get("activo") else 0, kid))
                flash("Equipo actualizado.", "ok")
        elif accion == "agregar":
            pid = _entero(request.form.get("producto_id"))
            rol = request.form.get("rol")
            alt = _entero(request.form.get("alternativa_de")) or None
            if rol not in sv.NOMBRE_ROL or not consulta("SELECT 1 FROM productos WHERE id = ?", (pid,), uno=True):
                flash("Elige un producto y un rol válidos.", "error")
            elif alt and not consulta("SELECT 1 FROM kit_componentes WHERE id = ? AND kit_id = ? "
                                      "AND alternativa_de IS NULL", (alt, kid), uno=True):
                flash("La pieza principal elegida no pertenece a este equipo.", "error")
            else:
                if alt:
                    rol = consulta("SELECT rol FROM kit_componentes WHERE id = ?", (alt,), uno=True)["rol"]
                ejecutar("""INSERT INTO kit_componentes (kit_id, producto_id, rol, cantidad, orden, alternativa_de)
                            VALUES (?, ?, ?, ?, ?, ?)""",
                         (kid, pid, rol, max(1, _entero(request.form.get("cantidad"), 1)),
                          _entero(request.form.get("orden")), alt))
                flash("Pieza agregada al equipo.", "ok")
        elif accion == "quitar":
            ejecutar("DELETE FROM kit_componentes WHERE id = ? AND kit_id = ?",
                     (_entero(request.form.get("componente_id")), kid))
            flash("Pieza quitada (y sus alternativas).", "ok")
        return redirect(url_for("admin.kit", kid=kid))
    comps = consulta("""SELECT kc.*, pr.nombre, pr.sku, pr.existencias, pr.precio FROM kit_componentes kc
                        JOIN productos pr ON pr.id = kc.producto_id WHERE kc.kit_id = ?
                        ORDER BY kc.orden, kc.id""", (kid,))
    principales = [c for c in comps if c["alternativa_de"] is None]
    alternativas = {}
    for c in comps:
        if c["alternativa_de"]:
            alternativas.setdefault(c["alternativa_de"], []).append(c)
    productos = consulta("""SELECT pr.id, pr.nombre, pr.sku, c.nombre AS categoria FROM productos pr
                            JOIN categorias c ON c.id = pr.categoria_id WHERE pr.activo = 1
                            ORDER BY c.id, pr.nombre""")
    return render_template("admin/kit.html", k=k, principales=principales, alternativas=alternativas,
                           productos=productos, roles=sv.ROLES_KIT,
                           resuelto=sv.kit_de_pez(get_db(), k["pez_slug"]))


# ------------------------------------------------------------------- avisos

@bp.route("/avisos")
def avisos():
    resumen = consulta("""SELECT pr.id, pr.nombre, pr.slug, pr.existencias,
                             SUM(a.notificado_en IS NULL AND a.cancelado = 0) AS en_espera,
                             SUM(a.notificado_en IS NOT NULL) AS notificados,
                             MIN(CASE WHEN a.notificado_en IS NULL AND a.cancelado = 0 THEN a.creado_en END) AS desde
                          FROM avisos_reabasto a JOIN productos pr ON pr.id = a.producto_id
                          GROUP BY pr.id ORDER BY en_espera DESC, pr.nombre""")
    detalle = consulta("""SELECT a.*, pr.nombre AS producto, u.nombre AS cliente, u.email
                          FROM avisos_reabasto a JOIN productos pr ON pr.id = a.producto_id
                          JOIN usuarios u ON u.id = a.usuario_id
                          ORDER BY a.notificado_en IS NOT NULL, a.cancelado, a.creado_en DESC""")
    return render_template("admin/avisos.html", resumen=resumen, detalle=detalle)


# --------------------------------------------------------------- temporadas

@bp.route("/temporadas", methods=["GET", "POST"])
def temporadas():
    db = get_db()
    peces = consulta("SELECT * FROM peces ORDER BY nombre")
    if request.method == "POST":
        with transaccion(db):
            for pez in peces:
                for mes in range(1, 13):
                    valor = _entero(request.form.get("t-{}-{}".format(pez["id"], mes)), -1)
                    if 0 <= valor <= 3:
                        db.execute("""INSERT INTO temporadas (pez_id, mes, intensidad) VALUES (?, ?, ?)
                                      ON CONFLICT(pez_id, mes) DO UPDATE SET intensidad = excluded.intensidad""",
                                   (pez["id"], mes, valor))
        flash("Calendario de temporadas actualizado.", "ok")
        return redirect(url_for("admin.temporadas"))
    mapa = {}
    for r in consulta("SELECT * FROM temporadas"):
        mapa.setdefault(r["pez_id"], {})[r["mes"]] = r["intensidad"]
    return render_template("admin/temporadas.html", peces=peces, mapa=mapa, mes_hoy=sv.mes_actual())
