"""Pruebas de aceptación (sección 14 de la especificación).

    .venv/bin/python -m unittest discover -s pruebas -v

Usan una base de datos temporal: no tocan anzuelo.db.
"""
import io
import os
import re
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
_TMP = tempfile.mkdtemp(prefix="anzuelo-pruebas-")
os.environ["ANZUELO_DB"] = os.path.join(_TMP, "prueba.db")
os.environ.setdefault("SECRET_KEY", "clave-solo-para-pruebas")

import seed  # noqa: E402
from app import create_app  # noqa: E402
from db import conectar  # noqa: E402
from seguridad import limitador  # noqa: E402

CLIENTE = ("cliente@anzuelopacifico.test", "Cliente2026!")
ADMIN = ("admin@anzuelopacifico.test", "Admin2026!")


def nueva_base():
    seed.main(["--reset"])


class Base(unittest.TestCase):
    csrf = False

    @classmethod
    def setUpClass(cls):
        nueva_base()

    def setUp(self):
        limitador._fallos.clear()          # el bloqueo por IP es global: que una prueba no afecte a otra
        self.app = create_app({"WTF_CSRF_ENABLED": self.csrf, "TESTING": True})
        self.c = self.app.test_client()

    # utilidades -------------------------------------------------------
    def db(self):
        return conectar(os.environ["ANZUELO_DB"])

    def uno(self, sql, params=()):
        con = self.db()
        try:
            return con.execute(sql, params).fetchone()
        finally:
            con.close()

    def login(self, cred, cliente=None):
        c = cliente or self.c
        return c.post("/cuenta/login", data={"email": cred[0], "password": cred[1]})

    def registrar(self, email, cliente=None):
        c = cliente or self.c
        r = c.post("/cuenta/registro", data={"nombre": "Prueba Pescador", "email": email, "telefono": "",
                                             "password": "Pesca2026x", "password2": "Pesca2026x"})
        self.assertEqual(r.status_code, 302, r.data[:500])

    def producto(self, sku):
        return self.uno("SELECT * FROM productos WHERE sku = ?", (sku,))

    def agregar(self, sku, cantidad=1):
        p = self.producto(sku)
        return self.c.post("/carrito/agregar", data={"producto_id": p["id"], "cantidad": cantidad},
                           headers={"X-Requested-With": "fetch"})

    def pagar(self, metodo="tarjeta", numero="4242 4242 4242 4242", entrega="tienda", **extra):
        datos = {"entrega": entrega, "metodo": metodo, "numero": numero, "titular": "Cliente Prueba",
                 "vencimiento": "12/40", "cvv": "123"}
        if entrega == "domicilio":
            datos.update({"direccion_id": "nueva", "calle": "Calle 1", "colonia": "Centro",
                          "ciudad": "Culiacán", "estado": "Sinaloa", "cp": "80000"})
        datos.update(extra)
        return self.c.post("/checkout", data=datos)

    def folio_de(self, respuesta):
        self.assertEqual(respuesta.status_code, 302, respuesta.data.decode()[:1500])
        m = re.search(r"(AP-\d{4}-\d{5})", respuesta.headers["Location"])
        self.assertIsNotNone(m)
        return m.group(1)


