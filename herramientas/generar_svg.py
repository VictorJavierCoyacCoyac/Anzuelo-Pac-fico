"""Genera todas las imágenes SVG propias del proyecto (sin marcas reales).

    python3 herramientas/generar_svg.py           # genera lo que falte
    python3 herramientas/generar_svg.py --todo    # vuelve a generar todo (sobrescribe)

Crea:
  static/img/logo.svg, logo-icono.svg
  static/img/categorias/<slug>.svg
  static/img/productos/<sku>.svg
  static/img/anzuelos/<sku>.svg           (anzuelos grandes del laboratorio)
  static/img/peces/<pez>/nado-1..4.svg, interesado.svg

Solo se usan atributos de presentación (fill, stroke...), sin <style> ni scripts,
para que funcionen con la Content-Security-Policy estricta del sitio.
Si reemplazaste un archivo por uno propio, NO uses --todo.
"""
import math
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from seed import CATEGORIAS, PECES, PRODUCTOS  # noqa: E402

IMG = os.path.join(RAIZ, "static", "img")
SOBRESCRIBIR = "--todo" in sys.argv

OCEANO, TURQUESA, ARENA, CORAL, TINTA = "#0B4F6C", "#20A4B4", "#F4EBD9", "#E8684A", "#1B2631"
FUENTE = "system-ui, 'Segoe UI', Roboto, sans-serif"


def guardar(ruta_rel, contenido):
    ruta = os.path.join(IMG, ruta_rel)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    if os.path.exists(ruta) and not SOBRESCRIBIR:
        return False
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(contenido)
    return True


def svg(ancho, alto, cuerpo, titulo=""):
    t = "<title>{}</title>".format(titulo) if titulo else ""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            'role="img">{t}{c}</svg>\n').format(w=ancho, h=alto, t=t, c=cuerpo)


def f(x):
    return ("%.1f" % x).rstrip("0").rstrip(".")


# ======================================================================= PECES

PARAMS_PECES = {
    # lomo, cuerpo, vientre, aleta, contorno, h (media altura), x0 (pedúnculo), xs (hocico), cola, dorsal, rasgos
    "pargo-lunarejo": dict(lomo="#C9505E", cuerpo="#E57F86", vientre="#F8CFC6", aleta="#D9545F", borde="#8E2F3A",
                           h=27, x0=52, xs=192, cola="recta", dorsal="espinosa", rasgos=["lunar"]),
    "huachinango": dict(lomo="#B71F1F", cuerpo="#D7342F", vientre="#F5A58E", aleta="#C42B26", borde="#7A1414",
                        h=28, x0=50, xs=194, cola="recta", dorsal="espinosa", rasgos=["ojo_grande"]),
    "robalo": dict(lomo="#7D8A93", cuerpo="#C3CCD2", vientre="#EEF2F4", aleta="#9AA7B0", borde="#4C5860",
                   h=21, x0=46, xs=200, cola="horquilla", dorsal="doble", rasgos=["linea_negra", "mandibula"]),
    "corvina": dict(lomo="#A68C47", cuerpo="#D9C47E", vientre="#F5EDD3", aleta="#C2A75C", borde="#6E5B26",
                    h=23, x0=48, xs=196, cola="recta", dorsal="doble", rasgos=["puntitos"]),
    "sierra": dict(lomo="#4E6E82", cuerpo="#BFCDD6", vientre="#EEF3F6", aleta="#7E98A8", borde="#344B59",
                   h=16, x0=42, xs=204, cola="luna", dorsal="baja", rasgos=["manchas_amarillas", "pinulas_grises"]),
    "dorado": dict(lomo="#2F9A4C", cuerpo="#6CC15B", vientre="#F3D23B", aleta="#3A8FC4", borde="#1F6633",
                   h=26, x0=46, xs=198, cola="luna", dorsal="larga", rasgos=["cabeza_roma", "puntos_azules"]),
    "jurel": dict(lomo="#4F6780", cuerpo="#8FA3B5", vientre="#DCE4EB", aleta="#6E869C", borde="#33475B",
                  h=26, x0=50, xs=192, cola="luna", dorsal="doble", rasgos=["escudetes", "mancha_opercular"]),
    "pez-gallo": dict(lomo="#6A757E", cuerpo="#A3AEB6", vientre="#E3E8EC", aleta="#7D8A94", borde="#434D55",
                      h=24, x0=50, xs=194, cola="horquilla", dorsal="cresta", rasgos=["franjas"]),
    "atun-aleta-amarilla": dict(lomo="#1F3A68", cuerpo="#5D7DA8", vientre="#D5DEE9", aleta="#F2C230", borde="#13264A",
                                h=27, x0=44, xs=198, cola="luna", dorsal="atun", rasgos=["pinulas", "banda_dorada"]),
    "mojarra": dict(lomo="#9AA6AF", cuerpo="#CBD3D9", vientre="#F1F4F6", aleta="#B4BEC5", borde="#5F6B74",
                    h=28, x0=62, xs=180, cola="horquilla", dorsal="espinosa", rasgos=["ojo_grande"]),
    "lisa": dict(lomo="#5F6C76", cuerpo="#A6B0B8", vientre="#E4E8EB", aleta="#86929B", borde="#3E4950",
                 h=18, x0=48, xs=196, cola="horquilla", dorsal="baja", rasgos=["rayas"]),
    "botete": dict(lomo="#8A6A45", cuerpo="#B08A5E", vientre="#F2E8D2", aleta="#9C7A54", borde="#5B4230",
                   h=36, x0=82, xs=182, cola="redonda", dorsal="botete", rasgos=["manchas_cafe", "boca_chica"]),
}

# Por frame: ángulo de la cola, flexión del cuerpo, ángulo de la aleta pectoral, ondulación de aletas
FRAMES = [(14, 2.5, 18, 1.5), (4, 0.8, -4, 0.5), (-14, -2.5, -18, -1.5), (-4, -0.8, 4, -0.5)]
CY = 64


def _y_contorno(x, x0, xs, h, arriba=True):
    """Altura aproximada del contorno (elipse) para anclar aletas."""
    xc, semi = (x0 + xs) / 2.0, (xs - x0) / 2.0
    t = max(-1.0, min(1.0, (x - xc) / semi))
    dy = h * math.sqrt(max(0.0, 1 - t * t))
    return CY - dy if arriba else CY + dy


def _cuerpo(p, b):
    x0, xs, h = p["x0"], p["xs"], p["h"]
    xm = (x0 + xs) / 2.0 - 4
    roma = "cabeza_roma" in p["rasgos"]
    redondo = p["cola"] == "redonda"
    ped = 0.32 if redondo else 0.22
    sup_c1 = (xs - 2, CY - h * 1.05) if roma else (xs - 8, CY - h * 0.75)
    return ("M{xs},{y1} C{a},{b1} {c},{d} {xm},{d} C{e},{d} {g},{i} {x0},{j} "
            "L{x0},{k} C{g},{l} {e},{m} {xm},{m} C{n},{m} {o},{q} {xs},{y1} Z").format(
        xs=f(xs), y1=f(CY + 1), a=f(sup_c1[0]), b1=f(sup_c1[1]), c=f(xs - 42), d=f(CY - h),
        xm=f(xm), e=f(x0 + 34), g=f(x0 + 12), i=f(CY - h * 0.36 + b), x0=f(x0), j=f(CY - h * ped + b),
        k=f(CY + h * ped + b), l=f(CY + h * 0.36 + b), m=f(CY + h * 0.96), n=f(xs - 38),
        o=f(xs - 5), q=f(CY + h * 0.55))


