"""Configuración de Anzuelo Pacífico.

La SECRET_KEY se lee de la variable de entorno o del archivo .env
(run.sh lo crea con una clave aleatoria si no existe).
"""
import os
import secrets
import sys
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _cargar_env(ruta):
    """Lee un .env sencillo (CLAVE=valor) sin depender de python-dotenv."""
    if not os.path.isfile(ruta):
        return
    with open(ruta, encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


_cargar_env(os.path.join(BASE_DIR, ".env"))


def secret_key_temporal():
    print("AVISO: no hay SECRET_KEY en el entorno ni en .env; se usa una temporal "
          "(las sesiones se pierden al reiniciar). Ejecuta run.sh para crearla.",
          file=sys.stderr)
    return secrets.token_hex(32)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DATABASE = os.environ.get("ANZUELO_DB", os.path.join(BASE_DIR, "anzuelo.db"))
    DEBUG = False

    # Sesión: cookie HttpOnly, SameSite=Lax, expira a las 2 h
    SESSION_COOKIE_NAME = "anzuelo_sesion"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("HTTPS") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # CSRF (Flask-WTF): el token dura lo mismo que la sesión
    WTF_CSRF_TIME_LIMIT = 2 * 60 * 60

    # Subida de imágenes del panel
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    CARPETA_SUBIDAS = os.path.join(BASE_DIR, "static", "img", "productos", "subidas")

    # Reglas de negocio
    IVA = 0.16
    COSTO_ENVIO = 99.0
    ENVIO_GRATIS_DESDE = 799.0
    CIUDAD_ENVIO_GRATIS = "Culiacán"
    POR_PAGINA = 12

    # Datos ficticios de la tienda (proyecto académico)
    TIENDA_DIRECCION = "Blvd. de las Gaviotas 123, Col. Los Pinos, Culiacán, Sin. (dirección ficticia)"
    CLABE_FICTICIA = "646180157000000004"
    BANCO_FICTICIO = "Banco Didáctico del Pacífico (ficticio)"

    # Fuerza bruta en el inicio de sesión
    INTENTOS_MAXIMOS = 5
    BLOQUEO_SEGUNDOS = 5 * 60