class FlujoCompra(Base):
    def test_registro_busqueda_compra_y_mis_pedidos(self):
        self.registrar("nuevo1@prueba.test")
        r = self.c.get("/catalogo?q=circular")
        self.assertIn("Anzuelo circular 4/0", r.data.decode())
        r = self.c.get("/catalogo?cat=anzuelos&pez=robalo&disp=disponible&orden=precio_asc")
        self.assertIn("Kahle", r.data.decode())
        antes = self.producto("ANZ-KAH-10")["existencias"]
        r = self.agregar("ANZ-KAH-10", 2)
        self.assertTrue(r.get_json()["ok"])
        self.assertEqual(r.get_json()["cuenta"], 2)
        folio = self.folio_de(self.pagar())
        self.assertIn(folio, self.c.get("/cuenta/pedidos").data.decode())
        self.assertEqual(self.producto("ANZ-KAH-10")["existencias"], antes - 2)
        mov = self.uno("SELECT * FROM movimientos_inventario WHERE tipo = 'venta' ORDER BY id DESC LIMIT 1")
        self.assertEqual(mov["cantidad"], -2)
        pago = self.uno("SELECT pg.* FROM pagos pg JOIN pedidos p ON p.id = pg.pedido_id WHERE p.folio = ?", (folio,))
        self.assertEqual(pago["ultimos4"], "4242")
        self.assertTrue(re.match(r"^tok_[0-9a-f]{24}$", pago["token"]))
        con = self.db()
        texto = " ".join(str(v) for fila in con.execute("SELECT * FROM pagos") for v in fila)
        con.close()
        self.assertNotIn("4242424242424242", texto)           # nunca el número completo

    def test_tarjeta_rechazada_oxxo_y_spei(self):
        self.registrar("nuevo2@prueba.test")
        self.agregar("ANZ-J-20")
        antes = self.producto("ANZ-J-20")["existencias"]
        r = self.pagar(numero="4000 0000 0000 0002")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Pago rechazado", r.data.decode())
        self.assertEqual(self.producto("ANZ-J-20")["existencias"], antes)
        r = self.pagar(numero="4242 4242 4242 4241")       # falla Luhn
        self.assertIn("Luhn", r.data.decode())
        folio = self.folio_de(self.pagar(metodo="oxxo", entrega="domicilio"))
        html = self.c.get("/pedido/{}/confirmacion".format(folio)).data.decode()
        self.assertIn("Paga en OXXO", html)
        self.assertIn("<rect x=", html)                        # código de barras SVG
        ref = self.uno("SELECT referencia FROM pagos ORDER BY id DESC LIMIT 1")["referencia"]
        self.assertTrue(re.match(r"^\d{14}$", ref))
        self.assertEqual(self.uno("SELECT estado FROM pedidos WHERE folio = ?", (folio,))["estado"], "Pendiente de pago")
        self.agregar("ANZ-J-20")
        folio = self.folio_de(self.pagar(metodo="spei", entrega="domicilio"))
        self.assertIn("CLABE", self.c.get("/pedido/{}/confirmacion".format(folio)).data.decode())

    def test_pago_al_recoger_solo_en_tienda(self):
        self.registrar("nuevo3@prueba.test")
        self.agregar("ANZ-J-20")
        r = self.pagar(metodo="tienda", entrega="domicilio")
        self.assertIn("solo está disponible si recoges en tienda", r.data.decode())

    def test_no_se_vende_mas_de_lo_que_hay(self):
        p = self.producto("ACC-HIE-25")            # 1 pieza
        r = self.agregar("ACC-HIE-25", p["existencias"] + 1)
        self.assertEqual(r.status_code, 409)

    def test_carrito_se_conserva_al_iniciar_sesion(self):
        self.agregar("ANZ-J-20", 3)
        self.login(CLIENTE)
        self.assertIn('id="contador-carrito" class="contador ">3<', self.c.get("/carrito").data.decode())