def _cola(p, angulo, b):
    h, tipo = p["h"], p["cola"]
    s = max(14.0, h)
    if tipo == "luna":       # en media luna (atún, dorado, sierra, jurel)
        d = "M2,0 L-6,-{a} Q-16,-{b} -30,-{c} Q-20,-{a} -17,0 Q-20,{a} -30,{c} Q-16,{b} -6,{a} Z".format(
            a=f(s * 0.25), b=f(s * 0.8), c=f(s * 1.35))
    elif tipo == "horquilla":
        d = "M2,0 L-6,-{a} Q-18,-{b} -30,-{c} Q-24,-{a} -22,0 Q-24,{a} -30,{c} Q-18,{b} -6,{a} Z".format(
            a=f(s * 0.3), b=f(s * 0.85), c=f(s * 1.05))
    elif tipo == "redonda":
        d = "M2,0 L-4,-{a} Q-22,-{b} -26,0 Q-22,{b} -4,{a} Z".format(a=f(s * 0.22), b=f(s * 0.55))
    else:                    # recta / ligeramente escotada (pargos, corvina)
        d = "M2,0 L-6,-{a} L-28,-{c} Q-24,0 -28,{c} L-6,{a} Z".format(a=f(s * 0.3), c=f(s * 0.95))
    return ('<g transform="translate({x} {y}) rotate({ang})"><path d="{d}" fill="{fi}" stroke="{st}" '
            'stroke-width="1.6" stroke-linejoin="round"/>'
            '<path d="M-6,0 L-24,0" stroke="{st}" stroke-width="0.8" opacity="0.5"/></g>').format(
        x=f(p["x0"] + 1), y=f(CY + b), ang=f(angulo), d=d, fi=p["aleta"], st=p["borde"])


def _dorsal(p, onda):
    x0, xs, h, tipo = p["x0"], p["xs"], p["h"], p["dorsal"]
    largo = xs - x0
    fi, st = p["aleta"], p["borde"]
    partes = []

    def aleta(xa, xb, alto, picos=0, inclinacion=0.35, color=fi):
        ya, yb = _y_contorno(xa, x0, xs, h) + 2, _y_contorno(xb, x0, xs, h) + 2
        xp = xa + (xb - xa) * inclinacion
        yp = min(ya, yb) - alto
        if picos:
            pts = []
            for i in range(picos + 1):
                t = i / float(picos)
                x = xa + (xb - xa) * t
                base = _y_contorno(x, x0, xs, h)
                altura = alto * (1 - abs(t - inclinacion) * 0.9) + (2 if i % 2 else 0)
                pts.append("{},{}".format(f(x - onda), f(base - altura)))
            d = "M{},{} L{} L{},{} Z".format(f(xa), f(ya), " L".join(pts), f(xb), f(yb))
        else:
            d = "M{},{} Q{},{} {},{} Q{},{} {},{} Z".format(
                f(xa), f(ya), f(xp - 6 - onda), f(yp), f(xp + 4 - onda), f(yp + 2),
                f(xb - 4), f(yb - alto * 0.25), f(xb), f(yb))
        partes.append('<path d="{}" fill="{}" stroke="{}" stroke-width="1.4" stroke-linejoin="round"/>'.format(d, color, st))

    if tipo == "espinosa":
        aleta(x0 + largo * 0.28, x0 + largo * 0.66, h * 0.55, picos=8, inclinacion=0.3)
    elif tipo == "doble":
        aleta(x0 + largo * 0.45, x0 + largo * 0.66, h * 0.6, picos=5, inclinacion=0.3)
        aleta(x0 + largo * 0.18, x0 + largo * 0.42, h * 0.38)
    elif tipo == "baja":
        aleta(x0 + largo * 0.5, x0 + largo * 0.68, h * 0.55)
        aleta(x0 + largo * 0.22, x0 + largo * 0.34, h * 0.5)
    elif tipo == "larga":   # dorado: de la cabeza a la cola
        aleta(x0 + largo * 0.1, x0 + largo * 0.86, h * 0.42, picos=16, inclinacion=0.85)
    elif tipo == "atun":
        aleta(x0 + largo * 0.5, x0 + largo * 0.66, h * 0.45, color=p["lomo"])
        aleta(x0 + largo * 0.28, x0 + largo * 0.4, h * 0.95, inclinacion=0.2, color=p["aleta"])
    elif tipo == "botete":
        aleta(x0 + largo * 0.12, x0 + largo * 0.3, h * 0.35)
    elif tipo == "cresta":  # pez gallo: espinas larguísimas
        aleta(x0 + largo * 0.18, x0 + largo * 0.42, h * 0.45)
        for i in range(7):
            x = x0 + largo * (0.5 + i * 0.045)
            base = _y_contorno(x, x0, xs, h) + 1
            alto = h * (1.5 - i * 0.1)
            punta_x = x - alto * 0.55 - onda * 2
            partes.append(
                '<path d="M{x},{y} Q{cx},{cy} {px},{py}" fill="none" stroke="{st}" stroke-width="2.4" '
                'stroke-linecap="round"/>'.format(x=f(x), y=f(base), cx=f(x - 4), cy=f(base - alto * 0.7),
                                                  px=f(punta_x), py=f(base - alto), st=st))
        membrana = "M{a},{b} L{c},{d} L{e},{g} Z".format(
            a=f(x0 + largo * 0.5), b=f(_y_contorno(x0 + largo * 0.5, x0, xs, h)),
            c=f(x0 + largo * 0.5 - h * 1.0 - onda * 2), d=f(_y_contorno(x0 + largo * 0.5, x0, xs, h) - h * 1.4),
            e=f(x0 + largo * 0.77), g=f(_y_contorno(x0 + largo * 0.77, x0, xs, h)))
        partes.insert(0, '<path d="{}" fill="{}" opacity="0.55"/>'.format(membrana, fi))
    return "".join(partes)


