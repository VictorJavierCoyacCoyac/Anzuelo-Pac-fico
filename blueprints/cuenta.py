"""Registro, inicio de sesión, mis pedidos y notificaciones."""
import re

from flask import (Blueprint, flash, g, redirect, render_template, request, session,
                   url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from blueprints.carrito import datos_pedido, pedido_del_usuario
from db import ahora, consulta, ejecutar
from seguridad import destino_seguro, limitador, login_required

bp = Blueprint("cuenta", __name__, url_prefix="/cuenta")

METODO_HASH = "pbkdf2:sha256:600000"
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password):
    return generate_password_hash(password, method=METODO_HASH)


def password_valido(password):
    return (len(password) >= 8 and re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", password)
            and re.search(r"\d", password))


def _iniciar_sesion(usuario):
    carrito = session.get("carrito")          # el carrito se conserva al iniciar sesión
    session.clear()
    session["uid"] = usuario["id"]
    if carrito:
        session["carrito"] = carrito
    session.permanent = True


@bp.route("/registro", methods=["GET", "POST"])
def registro():
    if g.usuario:
        return redirect(url_for("tienda.inicio"))
    errores, f = [], request.form
    if request.method == "POST":
        nombre = (f.get("nombre") or "").strip()
        email = (f.get("email") or "").strip().lower()
        telefono = (f.get("telefono") or "").strip()
        password = f.get("password") or ""
        if len(nombre) < 2:
            errores.append("Escribe tu nombre.")
        if not RE_EMAIL.match(email):
            errores.append("Escribe un correo válido.")
        if telefono and not re.match(r"^[\d\s+()-]{10,20}$", telefono):
            errores.append("El teléfono debe tener al menos 10 dígitos.")
        if not password_valido(password):
            errores.append("La contraseña debe tener al menos 8 caracteres, con letras y números.")
        if "password2" in f and password != f.get("password2"):    # el formulario corto no la pide
            errores.append("Las contraseñas no coinciden.")
        if not errores and consulta("SELECT 1 FROM usuarios WHERE email = ?", (email,), uno=True):
            errores.append("Ya existe una cuenta con ese correo. ¿Quieres iniciar sesión?")
        if not errores:
            cur = ejecutar("""INSERT INTO usuarios (nombre, email, password_hash, telefono, rol, creado_en)
                              VALUES (?, ?, ?, ?, 'cliente', ?)""",
                           (nombre, email, hash_password(password), telefono or None, ahora()))
            _iniciar_sesion({"id": cur.lastrowid})
            flash("¡Bienvenido a Anzuelo Pacífico, {}! Usa el cupón PRIMERAPESCA en tu primera compra.".format(
                nombre.split()[0]), "ok")
            return redirect(destino_seguro(request.args.get("next")) or url_for("tienda.inicio"))
    return render_template("cuenta/registro.html", errores=errores, form=f)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario:
        return redirect(url_for("tienda.inicio"))
    error, f = None, request.form
    if request.method == "POST":
        email = (f.get("email") or "").strip().lower()
        password = f.get("password") or ""
        claves = ("ip:" + (request.remote_addr or "?"), "email:" + email)
        espera = limitador.segundos_bloqueo(*claves)
        if espera:
            error = ("Demasiados intentos fallidos. Por seguridad, espera {} minuto(s) "
                     "antes de volver a intentar.").format((espera + 59) // 60)
        else:
            u = consulta("SELECT * FROM usuarios WHERE email = ?", (email,), uno=True)
            if u and check_password_hash(u["password_hash"], password):
                limitador.exito(*claves)
                _iniciar_sesion(u)
                flash("Hola de nuevo, {}.".format(u["nombre"].split()[0]), "ok")
                destino = destino_seguro(request.args.get("next"))
                if not destino and u["rol"] == "admin":
                    destino = url_for("admin.dashboard")
                return redirect(destino or url_for("tienda.inicio"))
            limitador.fallo(*claves)
            error = "Correo o contraseña incorrectos."
    return render_template("cuenta/login.html", error=error, form=f)


@bp.route("/logout", methods=["GET", "POST"])
def logout():
    if request.method == "POST":
        session.clear()
        flash("Cerraste tu sesión.", "info")
        return redirect(url_for("tienda.inicio"))
    # Un GET no cierra la sesión (evita cierres forzados con un enlace); muestra el botón.
    return render_template("cuenta/logout.html")


@bp.route("/pedidos")
@login_required
def pedidos():
    lista = consulta("""SELECT p.*, pg.metodo FROM pedidos p
                        LEFT JOIN pagos pg ON pg.pedido_id = p.id
                        WHERE p.usuario_id = ? ORDER BY p.creado_en DESC, p.id DESC""",
                     (g.usuario["id"],))
    return render_template("cuenta/pedidos.html", pedidos=lista)


@bp.route("/pedidos/<folio>")
@login_required
def pedido(folio):
    p = pedido_del_usuario(folio)
    if p["usuario_id"] != g.usuario["id"]:
        return redirect(url_for("admin.pedido", folio=folio))
    return render_template("cuenta/pedido.html", p=p, **datos_pedido(p))


@bp.route("/notificaciones", methods=["GET", "POST"])
@login_required
def notificaciones():
    uid = g.usuario["id"]
    if request.method == "POST":
        nid = request.form.get("id")
        if nid:
            ejecutar("UPDATE notificaciones SET leida = 1 WHERE id = ? AND usuario_id = ?", (nid, uid))
            destino = consulta("SELECT enlace FROM notificaciones WHERE id = ? AND usuario_id = ?",
                               (nid, uid), uno=True)
            if request.form.get("abrir") and destino and destino["enlace"]:
                return redirect(destino_seguro(destino["enlace"]) or url_for("cuenta.notificaciones"))
        else:
            ejecutar("UPDATE notificaciones SET leida = 1 WHERE usuario_id = ?", (uid,))
            flash("Marcaste todas las notificaciones como leídas.", "ok")
        return redirect(url_for("cuenta.notificaciones"))
    lista = consulta("SELECT * FROM notificaciones WHERE usuario_id = ? ORDER BY creado_en DESC, id DESC",
                     (uid,))
    avisos = consulta("""SELECT a.*, pr.nombre, pr.slug, pr.existencias FROM avisos_reabasto a
                         JOIN productos pr ON pr.id = a.producto_id
                         WHERE a.usuario_id = ? AND a.cancelado = 0 AND a.notificado_en IS NULL
                         ORDER BY a.creado_en DESC""", (uid,))
    return render_template("cuenta/notificaciones.html", notificaciones=lista, avisos=avisos)

