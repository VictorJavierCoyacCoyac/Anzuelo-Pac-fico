"""Tienda pública: inicio, catálogo, detalle, laboratorio, temporadas y kits."""
import os
from datetime import date

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template,
                   request, url_for)

import servicios as sv
from db import ahora, consulta, ejecutar, get_db
from seguridad import login_required, quiere_json

bp = Blueprint("tienda", __name__)

# Clases A–F del laboratorio (sección 7); los anzuelos nuevos del panel van después.
ORDEN_LABORATORIO = ["ANZ-CIR-40", "ANZ-J-20", "ANZ-TRI-2", "ANZ-OCT-60", "ANZ-KAH-10", "ANZ-ABE-6"]

ORDENES = {
    "relevancia": "Relevancia",
    "precio_asc": "Precio: menor a mayor",
    "precio_desc": "Precio: mayor a menor",
    "nuevo": "Más nuevo",
}


def _numero(valor):
    try:
        return float(valor) if valor not in (None, "") else None
    except ValueError:
        return None


def _cupon_destacado():
    hoy = date.today().isoformat()
    return consulta(
        """SELECT * FROM cupones WHERE destacado = 1 AND activo = 1
           AND (inicio IS NULL OR inicio <= ?) AND (fin IS NULL OR fin >= ?)
           ORDER BY id LIMIT 1""", (hoy, hoy), uno=True)


# ------------------------------------------------------------------- inicio

@bp.route("/")
def inicio():
    db = get_db()
    destacados = consulta(
        """SELECT * FROM productos WHERE activo = 1 AND destacado = 1
           ORDER BY existencias = 0, id LIMIT 6""")
    # vista previa del laboratorio: el anzuelo circular con sus 2 peces de mayor nivel
    anzuelo = consulta(
        """SELECT pr.* FROM productos pr JOIN anzuelo_pez ap ON ap.producto_id = pr.id
           WHERE pr.activo = 1 GROUP BY pr.id ORDER BY MAX(ap.nivel) DESC, pr.id LIMIT 1""", uno=True)
    peces_preview = []
    if anzuelo:
        for f in consulta("""SELECT pe.* FROM anzuelo_pez ap JOIN peces pe ON pe.id = ap.pez_id
                             WHERE ap.producto_id = ? ORDER BY ap.nivel DESC, pe.id LIMIT 2""",
                          (anzuelo["id"],)):
            d = dict(f)
            d["frames"], d["frame_interesado"] = sv.frames_de_pez(f)
            peces_preview.append(d)
    mes = sv.mes_actual()
    return render_template(
        "inicio.html", destacados=destacados, anzuelo=anzuelo, peces_preview=peces_preview,
        temporada=sv.peces_en_temporada(db, mes), mes=mes, cupon=_cupon_destacado())


# ----------------------------------------------------------------- catálogo