class Administracion(Base):
    def test_estado_linea_de_tiempo_y_cancelacion(self):
        self.login(CLIENTE)
        antes = self.producto("ANZ-ABE-6")["existencias"]
        self.agregar("ANZ-ABE-6", 4)
        folio = self.folio_de(self.pagar(metodo="oxxo", entrega="domicilio"))
        self.assertEqual(self.producto("ANZ-ABE-6")["existencias"], antes - 4)

        admin = self.app.test_client()
        self.login(ADMIN, admin)
        admin.post("/admin/pedidos/{}/estado".format(folio), data={"estado": "Pagado"})
        html = self.c.get("/cuenta/pedidos/" + folio).data.decode()
        self.assertIn("por la tienda", html)                    # la línea de tiempo muestra el cambio
        self.assertEqual(self.uno("SELECT estado FROM pedidos WHERE folio = ?", (folio,))["estado"], "Pagado")
        # Enviado exige guía en envíos a domicilio
        admin.post("/admin/pedidos/{}/estado".format(folio), data={"estado": "En preparación"})
        r = admin.post("/admin/pedidos/{}/estado".format(folio), data={"estado": "Enviado"}, follow_redirects=True)
        self.assertIn("número de guía", r.data.decode())
        admin.post("/admin/pedidos/{}/estado".format(folio), data={"estado": "Enviado", "guia": "GUIA-1"})
        # cancelar devuelve el inventario
        admin.post("/admin/pedidos/{}/estado".format(folio), data={"estado": "Cancelado"})
        self.assertEqual(self.producto("ANZ-ABE-6")["existencias"], antes)
        self.assertIsNotNone(self.uno("SELECT 1 FROM movimientos_inventario WHERE tipo = 'devolucion' AND motivo LIKE ?",
                                      ("%" + folio,)))
        n = self.uno("SELECT COUNT(*) FROM historial_pedido h JOIN pedidos p ON p.id = h.pedido_id WHERE p.folio = ?",
                     (folio,))[0]
        self.assertEqual(n, 5)

    def test_dashboard_alertas(self):
        self.login(ADMIN)
        html = self.c.get("/admin").data.decode()
        self.assertIn("Alerta de existencias bajas", html)
        self.assertIn("Anzuelo Octopus 6/0", html)

    def test_control_de_acceso(self):
        self.login(CLIENTE)
        self.assertEqual(self.c.get("/admin").status_code, 403)
        self.assertEqual(self.c.get("/admin/productos").status_code, 403)
        ajeno = self.uno("""SELECT folio FROM pedidos p JOIN usuarios u ON u.id = p.usuario_id
                            WHERE u.email <> ? LIMIT 1""", (CLIENTE[0],))["folio"]
        self.assertEqual(self.c.get("/cuenta/pedidos/" + ajeno).status_code, 404)
        self.assertEqual(self.c.get("/pedido/{}/confirmacion".format(ajeno)).status_code, 404)


class Csrf(Base):
    csrf = True

    def test_formulario_sin_token_se_rechaza(self):
        r = self.c.post("/cuenta/login", data={"email": CLIENTE[0], "password": CLIENTE[1]})
        self.assertEqual(r.status_code, 400)
        p = self.producto("ANZ-J-20")
        r = self.c.post("/carrito/agregar", data={"producto_id": p["id"], "cantidad": 1})
        self.assertEqual(r.status_code, 400)

    def test_con_token_si_funciona(self):
        html = self.c.get("/cuenta/login").data.decode()
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        r = self.c.post("/cuenta/login", data={"email": CLIENTE[0], "password": CLIENTE[1], "csrf_token": token})
        self.assertEqual(r.status_code, 302)


class Seguridad(Base):
    def test_cabeceras(self):
        r = self.c.get("/")
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r.headers["Referrer-Policy"], "same-origin")
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        cookie = r.headers.get("Set-Cookie", "")
        if cookie:
            self.assertIn("HttpOnly", cookie)
            self.assertIn("SameSite=Lax", cookie)

    def test_sin_recursos_externos(self):
        caña = self.producto("CAN-SPN-21")
        for url in ("/", "/laboratorio", "/catalogo", "/temporadas", "/carrito", "/creditos",
                    "/producto/" + caña["slug"]):
            html = self.c.get(url).data.decode()
            # nada que el navegador descargue de otro sitio (los enlaces <a> de créditos sí se permiten)
            self.assertNotRegex(html, r'src="(https?:)?//', url)
            self.assertNotRegex(html, r'<link[^>]+href="(https?:)?//', url)
            self.assertNotIn(' style="', html, url)        # la CSP bloquea estilos en línea

    def test_bloqueo_por_fuerza_bruta(self):
        for _ in range(5):
            self.c.post("/cuenta/login", data={"email": "maria@anzuelopacifico.test", "password": "mala"})
        r = self.c.post("/cuenta/login", data={"email": "maria@anzuelopacifico.test", "password": "Cliente2026!"})
        self.assertIn("Demasiados intentos", r.data.decode())

    def test_contrasena_debil(self):
        r = self.c.post("/cuenta/registro", data={"nombre": "X Y", "email": "debil@prueba.test",
                                                  "password": "abcdefgh", "password2": "abcdefgh"})
        self.assertIn("letras y números", r.data.decode())
        h = self.uno("SELECT password_hash FROM usuarios WHERE email = ?", (CLIENTE[0],))[0]
        self.assertTrue(h.startswith("pbkdf2:sha256"))