def _anal(p, onda):
    x0, xs, h = p["x0"], p["xs"], p["h"]
    largo = xs - x0
    xa, xb = x0 + largo * 0.2, x0 + largo * (0.36 if p["dorsal"] != "larga" else 0.55)
    if p["dorsal"] == "botete":
        xa, xb = x0 + largo * 0.12, x0 + largo * 0.28
    ya, yb = _y_contorno(xa, x0, xs, h, False) - 2, _y_contorno(xb, x0, xs, h, False) - 2
    alto = h * (0.75 if p["dorsal"] == "atun" else 0.42)
    color = p["aleta"]
    d = "M{},{} Q{},{} {},{} Q{},{} {},{} Z".format(
        f(xa), f(ya), f(xa + (xb - xa) * 0.25 - onda), f(max(ya, yb) + alto), f(xa + (xb - xa) * 0.4 - onda),
        f(max(ya, yb) + alto * 0.9), f(xb - 3), f(yb + alto * 0.2), f(xb), f(yb))
    pelvica_x = x0 + largo * 0.68
    py = _y_contorno(pelvica_x, x0, xs, h, False) - 2
    pelvica = "M{a},{b} Q{c},{d} {e},{g} Z".format(a=f(pelvica_x), b=f(py), c=f(pelvica_x - 10 - onda),
                                                    d=f(py + h * 0.45), e=f(pelvica_x - 14), g=f(py + 1))
    return ('<path d="{}" fill="{}" stroke="{}" stroke-width="1.4" stroke-linejoin="round"/>'
            '<path d="{}" fill="{}" stroke="{}" stroke-width="1.2" stroke-linejoin="round"/>').format(
        d, color, p["borde"], pelvica, p["aleta"], p["borde"])


def _rasgos(p, b):
    x0, xs, h = p["x0"], p["xs"], p["h"]
    largo = xs - x0
    out = []
    r = p["rasgos"]
    if "lunar" in r:
        out.append('<ellipse cx="{}" cy="{}" rx="{}" ry="{}" fill="#1B1B1B" opacity="0.85"/>'.format(
            f(x0 + largo * 0.5), f(CY - h * 0.15), f(h * 0.24), f(h * 0.22)))
    if "linea_negra" in r:
        out.append('<path d="M{},{} Q{},{} {},{}" fill="none" stroke="#1B2631" stroke-width="2.6" '
                   'stroke-linecap="round"/>'.format(f(x0 + 4), f(CY + b * 0.8), f(x0 + largo * 0.5),
                                                     f(CY - h * 0.28), f(xs - largo * 0.22), f(CY - h * 0.35)))
    if "puntitos" in r:
        for i in range(10):
            x = x0 + largo * (0.25 + 0.05 * i)
            out.append('<circle cx="{}" cy="{}" r="1.3" fill="{}" opacity="0.6"/>'.format(
                f(x), f(CY - h * 0.45 + (i % 3) * 5), p["borde"]))
    if "manchas_amarillas" in r:
        for fila, dy in enumerate((-0.35, 0.05)):
            for i in range(6):
                x = x0 + largo * (0.2 + i * 0.1 + fila * 0.05)
                out.append('<ellipse cx="{}" cy="{}" rx="4.2" ry="2.8" fill="#F2C53D" stroke="#C99A12" '
                           'stroke-width="0.6"/>'.format(f(x), f(CY + h * dy + b * (1 - i / 6.0))))
    if "puntos_azules" in r:
        for i in range(9):
            x = x0 + largo * (0.2 + 0.07 * i)
            out.append('<circle cx="{}" cy="{}" r="1.8" fill="#2E86C1" opacity="0.85"/>'.format(
                f(x), f(CY - h * 0.3 + (i % 3) * 7)))
    if "escudetes" in r:
        out.append('<path d="M{},{} L{},{}" stroke="{}" stroke-width="3" stroke-dasharray="3 2" '
                   'stroke-linecap="round"/>'.format(f(x0 + 2), f(CY + b), f(x0 + largo * 0.35), f(CY + b * 0.3),
                                                     p["borde"]))
    if "mancha_opercular" in r:
        out.append('<circle cx="{}" cy="{}" r="2.6" fill="#1B2631"/>'.format(f(xs - largo * 0.24), f(CY - h * 0.38)))
    if "franjas" in r:
        for k in (0.38, 0.6):
            x = x0 + largo * k
            out.append('<path d="M{},{} Q{},{} {},{}" fill="none" stroke="#2C3A44" stroke-width="4.5" '
                       'stroke-linecap="round" opacity="0.75"/>'.format(
                           f(x + 8), f(CY - h * 0.85), f(x - 6), f(CY), f(x + 2), f(CY + h * 0.8)))
    if "pinulas" in r or "pinulas_grises" in r:
        color = p["aleta"] if "pinulas" in r else "#8A9AA5"
        for i in range(5):
            x = x0 + 8 + i * 6.5
            yt = _y_contorno(x, x0, xs, h) + (b * (1 - i / 5.0)) * 0.6
            yb = _y_contorno(x, x0, xs, h, False) + (b * (1 - i / 5.0)) * 0.6
            out.append('<path d="M{a},{y} l-4,-5 l2,6 Z" fill="{c}" stroke="{s}" stroke-width="0.5"/>'
                       '<path d="M{a},{y2} l-4,5 l2,-6 Z" fill="{c}" stroke="{s}" stroke-width="0.5"/>'.format(
                           a=f(x), y=f(yt + 2), y2=f(yb - 2), c=color, s=p["borde"]))
    if "banda_dorada" in r:
        out.append('<path d="M{},{} Q{},{} {},{}" fill="none" stroke="#F2C230" stroke-width="2.5" '
                   'opacity="0.7"/>'.format(f(x0 + largo * 0.3), f(CY - h * 0.05), f(x0 + largo * 0.6),
                                            f(CY - h * 0.3), f(xs - largo * 0.15), f(CY - h * 0.15)))
    if "rayas" in r:
        for dy in (-0.45, -0.15, 0.15):
            out.append('<path d="M{},{} Q{},{} {},{}" fill="none" stroke="{}" stroke-width="1.6" '
                       'opacity="0.45"/>'.format(f(x0 + 6), f(CY + h * dy + b), f(x0 + largo * 0.5),
                                                 f(CY + h * dy - 2), f(xs - largo * 0.2), f(CY + h * dy),
                                                 p["borde"]))
    if "manchas_cafe" in r:
        for (dx, dy, rr) in [(0.3, -0.55, 5), (0.45, -0.3, 6), (0.6, -0.6, 4.5), (0.72, -0.35, 4),
                             (0.38, 0.0, 4), (0.55, -0.05, 5), (0.2, -0.2, 4)]:
            out.append('<circle cx="{}" cy="{}" r="{}" fill="#5B4230" opacity="0.75"/>'.format(
                f(x0 + largo * dx), f(CY + h * dy), f(rr)))
    return "".join(out)


