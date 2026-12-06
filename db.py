"""Conexión a SQLite y utilidades.

Las conexiones se abren en modo autocommit (isolation_level=None): cada
sentencia suelta se guarda sola, y las operaciones de varios pasos se envuelven
en `transaccion()`, que usa BEGIN IMMEDIATE para bloquear la escritura desde el
inicio (evita que dos compras simultáneas vendan la misma pieza).
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from flask import current_app, g

RUTA_SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


def conectar(ruta):
    con = sqlite3.connect(ruta, isolation_level=None, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def get_db():
    if "db" not in g:
        g.db = conectar(current_app.config["DATABASE"])
    return g.db


def close_db(_error=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


@contextmanager
def transaccion(con=None):
    con = con if con is not None else get_db()
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    else:
        con.execute("COMMIT")


def consulta(sql, params=(), uno=False):
    cur = get_db().execute(sql, params)
    return cur.fetchone() if uno else cur.fetchall()


def ejecutar(sql, params=()):
    return get_db().execute(sql, params)


def init_db(con):
    with open(RUTA_SCHEMA, encoding="utf-8") as fh:
        con.executescript(fh.read())
    con.execute("PRAGMA foreign_keys = ON")


# Cambios de esquema posteriores a la primera versión. Se aplican al arrancar sobre una
# base que ya existe, para no obligar a borrarla (se perderían los pedidos de prueba).
MIGRACIONES = """
CREATE TABLE IF NOT EXISTS producto_imagenes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    ruta        TEXT NOT NULL,
    orden       INTEGER NOT NULL DEFAULT 0,
    alt         TEXT,
    autor       TEXT,
    licencia    TEXT,
    fuente_url  TEXT,
    UNIQUE (producto_id, ruta)
);
CREATE INDEX IF NOT EXISTS idx_producto_imagenes ON producto_imagenes(producto_id, orden);
"""


def migrar(ruta):
    """Pone al día una base existente: tablas nuevas y fotos de productos que falten."""
    if not os.path.isfile(ruta):
        return
    con = conectar(ruta)
    try:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'productos'").fetchone():
            return                                   # base vacía: la llena seed.py
        con.executescript(MIGRACIONES)
        from seed import sincronizar_fotos           # import tardío: seed importa este módulo
        with transaccion(con):
            sincronizar_fotos(con)
    finally:
        con.close()


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_app(app):
    app.teardown_appcontext(close_db)
    migrar(app.config["DATABASE"])