@bp.route("/catalogo")
def catalogo():
    a = request.args
    cat, pez, q = a.get("cat", ""), a.get("pez", ""), a.get("q", "").strip()
    minimo, maximo = _numero(a.get("min")), _numero(a.get("max"))
    disp = a.get("disp", "")
    orden = a.get("orden", "relevancia")
    if orden not in ORDENES:
        orden = "relevancia"
    try:
        pagina = max(1, int(a.get("p", 1)))
    except ValueError:
        pagina = 1

    where, params = ["pr.activo = 1"], []
    if cat:
        where.append("c.slug = ?")
        params.append(cat)
    if minimo is not None:
        where.append("pr.precio >= ?")
        params.append(minimo)
    if maximo is not None:
        where.append("pr.precio <= ?")
        params.append(maximo)
    if pez:
        # anzuelos que atraen al pez (relación anzuelo–pez) + piezas de su kit
        where.append("""(pr.id IN (SELECT ap.producto_id FROM anzuelo_pez ap
                                   JOIN peces pe ON pe.id = ap.pez_id WHERE pe.slug = ?)
                         OR pr.id IN (SELECT kc.producto_id FROM kit_componentes kc
                                   JOIN kits_pez k ON k.id = kc.kit_id
                                   JOIN peces pe ON pe.id = k.pez_id WHERE pe.slug = ?))""")
        params += [pez, pez]
    if disp == "disponible":
        where.append("pr.existencias > 0")
    elif disp == "agotado":
        where.append("pr.existencias = 0")
    if q:
        where.append("(pr.nombre LIKE ? OR pr.sku LIKE ? OR pr.descripcion LIKE ?)")
        patron = "%{}%".format(q)
        params += [patron, patron, patron]

    orden_sql = {
        "precio_asc": "pr.precio ASC, pr.nombre",
        "precio_desc": "pr.precio DESC, pr.nombre",
        "nuevo": "pr.creado_en DESC, pr.id DESC",
        "relevancia": "pr.existencias = 0, pr.destacado DESC, c.id, pr.nombre",
    }[orden]
    orden_params = []
    if q and orden == "relevancia":
        orden_sql = "(pr.sku = ? COLLATE NOCASE) DESC, (pr.nombre LIKE ?) DESC, " + orden_sql
        orden_params = [q, "{}%".format(q)]

    base = "FROM productos pr JOIN categorias c ON c.id = pr.categoria_id WHERE " + " AND ".join(where)
    total = consulta("SELECT COUNT(*) " + base, params, uno=True)[0]
    por_pagina = current_app.config["POR_PAGINA"]
    paginas = max(1, (total + por_pagina - 1) // por_pagina)
    pagina = min(pagina, paginas)
    productos = consulta(
        "SELECT pr.*, c.nombre AS categoria " + base + " ORDER BY " + orden_sql + " LIMIT ? OFFSET ?",
        params + orden_params + [por_pagina, (pagina - 1) * por_pagina])

    filtros = {k: v for k, v in a.items() if k != "p" and v}
    return render_template(
        "catalogo.html", productos=productos, total=total, pagina=pagina, paginas=paginas,
        filtros=filtros, ordenes=ORDENES, orden=orden,
        categorias=consulta("SELECT * FROM categorias ORDER BY id"),
        peces=consulta("SELECT slug, nombre FROM peces ORDER BY nombre"),
        cat_actual=consulta("SELECT * FROM categorias WHERE slug = ?", (cat,), uno=True) if cat else None)


# ------------------------------------------------------------------ detalle

@bp.route("/producto/<slug>")
def producto(slug):
    db = get_db()
    p = consulta("""SELECT pr.*, c.nombre AS categoria, c.slug AS categoria_slug
                    FROM productos pr JOIN categorias c ON c.id = pr.categoria_id
                    WHERE pr.slug = ? AND pr.activo = 1""", (slug,), uno=True)
    if not p:
        abort(404)
    en_temporada = sv.ids_en_temporada(db)
    peces = []
    for f in consulta("""SELECT pe.*, ap.nivel, ap.motivo FROM anzuelo_pez ap
                         JOIN peces pe ON pe.id = ap.pez_id WHERE ap.producto_id = ?
                         ORDER BY ap.nivel DESC, pe.nombre""", (p["id"],)):
        d = dict(f)
        d["frames"], d["frame_interesado"] = sv.frames_de_pez(f)
        d["en_temporada"] = f["id"] in en_temporada
        peces.append(d)
    relacionados = consulta("""SELECT * FROM productos WHERE categoria_id = ? AND id <> ? AND activo = 1
                               ORDER BY existencias = 0, destacado DESC, RANDOM() LIMIT 4""",
                            (p["categoria_id"], p["id"]))
    aviso = None
    if g.usuario:
        aviso = consulta("""SELECT * FROM avisos_reabasto WHERE producto_id = ? AND usuario_id = ?
                            AND cancelado = 0 AND notificado_en IS NULL""",
                         (p["id"], g.usuario["id"]), uno=True)
    return render_template("producto.html", p=p, peces=peces, relacionados=relacionados,
                           aviso=aviso, galeria=sv.galeria_producto(db, p), temporada=any(x["en_temporada"] for x in peces))


# ------------------------------------------------------- avísame (reabasto)

@bp.route("/producto/<slug>/avisame", methods=["POST"])
@login_required
def avisame(slug):
    p = consulta("SELECT id, nombre, existencias FROM productos WHERE slug = ? AND activo = 1",
                 (slug,), uno=True)
    if not p:
        abort(404)
    if p["existencias"] > 0:
        msg = "¡{} ya está disponible! Puedes comprarlo ahora.".format(p["nombre"])
    else:
        ejecutar("""INSERT INTO avisos_reabasto (producto_id, usuario_id, creado_en)
                    VALUES (?, ?, ?)
                    ON CONFLICT(producto_id, usuario_id) DO UPDATE SET
                      creado_en = excluded.creado_en, notificado_en = NULL, cancelado = 0""",
                 (p["id"], g.usuario["id"], ahora()))
        msg = "Listo: te avisaremos en la campana cuando llegue {}.".format(p["nombre"])
    if quiere_json():
        return jsonify(ok=True, mensaje=msg)
    flash(msg, "ok")
    return redirect(url_for("tienda.producto", slug=slug))


@bp.route("/producto/<slug>/avisame/cancelar", methods=["POST"])
@login_required
def avisame_cancelar(slug):
    p = consulta("SELECT id FROM productos WHERE slug = ?", (slug,), uno=True)
    if not p:
        abort(404)
    ejecutar("UPDATE avisos_reabasto SET cancelado = 1 WHERE producto_id = ? AND usuario_id = ?",
             (p["id"], g.usuario["id"]))
    if quiere_json():
        return jsonify(ok=True)
    flash("Cancelaste el aviso de este producto.", "info")
    return redirect(url_for("tienda.producto", slug=slug))


# -------------------------------------------------------------- laboratorio

@bp.route("/laboratorio")
def laboratorio():
    db = get_db()
    anzuelos = consulta(
        """SELECT pr.*, COUNT(ap.pez_id) AS num_peces FROM productos pr
           JOIN anzuelo_pez ap ON ap.producto_id = pr.id
           WHERE pr.activo = 1 GROUP BY pr.id ORDER BY pr.sku""")
    en_temporada = sv.ids_en_temporada(db)
    peces = []
    for f in consulta("SELECT * FROM peces ORDER BY nombre"):
        d = dict(f)
        d["frames"], d["frame_interesado"] = sv.frames_de_pez(f)
        d["en_temporada"] = f["id"] in en_temporada
        peces.append(d)
    orden = {sku: i for i, sku in enumerate(ORDEN_LABORATORIO)}
    anzuelos = sorted((dict(a, img_grande=imagen_anzuelo(a)) for a in anzuelos),
                      key=lambda a: (orden.get(a["sku"], len(orden)), a["sku"]))
    try:
        inicial = int(request.args.get("anzuelo", 0))
    except ValueError:
        inicial = 0
    return render_template("laboratorio.html", anzuelos=anzuelos, peces=peces,
                           anzuelo_inicial=inicial, modo=request.args.get("modo", "anzuelo"),
                           pez_inicial=request.args.get("pez", ""))


def imagen_anzuelo(p):
    """Imagen grande del laboratorio: static/img/anzuelos/<sku en minúsculas>.svg|.png.

    Si el anzuelo no tiene imagen grande (p. ej. uno nuevo del panel), usa la del producto.
    """
    for ext in (".png", ".svg"):
        ruta = "img/anzuelos/{}{}".format(p["sku"].lower(), ext)
        if os.path.isfile(os.path.join(current_app.static_folder, ruta)):
            return ruta
    return p["imagen"]


@bp.route("/api/anzuelos/<int:pid>/peces")
def api_peces_de_anzuelo(pid):
    db = get_db()
    p = consulta("SELECT * FROM productos WHERE id = ? AND activo = 1", (pid,), uno=True)
    if not p:
        return jsonify(error="Anzuelo no encontrado"), 404
    en_temporada = sv.ids_en_temporada(db)
    res = []
    for f in consulta("""SELECT pe.*, ap.nivel, ap.motivo FROM anzuelo_pez ap
                         JOIN peces pe ON pe.id = ap.pez_id WHERE ap.producto_id = ?
                         ORDER BY ap.nivel DESC, pe.nombre""", (pid,)):
        nado, interesado = sv.frames_de_pez(f)
        res.append({
            "id": f["id"], "slug": f["slug"], "nombre": f["nombre"],
            "cientifico": f["nombre_cientifico"], "nivel": f["nivel"], "motivo": f["motivo"],
            "frames": [url_for("static", filename=x) for x in nado],
            "frame_interesado": url_for("static", filename=interesado),
            "ancho": f["ancho_px"], "en_temporada": f["id"] in en_temporada,
        })
    return jsonify(res)


@bp.route("/api/peces/<slug>/anzuelos")
def api_anzuelos_de_pez(slug):
    pez = consulta("SELECT * FROM peces WHERE slug = ?", (slug,), uno=True)
    if not pez:
        return jsonify(error="Pez no encontrado"), 404
    filas = consulta("""SELECT pr.*, ap.nivel, ap.motivo FROM anzuelo_pez ap
                        JOIN productos pr ON pr.id = ap.producto_id
                        WHERE ap.pez_id = ? AND pr.activo = 1
                        ORDER BY ap.nivel DESC, pr.precio""", (pez["id"],))
    return jsonify([{
        "id": f["id"], "nombre": f["nombre"], "slug": f["slug"], "sku": f["sku"],
        "tamano": f["tamano"], "precio": f["precio"], "existencias": f["existencias"],
        "nivel": f["nivel"], "motivo": f["motivo"],
        "imagen": url_for("static", filename=imagen_anzuelo(f)),
        "url": url_for("tienda.producto", slug=f["slug"]),
    } for f in filas])


# -------------------------------------------------------------- temporadas

@bp.route("/creditos")
def creditos():
    fotos = consulta("""SELECT pi.ruta, pi.autor, pi.licencia, pi.fuente_url, pr.nombre, pr.slug
                        FROM producto_imagenes pi JOIN productos pr ON pr.id = pi.producto_id
                        WHERE pi.autor IS NOT NULL AND pr.activo = 1
                        ORDER BY pr.nombre, pi.orden""")
    return render_template("creditos.html", fotos=fotos)


@bp.route("/temporadas")
def temporadas():
    db = get_db()
    try:
        mes = int(request.args.get("mes", sv.mes_actual()))
    except ValueError:
        mes = sv.mes_actual()
    if not 1 <= mes <= 12:
        mes = sv.mes_actual()
    peces = consulta("SELECT * FROM peces ORDER BY nombre")
    mapa = {}
    for r in consulta("SELECT pez_id, mes, intensidad FROM temporadas"):
        mapa.setdefault(r["pez_id"], {})[r["mes"]] = r["intensidad"]
    return render_template("temporadas.html", mes=mes, mes_hoy=sv.mes_actual(), peces=peces,
                           mapa=mapa, en_temporada=sv.peces_en_temporada(db, mes))


# --------------------------------------------------------- arma tu equipo

@bp.route("/equipo/<slug>")
def equipo(slug):
    kit = sv.kit_de_pez(get_db(), slug)
    if not kit:
        abort(404)
    return render_template("equipo.html", kit=kit)


@bp.route("/api/kits/<slug>")
def api_kit(slug):
    kit = sv.kit_de_pez(get_db(), slug)
    if not kit:
        return jsonify(error="No hay un equipo armado para este pez."), 404
    datos = sv.kit_para_json(kit)
    for p in datos["piezas"]:
        p["producto"]["imagen_url"] = url_for("static", filename=p["producto"]["imagen"])
        p["producto"]["url"] = url_for("tienda.producto", slug=p["producto"]["slug"])
        p["producto"]["avisame_url"] = url_for("tienda.avisame", slug=p["producto"]["slug"])
    datos["pez"]["frames"] = [url_for("static", filename=x) for x in datos["pez"]["frames"]]
    datos["pez"]["frame_interesado"] = url_for("static", filename=datos["pez"]["frame_interesado"])
    datos["sesion"] = g.usuario is not None
    return jsonify(datos)