class ValorAgregado(Base):
    def test_kit_descuento_y_alternativa(self):
        r = self.c.get("/api/kits/pargo-lunarejo").get_json()
        plomada = [p for p in r["piezas"] if p["rol"] == "plomada"][0]
        self.assertIsNotNone(plomada["sustituye_a"])            # PLO-OLI-1 agotada → PLO-OLI-2
        self.assertEqual(plomada["producto"]["id"], self.producto("PLO-OLI-2")["id"])
        ids = [p["producto"]["id"] for p in r["piezas"] if p["disponible"]]
        res = self.c.post("/carrito/agregar-kit", json={"pez": "pargo-lunarejo", "productos": ids},
                          headers={"X-Requested-With": "fetch"}).get_json()
        self.assertTrue(res["ok"])
        html = self.c.get("/carrito").data.decode()
        self.assertIn("Descuento por equipo", html)
        # intentar colar un producto que no es del kit: se ignora
        intruso = self.producto("CAR-TAM-30")["id"]
        self.c.post("/carrito/agregar-kit", json={"pez": "pargo-lunarejo", "productos": [intruso]},
                    headers={"X-Requested-With": "fetch"})
        self.assertNotIn("Carrete de tambor", self.c.get("/carrito").data.decode())
        # quitar piezas hasta dejar 1 → sin descuento
        kit_id = self.uno("SELECT k.id FROM kits_pez k JOIN peces p ON p.id = k.pez_id WHERE p.slug = 'pargo-lunarejo'")[0]
        for pid in ids[1:]:
            self.c.post("/carrito/quitar", data={"producto_id": pid, "kit_id": kit_id})
        html = self.c.get("/carrito").data.decode()
        self.assertNotIn("Descuento por equipo", html)
        self.assertIn("al menos 2 piezas", html)

    def test_kit_desde_temporadas_y_laboratorio(self):
        html = self.c.get("/temporadas").data.decode()
        self.assertIn("mes-actual", html)
        self.assertIn('data-kit="', html)
        self.assertIn("Por pez", self.c.get("/laboratorio").data.decode())
        ranking = self.c.get("/api/peces/robalo/anzuelos").get_json()
        niveles = [a["nivel"] for a in ranking]
        self.assertEqual(niveles, sorted(niveles, reverse=True))
        self.assertEqual(ranking[0]["nivel"], 3)

    def test_api_laboratorio(self):
        p = self.producto("ANZ-CIR-40")
        peces = self.c.get("/api/anzuelos/{}/peces".format(p["id"])).get_json()
        self.assertEqual(len(peces), 4)
        for pz in peces:
            self.assertEqual(len(pz["frames"]), 4)
            self.assertTrue(pz["frame_interesado"].endswith("interesado.svg"))
            for campo in ("id", "nombre", "cientifico", "nivel", "motivo", "ancho"):
                self.assertIn(campo, pz)

    def test_cupones(self):
        self.registrar("cupones@prueba.test")
        self.agregar("CAN-SPN-21")                                   # $650
        r = self.c.post("/carrito/cupon", data={"codigo": "TEMPORADADORADO"}, follow_redirects=True).data.decode()
        if not ("-06-01" <= __import__("datetime").date.today().strftime("-%m-%d") <= "-11-30"):
            self.assertIn("venció", r)
        r = self.c.post("/carrito/cupon", data={"codigo": "ENVIOGRATIS"}, follow_redirects=True).data.decode()
        self.assertIn("aplicado", r)
        self.c.post("/carrito/cupon/quitar")
        self.c.post("/carrito/cupon", data={"codigo": "primerapesca"}, follow_redirects=True)
        html = self.c.get("/carrito").data.decode()
        self.assertIn("Cupón <strong>PRIMERAPESCA</strong>", html)
        # IVA después del descuento: (650 − 97.50) × 0.16 = 88.40
        self.assertIn("$88.40", html)
        folio = self.folio_de(self.pagar())
        total = self.uno("SELECT total, descuento_cupon, iva FROM pedidos WHERE folio = ?", (folio,))
        self.assertAlmostEqual(total["descuento_cupon"], 97.5)
        self.assertAlmostEqual(total["iva"], 88.4)
        # segunda compra: se rechaza
        self.agregar("CAN-SPN-21")
        r = self.c.post("/carrito/cupon", data={"codigo": "PRIMERAPESCA"}, follow_redirects=True).data.decode()
        self.assertIn("Ya usaste el cupón PRIMERAPESCA", r)
        # compra mínima
        self.c.post("/carrito/quitar", data={"producto_id": self.producto("CAN-SPN-21")["id"]})
        self.agregar("ANZ-ABE-6")
        r = self.c.post("/carrito/cupon", data={"codigo": "ENVIOGRATIS"}, follow_redirects=True).data.decode()
        self.assertIn("compra mínima", r)
        # cancelar libera el uso
        admin = self.app.test_client()
        self.login(ADMIN, admin)
        admin.post("/admin/pedidos/{}/estado".format(folio), data={"estado": "Cancelado"})
        self.assertIsNone(self.uno("SELECT 1 FROM cupon_uso cu JOIN pedidos p ON p.id = cu.pedido_id WHERE p.folio = ?",
                                   (folio,)))
        self.c.post("/carrito/quitar", data={"producto_id": self.producto("ANZ-ABE-6")["id"]})
        self.agregar("CAN-SPN-21")
        r = self.c.post("/carrito/cupon", data={"codigo": "PRIMERAPESCA"}, follow_redirects=True).data.decode()
        self.assertIn("aplicado", r)

    def test_avisame_y_notificacion(self):
        self.registrar("espera@prueba.test")
        r = self.c.post("/producto/chaleco-salvavidas-para-adulto/avisame", follow_redirects=True).data.decode()
        self.assertIn("Te avisaremos", r)
        admin = self.app.test_client()
        self.login(ADMIN, admin)
        pid = self.producto("ACC-CHA-ADU")["id"]
        r = admin.post("/admin/inventario/{}/movimiento".format(pid), data={"tipo": "entrada", "cantidad": 5},
                       follow_redirects=True).data.decode()
        self.assertIn("Se notificó a", r)
        html = self.c.get("/cuenta/notificaciones").data.decode()
        self.assertIn("¡Ya llegó Chaleco salvavidas para adulto!", html)
        self.assertRegex(self.c.get("/").data.decode(), r'class="contador ">1<')

    def test_insignia_en_temporada(self):
        # el huachinango tiene temporada alta nov–mar y media el resto del año (excepto... ver seed)
        p = self.producto("ANZ-CIR-40")
        html = self.c.get("/producto/" + p["slug"]).data.decode()
        hay = self.uno("""SELECT COUNT(*) FROM anzuelo_pez ap JOIN temporadas t ON t.pez_id = ap.pez_id
                          WHERE ap.producto_id = ? AND t.mes = CAST(strftime('%m', 'now', 'localtime') AS INTEGER)
                          AND t.intensidad >= 2""", (p["id"],))[0]
        self.assertEqual("En temporada" in html, bool(hay))