def _cabeza(p, interesado):
    x0, xs, h = p["x0"], p["xs"], p["h"]
    largo = xs - x0
    out = []
    # opérculo (agalla)
    gx = xs - largo * (0.27 if p["cola"] != "redonda" else 0.35)
    out.append('<path d="M{},{} Q{},{} {},{}" fill="none" stroke="{}" stroke-width="1.6" opacity="0.6" '
               'stroke-linecap="round"/>'.format(f(gx), f(CY - h * 0.6), f(gx - 7), f(CY), f(gx), f(CY + h * 0.6),
                                                 p["borde"]))
    # ojo
    radio = h * (0.2 if "ojo_grande" in p["rasgos"] else 0.16) + 1.5
    if p["cola"] == "redonda":
        radio = h * 0.15
    if interesado:
        radio *= 1.5
    ex, ey = xs - largo * (0.13 if p["cola"] != "redonda" else 0.2), CY - h * 0.28
    out.append('<circle cx="{x}" cy="{y}" r="{r}" fill="#FFFFFF" stroke="{s}" stroke-width="1.2"/>'
               '<circle cx="{px}" cy="{y}" r="{pr}" fill="#111"/>'
               '<circle cx="{hx}" cy="{hy}" r="{hr}" fill="#FFFFFF"/>'.format(
                   x=f(ex), y=f(ey), r=f(radio), s=p["borde"], px=f(ex + radio * 0.15),
                   pr=f(radio * (0.62 if interesado else 0.55)), hx=f(ex + radio * 0.35),
                   hy=f(ey - radio * 0.3), hr=f(radio * 0.22)))
    # boca
    if interesado:
        out.append('<ellipse cx="{}" cy="{}" rx="{}" ry="{}" fill="#5A1A1A" stroke="{}" stroke-width="1.2"/>'
                   '<ellipse cx="{}" cy="{}" rx="{}" ry="{}" fill="#E8848A"/>'.format(
                       f(xs - 3), f(CY + 3), f(4.5 if p["cola"] != "redonda" else 4), f(5.5), p["borde"],
                       f(xs - 3.5), f(CY + 5.5), f(2.4), f(1.8)))
        # burbujas
        for (dx, dy, rr) in [(8, -7, 3), (15, -17, 4.5), (10, -29, 2.6), (17, -36, 1.8)]:
            out.append('<circle cx="{}" cy="{}" r="{}" fill="#DFF6F8" fill-opacity="0.55" stroke="#FFFFFF" '
                       'stroke-width="1.3"/>'.format(f(min(216, xs + dx)), f(CY + dy), f(rr)))
    else:
        bx = xs - (4 if "boca_chica" in p["rasgos"] else 9)
        out.append('<path d="M{},{} Q{},{} {},{}" fill="none" stroke="{}" stroke-width="1.6" '
                   'stroke-linecap="round"/>'.format(f(xs), f(CY + 2), f(xs - 4), f(CY + 5), f(bx), f(CY + 4),
                                                     p["borde"]))
    if "mandibula" in p["rasgos"]:
        out.append('<path d="M{},{} L{},{}" stroke="{}" stroke-width="1.2" opacity="0.6"/>'.format(
            f(xs - 1), f(CY + 3), f(xs - 18), f(CY + 8), p["borde"]))
    return "".join(out)


def _pectoral(p, angulo):
    xs, x0, h = p["xs"], p["x0"], p["h"]
    largo = xs - x0
    x, y = xs - largo * (0.32 if p["cola"] != "redonda" else 0.4), CY + h * 0.12
    return ('<g transform="translate({x} {y}) rotate({a})"><path d="M0,0 Q-10,-6 -{l},2 Q-10,6 0,3 Z" '
            'fill="{fi}" stroke="{st}" stroke-width="1.1" opacity="0.92"/></g>').format(
        x=f(x), y=f(y), a=f(angulo), l=f(h * 0.75 + 4), fi=p["aleta"], st=p["borde"])


def pez(slug, frame, interesado=False):
    p = PARAMS_PECES[slug]
    cola, b, pect, onda = FRAMES[frame]
    if interesado:
        cola, b, pect, onda = 6, 1.0, 22, 0.5
    grad = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="{}"/><stop offset="0.45" stop-color="{}"/>'
            '<stop offset="1" stop-color="{}"/></linearGradient></defs>').format(p["lomo"], p["cuerpo"], p["vientre"])
    cuerpo = '<path d="{}" fill="url(#g)" stroke="{}" stroke-width="1.8" stroke-linejoin="round"/>'.format(
        _cuerpo(p, b), p["borde"])
    brillo = '<path d="M{},{} Q{},{} {},{}" fill="none" stroke="#FFFFFF" stroke-width="2.2" opacity="0.35" ' \
             'stroke-linecap="round"/>'.format(f(p["x0"] + 30), f(CY - p["h"] * 0.55), f((p["x0"] + p["xs"]) / 2),
                                               f(CY - p["h"] * 0.85), f(p["xs"] - 40), f(CY - p["h"] * 0.6))
    contenido = (grad + _cola(p, cola, b) + _dorsal(p, onda) + _anal(p, onda) + cuerpo + brillo
                 + _rasgos(p, b) + _pectoral(p, pect) + _cabeza(p, interesado))
    nombre = next(n for s, n, _c, _a, _d in PECES if s == slug)
    return svg(220, 120, contenido, nombre + (" (interesado)" if interesado else ""))


# ===================================================================== ANZUELOS

HOOK_COLOR = {"circular": "#1B2631", "j": "#8C6239", "triple": "#7F8C8D", "octopus": "#34495E",
              "kahle": "#B03A2E", "aberdeen": "#C9A227"}


def _punta(x, y, ang, color, grosor):
    """Punta con muerte (barb) en (x, y) apuntando en el ángulo dado (grados, 0 = arriba)."""
    return ('<g transform="translate({x} {y}) rotate({a})">'
            '<path d="M0,-{l} L{w},0 L-{w},0 Z" fill="{c}"/>'
            '<path d="M{w2},-{l2} L{bx},{by}" stroke="{c}" stroke-width="{g2}" stroke-linecap="round"/>'
            '</g>').format(x=f(x), y=f(y), a=f(ang), l=f(grosor * 2.6), w=f(grosor * 0.55), c=color,
                           w2=f(grosor * 0.2), l2=f(grosor * 1.6), bx=f(grosor * 1.6), by=f(grosor * 0.6),
                           g2=f(grosor * 0.55))


def anzuelo_elementos(tipo, color=None):
    """Elementos SVG de un anzuelo en un lienzo de 200 × 300, con el ojo arriba en (100, 30)."""
    c = color or HOOK_COLOR[tipo]
    g = {"aberdeen": 5, "octopus": 11, "triple": 7}.get(tipo, 8)
    brillo = "#FFFFFF"

    def trazo(d, extra=""):
        return ('<path d="{d}" fill="none" stroke="{c}" stroke-width="{g}" stroke-linecap="round" '
                'stroke-linejoin="round"{e}/>'
                '<path d="{d}" fill="none" stroke="{b}" stroke-width="{g2}" stroke-linecap="round" '
                'opacity="0.28" transform="translate(-{o} -{o})"/>').format(d=d, c=c, g=g, e=extra, b=brillo,
                                                                         g2=f(g * 0.3), o=f(g * 0.2))

    ojo = '<circle cx="100" cy="30" r="13" fill="none" stroke="{}" stroke-width="{}"/>'.format(c, f(g * 0.8))
    if tipo == "j":
        return ojo + trazo("M100,43 L100,205 C100,268 170,268 170,205 L170,172") + _punta(170, 172, 0, c, g)
    if tipo == "circular":
        return ojo + trazo("M100,43 L100,175 C100,258 188,262 188,190 C188,152 160,140 138,158") + \
            _punta(138, 158, -60, c, g)
    if tipo == "kahle":
        return ojo + trazo("M100,43 C70,90 52,160 72,215 C92,268 176,262 182,196 C186,160 168,140 150,136") + \
            _punta(150, 136, -75, c, g)
    if tipo == "octopus":
        ojo = ('<circle cx="88" cy="34" r="13" fill="none" stroke="{}" stroke-width="{}" '
               'transform="rotate(-25 100 40)"/>').format(c, f(g * 0.75))
        return ojo + trazo("M100,47 L100,150 C100,245 194,245 194,160 L194,130") + _punta(194, 130, 0, c, g)
    if tipo == "aberdeen":
        return ojo + trazo("M100,43 L100,222 C100,276 160,276 160,222 L160,196") + _punta(160, 196, 0, c, g)
    if tipo == "triple":
        return (ojo + trazo("M100,43 L100,190")
                + trazo("M100,188 C100,250 160,250 160,200 L160,180") + _punta(160, 180, 0, c, g)
                + trazo("M100,188 C100,250 40,250 40,200 L40,180") + _punta(40, 180, 0, c, g)
                + trazo("M100,190 C96,230 112,248 122,236") + _punta(122, 236, 40, c, g * 0.8))
    raise ValueError(tipo)


