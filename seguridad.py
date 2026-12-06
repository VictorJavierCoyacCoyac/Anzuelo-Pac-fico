"""Control de acceso y protección contra fuerza bruta."""
import threading
import time
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, g, redirect, request, url_for

from db import consulta


def cargar_usuario(uid):
    if not uid:
        return None
    return consulta("SELECT id, nombre, email, telefono, rol FROM usuarios WHERE id = ?",
                    (uid,), uno=True)


def destino_seguro(destino):
    """Solo permite redirigir a rutas internas (evita redirecciones abiertas)."""
    if not destino:
        return None
    p = urlparse(destino)
    if p.scheme or p.netloc or not destino.startswith("/") or destino.startswith("//") \
            or "\\" in destino:
        return None
    return destino


def login_required(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if g.get("usuario") is None:
            if request.method == "GET":
                destino = request.full_path.rstrip("?")
            else:
                destino = request.referrer and urlparse(request.referrer).path
            if _quiere_json():
                return {"error": "Inicia sesión para continuar.",
                        "login": url_for("cuenta.login")}, 401
            flash("Inicia sesión para continuar.", "info")
            return redirect(url_for("cuenta.login", next=destino_seguro(destino) or None))
        return vista(*args, **kwargs)
    return envoltura


def admin_required(vista):
    @wraps(vista)
    @login_required
    def envoltura(*args, **kwargs):
        if g.usuario["rol"] != "admin":
            abort(403)
        return vista(*args, **kwargs)
    return envoltura


def _quiere_json():
    return (request.headers.get("X-Requested-With") == "fetch"
            or request.accept_mimetypes.best == "application/json")


quiere_json = _quiere_json


class LimitadorIntentos:
    """Bloquea 5 minutos tras 5 intentos fallidos por IP o por correo (en memoria)."""

    def __init__(self):
        self._fallos = {}       # clave -> [conteo, bloqueado_hasta]
        self._lock = threading.Lock()

    def _limites(self):
        cfg = current_app.config
        return cfg["INTENTOS_MAXIMOS"], cfg["BLOQUEO_SEGUNDOS"]

    def segundos_bloqueo(self, *claves):
        ahora = time.time()
        with self._lock:
            restante = 0
            for c in claves:
                dato = self._fallos.get(c)
                if dato and dato[1] > ahora:
                    restante = max(restante, dato[1] - ahora)
            return int(restante) + (1 if restante else 0)

    def fallo(self, *claves):
        maximo, bloqueo = self._limites()
        ahora = time.time()
        with self._lock:
            for c in claves:
                dato = self._fallos.setdefault(c, [0, 0])
                if dato[1] and dato[1] <= ahora:      # el bloqueo anterior ya pasó
                    dato[0], dato[1] = 0, 0
                dato[0] += 1
                if dato[0] >= maximo:
                    dato[1] = ahora + bloqueo
                    dato[0] = 0

    def exito(self, *claves):
        with self._lock:
            for c in claves:
                self._fallos.pop(c, None)


limitador = LimitadorIntentos()
