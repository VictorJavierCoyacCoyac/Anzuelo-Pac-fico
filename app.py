"""Anzuelo Pacífico — punto de entrada.

    python app.py          # escucha en 0.0.0.0:5000
"""
import os
import socket

from flask import Flask, g, render_template, session
from flask_wtf.csrf import CSRFError, CSRFProtect

import db
import servicios
from config import BASE_DIR, Config, secret_key_temporal
from seguridad import cargar_usuario

csrf = CSRFProtect()

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
       "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
       "form-action 'self'; frame-ancestors 'none'")


def create_app(config_extra=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_extra:
        app.config.update(config_extra)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = secret_key_temporal()

    db.init_app(app)
    csrf.init_app(app)

    from blueprints.admin import bp as admin_bp
    from blueprints.carrito import bp as carrito_bp
    from blueprints.cuenta import bp as cuenta_bp
    from blueprints.tienda import bp as tienda_bp
    app.register_blueprint(tienda_bp)
    app.register_blueprint(carrito_bp)
    app.register_blueprint(cuenta_bp)
    app.register_blueprint(admin_bp)

    @app.before_request
    def antes():
        session.permanent = True            # expira según PERMANENT_SESSION_LIFETIME (2 h)
        g.usuario = cargar_usuario(session.get("uid"))
        if session.get("uid") and g.usuario is None:
            session.pop("uid", None)

    @app.after_request
    def cabeceras(resp):
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        return resp

    @app.context_processor
    def globales():
        datos = {
            "carrito_cuenta": servicios.cuenta_articulos(servicios.carrito_sesion()),
            "notif_no_leidas": 0,
            "usuario": g.get("usuario"),
        }
        try:
            datos["categorias_menu"] = db.consulta("SELECT nombre, slug, icono FROM categorias ORDER BY id")
            if g.get("usuario"):
                datos["notif_no_leidas"] = db.consulta(
                    "SELECT COUNT(*) FROM notificaciones WHERE usuario_id = ? AND leida = 0",
                    (g.usuario["id"],), uno=True)[0]
        except Exception:               # p. ej. la página 500 cuando la BD falla
            datos["categorias_menu"] = []
        return datos

    app.jinja_env.filters["dinero"] = servicios.dinero
    app.jinja_env.filters["fecha"] = servicios.fecha_larga
    app.jinja_env.filters["fecha_hora"] = servicios.fecha_hora
    app.jinja_env.globals["insignia"] = servicios.insignia_existencias
    app.jinja_env.globals["MESES"] = servicios.MESES
    app.jinja_env.globals["MESES_CORTOS"] = servicios.MESES_CORTOS
    app.jinja_env.globals["METODOS_PAGO"] = servicios.METODOS_PAGO

    def pagina_error(codigo, titulo, mensaje):
        return render_template("error.html", codigo=codigo, titulo=titulo, mensaje=mensaje), codigo

    @app.errorhandler(403)
    def e403(_e):
        return pagina_error(403, "Acceso restringido", "No tienes permiso para ver esta página.")

    @app.errorhandler(404)
    def e404(_e):
        return pagina_error(404, "No encontramos esta página",
                            "Puede que el enlace esté mal escrito o que el producto ya no exista.")

    @app.errorhandler(405)
    def e405(_e):
        return pagina_error(405, "Acción no permitida", "Esa dirección no acepta este tipo de petición.")

    @app.errorhandler(413)
    def e413(_e):
        return pagina_error(413, "Archivo demasiado grande", "La imagen debe pesar menos de 2 MB.")

    @app.errorhandler(CSRFError)
    def ecsrf(_e):
        return pagina_error(400, "El formulario caducó o no es válido",
                            "Por seguridad rechazamos el envío (falta o no coincide el token CSRF). "
                            "Recarga la página e inténtalo de nuevo.")

    @app.errorhandler(500)
    def e500(_e):
        return pagina_error(500, "Algo salió mal", "Ocurrió un error inesperado. Inténtalo de nuevo en un momento.")

    return app


def ip_local():
    """IP de la laptop en la red local (no envía paquetes: UDP solo elige la ruta)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    app = create_app()
    puerto = int(os.environ.get("PORT", "5000"))
    ssl = None
    esquema = "http"
    cert = os.path.join(BASE_DIR, "certs", "cert.pem")
    llave = os.path.join(BASE_DIR, "certs", "key.pem")
    if os.environ.get("HTTPS") == "1" and os.path.isfile(cert) and os.path.isfile(llave):
        ssl, esquema = (cert, llave), "https"
    print("\n  Anzuelo Pacífico está corriendo")
    print("  Local:      {}://localhost:{}".format(esquema, puerto))
    print("  En tu red:  {}://{}:{}".format(esquema, ip_local(), puerto))
    print("  (Ctrl+C para detener)\n")
    app.run(host="0.0.0.0", port=puerto, debug=False, threaded=True, ssl_context=ssl,
            load_dotenv=False)