ANZUELO_DE_SKU = {"ANZ-CIR-40": "circular", "ANZ-J-20": "j", "ANZ-TRI-2": "triple", "ANZ-OCT-60": "octopus",
                  "ANZ-KAH-10": "kahle", "ANZ-ABE-6": "aberdeen"}


def anzuelo_grande(tipo, nombre):
    return svg(200, 300, anzuelo_elementos(tipo), nombre)


# ==================================================================== PRODUCTOS

def fondo_producto():
    return ('<rect width="400" height="300" rx="18" fill="{a}"/>'
            '<path d="M0,240 Q50,225 100,240 T200,240 T300,240 T400,240 V300 H0 Z" fill="{t}" opacity="0.12"/>'
            '<path d="M0,262 Q50,248 100,262 T200,262 T300,262 T400,262 V300 H0 Z" fill="{o}" opacity="0.08"/>'
            ).format(a=ARENA, t=TURQUESA, o=OCEANO)


def etiqueta(texto, x=380, y=278):
    return ('<text x="{x}" y="{y}" text-anchor="end" font-family="{fu}" font-size="17" font-weight="700" '
            'fill="{c}" opacity="0.75">{t}</text>').format(x=x, y=y, fu=FUENTE, c=OCEANO, t=texto)


def triple_chico(x, y, escala=0.22, color="#7F8C8D"):
    return '<g transform="translate({} {}) scale({}) translate(-100 -30)">{}</g>'.format(
        f(x), f(y), f(escala), anzuelo_elementos("triple", color))


def dibujo_anzuelo_paquete(tipo, tamano):
    tarjeta = ('<rect x="120" y="22" width="160" height="236" rx="12" fill="#FFFFFF" stroke="#D8CDB8" stroke-width="2"/>'
               '<rect x="120" y="22" width="160" height="44" rx="12" fill="{o}"/>'
               '<rect x="120" y="52" width="160" height="14" fill="{o}"/>'
               '<circle cx="200" cy="36" r="6" fill="{a}"/>'
               '<text x="200" y="60" text-anchor="middle" font-family="{fu}" font-size="13" font-weight="700" '
               'fill="#FFFFFF">ANZUELO PACÍFICO</text>'
               '<text x="200" y="248" text-anchor="middle" font-family="{fu}" font-size="22" font-weight="800" '
               'fill="{c}">{t}</text>').format(o=OCEANO, a=ARENA, fu=FUENTE, c=CORAL, t=tamano)
    hook = '<g transform="translate(200 78) scale(0.52) translate(-100 -30)">{}</g>'.format(anzuelo_elementos(tipo))
    return tarjeta + hook