class RegistroSencillo(Base):
    def test_registro_corto_desde_el_pago(self):
        self.agregar("ANZ-J-20", 1)
        r = self.c.get("/checkout")
        self.assertEqual(r.status_code, 302)                       # sin cuenta, va a iniciar sesión
        login = self.c.get(r.headers["Location"]).data.decode()
        self.assertIn("Crea tu cuenta", login)                      # el registro está ahí mismo
        self.assertIn("data-llenar-registro", login)
        r = self.c.post("/cuenta/registro?next=/checkout",
                        data={"nombre": "Ana Beltrán", "email": "ana1234@prueba.test", "password": "Pesca1234"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/checkout"))
        self.assertEqual(self.c.get("/checkout").status_code, 200)   # sigue al pago con su carrito
        self.assertIn("Anzuelo tipo J", self.c.get("/carrito").data.decode())
        u = self.uno("SELECT * FROM usuarios WHERE email = ?", ("ana1234@prueba.test",))
        self.assertEqual(u["rol"], "cliente")
        self.assertNotEqual(u["password_hash"], "Pesca1234")
        # las reglas de seguridad siguen aplicando al formulario corto
        otro = self.app.test_client()
        r = otro.post("/cuenta/registro", data={"nombre": "X Y", "email": "malo@prueba.test", "password": "corta"})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(self.uno("SELECT 1 FROM usuarios WHERE email = ?", ("malo@prueba.test",)))


# PNG de 1×1 píxel válido
PNG_MINIMO = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
              b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00"
              b"\x00\x00\x00IEND\xaeB`\x82")


class Galeria(Base):
    def test_galeria_de_fotos_y_creditos(self):
        caña = self.producto("CAN-SPN-21")
        self.assertTrue(caña["imagen"].startswith("img/fotos/"), caña["imagen"])
        html = self.c.get("/producto/" + caña["slug"]).data.decode()
        self.assertGreaterEqual(html.count('class="miniatura"'), 2)       # varias fotos de la caña
        self.assertIn("data-galeria-principal", html)
        self.assertIn("Foto:", html)                                       # crédito visible
        creditos = self.c.get("/creditos").data.decode()
        self.assertIn(caña["nombre"], creditos)
        self.assertIn("commons.wikimedia.org", creditos)
        for (ruta,) in self.db().execute("SELECT ruta FROM producto_imagenes"):
            self.assertTrue(os.path.isfile(os.path.join(RAIZ, "static", ruta)), ruta)

    def test_admin_agrega_principal_y_quita_fotos(self):
        p = self.producto("ACC-PIN-18")
        self.login(ADMIN)
        url = "/admin/productos/{}/imagenes".format(p["id"])
        r = self.c.post(url, data={"archivo": (io.BytesIO(b"<svg onload=alert(1)>"), "x.svg"), "alt": "malo"},
                        content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        antes = self.uno("SELECT COUNT(*) FROM producto_imagenes WHERE producto_id = ?", (p["id"],))[0]
        r = self.c.post(url, data={"archivo": (io.BytesIO(PNG_MINIMO), "pinzas.png"), "alt": "Pinzas abiertas"},
                        content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        nueva = self.uno("SELECT * FROM producto_imagenes WHERE producto_id = ? ORDER BY id DESC LIMIT 1", (p["id"],))
        self.assertEqual(nueva["alt"], "Pinzas abiertas")
        # +1 la foto nueva; si el producto no tenía galería, también entra su imagen principal
        self.assertEqual(self.uno("SELECT COUNT(*) FROM producto_imagenes WHERE producto_id = ?", (p["id"],))[0],
                         antes + (1 if antes else 2))
        self.c.post("/admin/productos/{}/imagenes/{}/principal".format(p["id"], nueva["id"]))
        self.assertEqual(self.producto("ACC-PIN-18")["imagen"], nueva["ruta"])
        self.c.post("/admin/productos/{}/imagenes/{}/quitar".format(p["id"], nueva["id"]))
        self.assertIsNone(self.uno("SELECT 1 FROM producto_imagenes WHERE id = ?", (nueva["id"],)))
        self.assertNotEqual(self.producto("ACC-PIN-18")["imagen"], nueva["ruta"])   # pasó a otra foto
        os.remove(os.path.join(RAIZ, "static", nueva["ruta"]))
        # un cliente no puede tocar la galería
        cliente = self.app.test_client()
        self.login(CLIENTE, cliente)
        r = cliente.post(url, data={"archivo": (io.BytesIO(PNG_MINIMO), "a.png")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main(verbosity=2)