def dibujo_surtido():
    out = ['<rect x="70" y="50" width="260" height="190" rx="14" fill="#FFFFFF" stroke="#C9BBA0" stroke-width="3"/>']
    tipos = ["j", "circular", "kahle", "aberdeen", "octopus", "j"]
    for i, t in enumerate(tipos):
        cx, cy = 113 + (i % 3) * 87, 62 + (i // 3) * 90
        out.append('<rect x="{}" y="{}" width="78" height="80" rx="8" fill="{}" opacity="0.35"/>'.format(
            cx - 39, cy, TURQUESA))
        out.append('<g transform="translate({} {}) scale(0.24) translate(-100 -30)">{}</g>'.format(
            cx, cy + 8, anzuelo_elementos(t)))
    out.append(etiqueta("100 pzas"))
    return "".join(out)


def dibujo_senuelo(sub, color):
    if sub == "cucharilla":
        return ('<defs><linearGradient id="m" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/>'
                '<stop offset="0.5" stop-color="{c}"/><stop offset="1" stop-color="#7F8C8D"/></linearGradient></defs>'
                '<g transform="rotate(-18 200 140)"><ellipse cx="190" cy="140" rx="85" ry="38" fill="url(#m)" '
                'stroke="#5D6D7E" stroke-width="3"/><ellipse cx="170" cy="130" rx="40" ry="12" fill="#FFFFFF" '
                'opacity="0.6"/><circle cx="100" cy="140" r="9" fill="none" stroke="#5D6D7E" stroke-width="3"/>'
                '<circle cx="282" cy="140" r="8" fill="none" stroke="#5D6D7E" stroke-width="3"/></g>'
                ).format(c=color) + triple_chico(300, 112, 0.3)   # el triple cuelga del extremo
    if sub == "popper":
        return ('<path d="M95,140 Q95,105 150,102 L290,108 Q320,112 322,140 Q320,168 290,172 L150,178 '
                'Q95,175 95,140 Z" fill="{c}" stroke="#8E3B2A" stroke-width="3"/>'
                '<path d="M110,150 Q200,175 300,160 L290,172 L150,178 Q105,172 110,150 Z" fill="#FFFFFF" opacity="0.8"/>'
                '<ellipse cx="102" cy="140" rx="10" ry="30" fill="#5A1A1A"/>'
                '<circle cx="132" cy="128" r="10" fill="#FFF" stroke="#333" stroke-width="2"/>'
                '<circle cx="134" cy="128" r="5" fill="#111"/>').format(c=color) + \
            triple_chico(175, 178, 0.28) + triple_chico(290, 172, 0.28)
    if sub == "minnow":
        return ('<path d="M120,140 Q140,100 230,104 Q300,108 318,140 Q300,172 230,176 Q140,180 120,140 Z" '
                'fill="#D9E3EA" stroke="#2C5D6E" stroke-width="3"/>'
                '<path d="M125,132 Q150,106 230,106 Q300,110 316,138 Q240,120 125,132 Z" fill="{c}"/>'
                '<path d="M318,140 L345,118 L340,152 Z" fill="#9FD8DF" opacity="0.8" stroke="#2C5D6E" stroke-width="2"/>'
                '<path d="M120,140 L88,118 L92,162 Z" fill="{c}" stroke="#2C5D6E" stroke-width="2"/>'
                '<circle cx="290" cy="132" r="9" fill="#FFF" stroke="#333" stroke-width="2"/>'
                '<circle cx="292" cy="132" r="4.5" fill="#111"/>').format(c=color) + \
            triple_chico(180, 176, 0.26) + triple_chico(270, 174, 0.26)
    if sub == "jig":
        return ('<defs><linearGradient id="j" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{c}"/>'
                '<stop offset="0.5" stop-color="#9FD8DF"/><stop offset="1" stop-color="{c}"/></linearGradient></defs>'
                '<g transform="rotate(-12 200 140)"><path d="M80,140 Q120,112 200,108 Q290,112 330,140 Q290,168 '
                '200,172 Q120,168 80,140 Z" fill="url(#j)" stroke="#1F3A68" stroke-width="3"/>'
                '<path d="M110,140 L310,140" stroke="#FFFFFF" stroke-width="3" opacity="0.6"/>'
                '<circle cx="300" cy="132" r="7" fill="#F2C230" stroke="#333" stroke-width="2"/>'
                '<circle cx="80" cy="140" r="7" fill="none" stroke="#555" stroke-width="3"/></g>').format(c=color) + \
            '<g transform="translate(70 120) scale(0.3) translate(-100 -30)">{}</g>'.format(
                anzuelo_elementos("j", "#7F8C8D"))
    if sub in ("pluma", "arrastre"):
        hebras = []
        cols = [color, "#F3D23B", color, "#FFFFFF"] if sub == "pluma" else [color, "#9FD8DF", "#FFFFFF", color]
        for i in range(14):
            y = 112 + i * 4.2
            hebras.append('<path d="M190,{y} Q120,{y2} 70,{y3}" stroke="{c}" stroke-width="5" fill="none" '
                          'stroke-linecap="round"/>'.format(y=f(y), y2=f(y + (i - 7) * 2), y3=f(y + (i - 7) * 5),
                                                            c=cols[i % len(cols)]))
        return ("".join(hebras)
                + '<path d="M185,108 L300,118 Q335,140 300,162 L185,172 Z" fill="{c}" stroke="#13264A" '
                  'stroke-width="3"/><circle cx="292" cy="132" r="8" fill="#FFF"/><circle cx="294" cy="132" r="4" '
                  'fill="#111"/>'.format(c="#1F3A68" if sub == "arrastre" else "#2F9A4C")
                + '<g transform="translate(120 128) scale(0.4) rotate(90) translate(-100 -30)">{}</g>'.format(
                    anzuelo_elementos("octopus", "#5D6D7E")))
    if sub == "vinil":
        segs = []
        for i in range(6):
            x = 130 + i * 30
            segs.append('<ellipse cx="{}" cy="{}" rx="22" ry="{}" fill="{}" stroke="#A0522D" stroke-width="2"/>'.format(
                x, 150 - math.sin(i / 5.0 * math.pi) * 25, 26 - i * 1.5, color))
        return ('<path d="M90,150 L60,120 M90,150 L58,175 M92,148 L70,150" stroke="#A0522D" stroke-width="4" '
                'stroke-linecap="round"/>' + "".join(segs)
                + '<path d="M300,150 Q360,90 370,60 M300,145 Q350,110 380,100" stroke="#A0522D" stroke-width="2.5" '
                  'fill="none"/><circle cx="285" cy="135" r="5" fill="#111"/>'
                + etiqueta("x5"))
    raise ValueError(sub)


def dibujo_cana(color, largo):
    x1, y1 = 60, 250
    x2, y2 = 60 + 300 * largo, 250 - 220 * largo
    dx, dy = (x2 - x1), (y2 - y1)

    def punto(t):
        return x1 + dx * t, y1 + dy * t

    out = []
    a, b = punto(0), punto(0.18)
    out.append('<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="#C8A27A" stroke-width="16" stroke-linecap="round"/>'.format(
        f(a[0]), f(a[1]), f(b[0]), f(b[1])))
    c, d = punto(0.18), punto(0.26)
    out.append('<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="#333" stroke-width="13"/>'.format(
        f(c[0]), f(c[1]), f(d[0]), f(d[1])))
    for t0, t1, w in [(0.26, 0.5, 9), (0.5, 0.75, 6.5), (0.75, 1.0, 4)]:
        p0, p1 = punto(t0), punto(t1)
        out.append('<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="{}" stroke-width="{}" stroke-linecap="round"/>'.format(
            f(p0[0]), f(p0[1]), f(p1[0]), f(p1[1]), color, w))
    for t in (0.36, 0.52, 0.66, 0.79, 0.9, 0.99):
        p = punto(t)
        out.append('<circle cx="{}" cy="{}" r="{}" fill="none" stroke="#7F8C8D" stroke-width="2"/>'.format(
            f(p[0] + 5), f(p[1] + 7), f(7 - t * 4)))
    # línea colgando
    p = punto(1.0)
    out.append('<path d="M{},{} Q{},{} {},{}" stroke="#555" stroke-width="1.2" fill="none"/>'.format(
        f(p[0]), f(p[1]), f(p[0] + 8), f(p[1] + 60), f(p[0] + 2), f(p[1] + 100)))
    return "".join(out) + etiqueta("")


def dibujo_carrete(color):
    return ('<rect x="185" y="215" width="70" height="14" rx="6" fill="#555"/>'
            '<path d="M212,215 L212,175 L230,175 L230,215 Z" fill="#666"/>'
            '<ellipse cx="200" cy="140" rx="70" ry="52" fill="{c}" stroke="#13264A" stroke-width="3"/>'
            '<ellipse cx="185" cy="135" rx="30" ry="18" fill="#FFFFFF" opacity="0.25"/>'
            '<rect x="110" y="100" width="40" height="80" rx="8" fill="#BFC9CA" stroke="#566573" stroke-width="3"/>'
            '<rect x="118" y="108" width="24" height="64" rx="4" fill="{t}"/>'
            '<path d="M115,95 Q60,140 115,185" fill="none" stroke="#95A5A6" stroke-width="5"/>'
            '<line x1="245" y1="140" x2="305" y2="95" stroke="#2C3E50" stroke-width="8" stroke-linecap="round"/>'
            '<ellipse cx="312" cy="88" rx="12" ry="16" fill="#1B2631"/>'
            '<circle cx="245" cy="140" r="12" fill="#2C3E50"/>').format(c=color, t=TURQUESA)


def dibujo_linea(color, texto):
    return ('<ellipse cx="200" cy="80" rx="95" ry="26" fill="#D5D8DC" stroke="#7F8C8D" stroke-width="3"/>'
            '<rect x="105" y="80" width="190" height="130" fill="{c}"/>'
            '<g stroke="#FFFFFF" stroke-width="1.5" opacity="0.35">' +
            "".join('<line x1="105" y1="{y}" x2="295" y2="{y}"/>'.format(y=86 + i * 9) for i in range(14)) +
            '</g><ellipse cx="200" cy="210" rx="95" ry="26" fill="{c}" stroke="#7F8C8D" stroke-width="3"/>'
            '<path d="M105,80 L105,210 M295,80 L295,210" stroke="#7F8C8D" stroke-width="3"/>'
            '<ellipse cx="200" cy="80" rx="30" ry="9" fill="#7F8C8D"/>'
            '<rect x="140" y="125" width="120" height="44" rx="8" fill="#FFFFFF" opacity="0.92"/>'
            '<text x="200" y="155" text-anchor="middle" font-family="{fu}" font-size="22" font-weight="800" '
            'fill="{o}">{t}</text>').format(c=color, fu=FUENTE, o=OCEANO, t=texto)


def dibujo_plomada(sub):
    gris = ('<defs><radialGradient id="p" cx="0.35" cy="0.35" r="0.8"><stop offset="0" stop-color="#D5D8DC"/>'
            '<stop offset="1" stop-color="#566573"/></radialGradient></defs>')
    if sub == "oliva":
        return gris + "".join('<ellipse cx="{}" cy="{}" rx="34" ry="22" fill="url(#p)" stroke="#424949" '
                              'stroke-width="2"/>'.format(130 + i * 70, 150 + (i % 2) * 20) for i in range(3)) + \
            etiqueta("1 oz")
    if sub == "oliva2":
        return gris + "".join('<ellipse cx="{}" cy="{}" rx="46" ry="30" fill="url(#p)" stroke="#424949" '
                              'stroke-width="2"/>'.format(150 + i * 100, 150) for i in range(2)) + etiqueta("2 oz")
    if sub == "piramide":
        return gris + "".join('<path d="M{a},210 L{b},90 L{c},210 Z" fill="url(#p)" stroke="#424949" stroke-width="2"/>'
                              '<circle cx="{b}" cy="80" r="9" fill="none" stroke="#7F8C8D" stroke-width="3"/>'.format(
                                  a=95 + i * 90, b=135 + i * 90, c=175 + i * 90) for i in range(3)) + etiqueta("4 oz")
    if sub == "trolling":
        return gris + ('<path d="M90,150 Q120,110 220,112 Q300,118 320,150 Q300,182 220,188 Q120,190 90,150 Z" '
                       'fill="url(#p)" stroke="#424949" stroke-width="3"/>'
                       '<path d="M170,186 L200,230 L250,186 Z" fill="#7F8C8D" stroke="#424949" stroke-width="2"/>'
                       '<circle cx="80" cy="150" r="9" fill="none" stroke="#7F8C8D" stroke-width="3"/>'
                       '<circle cx="330" cy="150" r="9" fill="none" stroke="#7F8C8D" stroke-width="3"/>') + etiqueta("4 oz")
    raise ValueError(sub)


def dibujo_flotador(color):
    out = []
    for i, (x, esc) in enumerate([(140, 1.0), (260, 0.8)]):
        out.append('<g transform="translate({} 150) scale({})">'
                   '<line x1="0" y1="-95" x2="0" y2="95" stroke="#333" stroke-width="4"/>'
                   '<path d="M-48,0 A48,48 0 0 1 48,0 Z" fill="{}" stroke="#7A3B2E" stroke-width="3"/>'
                   '<path d="M-48,0 A48,48 0 0 0 48,0 Z" fill="#FFFFFF" stroke="#7A3B2E" stroke-width="3"/>'
                   '<ellipse cx="-16" cy="-22" rx="12" ry="7" fill="#FFFFFF" opacity="0.5"/></g>'.format(x, esc, color))
    return "".join(out)


def dibujo_hielera():
    return ('<rect x="90" y="110" width="220" height="120" rx="14" fill="{c}" stroke="#8E3B2A" stroke-width="3"/>'
            '<rect x="82" y="86" width="236" height="36" rx="10" fill="#FFFFFF" stroke="#8E3B2A" stroke-width="3"/>'
            '<path d="M140,86 Q140,55 200,55 Q260,55 260,86" fill="none" stroke="#5D6D7E" stroke-width="8" '
            'stroke-linecap="round"/><rect x="170" y="140" width="60" height="24" rx="5" fill="#FFFFFF" opacity="0.85"/>'
            '<text x="200" y="158" text-anchor="middle" font-family="{fu}" font-size="15" font-weight="800" '
            'fill="{o}">25 L</text>').format(c=CORAL, fu=FUENTE, o=OCEANO)


def dibujo_chaleco():
    return ('<path d="M150,60 L120,80 L100,240 L190,240 L190,120 Q175,95 170,60 Z" fill="#F39C12" stroke="#9A5B0B" '
            'stroke-width="3"/><path d="M250,60 L280,80 L300,240 L210,240 L210,120 Q225,95 230,60 Z" fill="#F39C12" '
            'stroke="#9A5B0B" stroke-width="3"/>'
            '<rect x="100" y="150" width="200" height="12" fill="#1B2631"/><rect x="100" y="195" width="200" height="12" '
            'fill="#1B2631"/><rect x="190" y="145" width="20" height="22" rx="3" fill="#7F8C8D"/>'
            '<rect x="190" y="190" width="20" height="22" rx="3" fill="#7F8C8D"/>'
            '<path d="M128,110 L178,112 M222,112 L272,110" stroke="#FFFFFF" stroke-width="6" opacity="0.8"/>')


def dibujo_pinzas():
    return ('<path d="M200,150 L330,95 L335,105 L210,160 Z" fill="#95A5A6" stroke="#566573" stroke-width="2"/>'
            '<path d="M200,150 L330,205 L335,195 L210,140 Z" fill="#BFC9CA" stroke="#566573" stroke-width="2"/>'
            '<path d="M205,145 Q130,120 70,90 L62,104 Q125,140 200,158 Z" fill="{c}" stroke="#13264A" stroke-width="2"/>'
            '<path d="M205,155 Q130,180 70,210 L62,196 Q125,160 200,142 Z" fill="{c}" stroke="#13264A" stroke-width="2"/>'
            '<circle cx="205" cy="150" r="10" fill="#566573"/>').format(c=OCEANO)


def dibujo_caja(sub=None):
    out = ['<rect x="80" y="120" width="240" height="110" rx="10" fill="{}" stroke="#13264A" stroke-width="3"/>'.format(
        TURQUESA),
        '<rect x="90" y="80" width="220" height="40" rx="6" fill="#FFFFFF" stroke="#13264A" stroke-width="3"/>',
        '<rect x="100" y="52" width="200" height="30" rx="6" fill="#D6EAF8" stroke="#13264A" stroke-width="3"/>']
    for i in range(4):
        out.append('<line x1="{x}" y1="82" x2="{x}" y2="118" stroke="#13264A" stroke-width="2"/>'.format(x=134 + i * 44))
    out.append('<rect x="180" y="160" width="40" height="18" rx="4" fill="#F2C230" stroke="#13264A" stroke-width="2"/>')
    return "".join(out)


def dibujo_kit(sub):
    if sub == "muelle":
        return ('<g transform="translate(-30 10) scale(0.85)">' + dibujo_cana("#0B4F6C", 0.85) + '</g>'
                + '<g transform="translate(150 120) scale(0.55)">' + dibujo_caja() + '</g>'
                + '<g transform="translate(240 70) scale(0.4)">' + dibujo_flotador(CORAL) + '</g>'
                + etiqueta("Kit"))
    return ('<g transform="translate(-20 0)">' + dibujo_cana("#20A4B4", 0.95) + '</g>'
            + '<g transform="translate(150 110) scale(0.55)">' + dibujo_carrete("#20A4B4") + '</g>'
            + '<g transform="translate(60 150) scale(0.45)">' + dibujo_plomada("piramide").replace(etiqueta("4 oz"), "") + '</g>'
            + etiqueta("Kit"))


def producto_svg(p):
    d = p["dibujo"]
    tipo = d[0]
    if tipo == "anzuelo":
        cuerpo = dibujo_anzuelo_paquete(d[1], p["tamano"])
    elif tipo == "surtido":
        cuerpo = dibujo_surtido()
    elif tipo == "senuelo":
        cuerpo = dibujo_senuelo(d[1], d[2])
    elif tipo == "cana":
        cuerpo = dibujo_cana(d[1], d[2])
    elif tipo == "carrete":
        cuerpo = dibujo_carrete(d[1])
    elif tipo == "linea":
        cuerpo = dibujo_linea(d[1], d[2])
    elif tipo == "plomada":
        cuerpo = dibujo_plomada(d[1])
    elif tipo == "flotador":
        cuerpo = dibujo_flotador(d[1])
    elif tipo == "hielera":
        cuerpo = dibujo_hielera()
    elif tipo == "chaleco":
        cuerpo = dibujo_chaleco()
    elif tipo == "pinzas":
        cuerpo = dibujo_pinzas()
    elif tipo == "caja":
        cuerpo = dibujo_caja()
    elif tipo == "kit":
        cuerpo = dibujo_kit(d[1])
    else:
        raise ValueError(tipo)
    return svg(400, 300, fondo_producto() + cuerpo, p["nombre"])


# ======================================================== LOGO Y CATEGORÍAS

def logo_icono_elementos():
    """Anzuelo azul océano cuya curva forma una ola turquesa (lienzo 64 × 64)."""
    return ('<circle cx="30" cy="8" r="5" fill="none" stroke="{o}" stroke-width="3.4"/>'
            '<path d="M30,13 L30,38 C30,54 54,54 54,38 L54,30" fill="none" stroke="{o}" stroke-width="4.4" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
            '<path d="M54,24 L57,32 L51,32 Z" fill="{o}"/>'
            '<path d="M32,44 Q37,38 42,43 Q46,47 51,41" fill="none" stroke="{t}" stroke-width="3.6" '
            'stroke-linecap="round"/>'
            '<path d="M6,52 Q13,46 20,52 T34,52" fill="none" stroke="{t}" stroke-width="3.2" stroke-linecap="round"/>'
            ).format(o=OCEANO, t=TURQUESA)


def logo():
    texto = ('<text x="70" y="42" font-family="{fu}" font-size="30" fill="{ti}" font-weight="500">Anzuelo '
             '<tspan font-weight="800" fill="{o}">Pacífico</tspan></text>').format(fu=FUENTE, ti=TINTA, o=OCEANO)
    return svg(340, 64, logo_icono_elementos() + texto, "Anzuelo Pacífico")


ICONOS = {
    "anzuelos": '<circle cx="32" cy="10" r="5" fill="none" stroke="{o}" stroke-width="3.5"/><path d="M32,15 V40 '
                'C32,56 52,56 52,40 V32" fill="none" stroke="{o}" stroke-width="4" stroke-linecap="round"/>'
                '<path d="M52,26 L56,34 L48,34 Z" fill="{o}"/>',
    "senuelos": '<path d="M10,32 Q22,16 42,20 Q54,24 56,32 Q54,40 42,44 Q22,48 10,32 Z" fill="{t}" stroke="{o}" '
                'stroke-width="3"/><circle cx="46" cy="29" r="3" fill="{o}"/><path d="M10,32 L4,24 M10,32 L4,40" '
                'stroke="{o}" stroke-width="3" stroke-linecap="round"/><path d="M28,44 V54 Q28,58 32,56" fill="none" '
                'stroke="{o}" stroke-width="2.5"/>',
    "canas": '<path d="M8,58 L56,8" stroke="{o}" stroke-width="4" stroke-linecap="round"/><path d="M8,58 L20,46" '
             'stroke="{c}" stroke-width="8" stroke-linecap="round"/><path d="M56,8 Q60,30 54,44" fill="none" '
             'stroke="{o}" stroke-width="1.8"/><circle cx="30" cy="36" r="3" fill="none" stroke="{o}" stroke-width="2"/>',
    "carretes": '<circle cx="30" cy="34" r="16" fill="{t}" stroke="{o}" stroke-width="3.5"/><circle cx="30" cy="34" '
                'r="5" fill="{o}"/><path d="M42,24 L54,12" stroke="{o}" stroke-width="4" stroke-linecap="round"/>'
                '<circle cx="56" cy="10" r="4" fill="{c}"/><path d="M22,52 H40" stroke="{o}" stroke-width="4" '
                'stroke-linecap="round"/>',
    "lineas": '<ellipse cx="32" cy="14" rx="18" ry="6" fill="none" stroke="{o}" stroke-width="3"/><path d="M14,14 '
              'V48 M50,14 V48" stroke="{o}" stroke-width="3"/><ellipse cx="32" cy="48" rx="18" ry="6" fill="{t}" '
              'stroke="{o}" stroke-width="3"/><path d="M16,24 H48 M16,31 H48 M16,38 H48" stroke="{t}" stroke-width="3"/>',
    "accesorios": '<rect x="8" y="24" width="48" height="30" rx="5" fill="{t}" stroke="{o}" stroke-width="3"/>'
                  '<path d="M22,24 V16 H42 V24" fill="none" stroke="{o}" stroke-width="3.5"/><path d="M8,36 H56" '
                  'stroke="{o}" stroke-width="3"/><rect x="28" y="32" width="8" height="8" rx="2" fill="{c}"/>',
    "kits": '<path d="M10,22 H54 L50,56 H14 Z" fill="{t}" stroke="{o}" stroke-width="3" stroke-linejoin="round"/>'
            '<path d="M22,22 Q22,8 32,8 Q42,8 42,22" fill="none" stroke="{o}" stroke-width="3.5"/>'
            '<path d="M26,36 L30,42 L40,30" fill="none" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round" '
            'stroke-linejoin="round"/>',
}


# ========================================================================= main

def main():
    hechos = 0
    hechos += guardar("logo.svg", logo())
    hechos += guardar("logo-icono.svg", svg(64, 64, logo_icono_elementos(), "Anzuelo Pacífico"))
    for nombre, slug in CATEGORIAS:
        hechos += guardar("categorias/{}.svg".format(slug),
                          svg(64, 64, ICONOS[slug].format(o=OCEANO, t=TURQUESA, c=CORAL), nombre))
    for p in PRODUCTOS:
        hechos += guardar("productos/{}.svg".format(p["sku"].lower()), producto_svg(p))
        if p["sku"] in ANZUELO_DE_SKU:
            hechos += guardar("anzuelos/{}.svg".format(p["sku"].lower()),
                              anzuelo_grande(ANZUELO_DE_SKU[p["sku"]], p["nombre"]))
    for slug, _n, _c, _a, _d in PECES:
        for i in range(4):
            hechos += guardar("peces/{}/nado-{}.svg".format(slug, i + 1), pez(slug, i))
        hechos += guardar("peces/{}/interesado.svg".format(slug), pez(slug, 0, interesado=True))
    print("SVG generados: {} (usa --todo para sobrescribir los existentes)".format(hechos))


if __name__ == "__main__":
    main()
