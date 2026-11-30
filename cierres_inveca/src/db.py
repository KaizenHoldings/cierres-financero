"""
Unico punto de acceso a la base de datos.

Candados de seguridad (defensa en varias capas, porque el usuario de conexion
es administrador y no existe un login solo-lectura en el servidor):

  1. Cada conexion abre una transaccion explicita y SOLO puede terminar en
     ROLLBACK. Nunca se llama a commit() en este modulo.
  2. Antes de ejecutar, se valida que el texto de la consulta empiece por
     SELECT o WITH y no contenga palabras de escritura/DDL.
  3. Todas las consultas viven en archivos .sql versionados en sql/, no
     como texto suelto en el codigo.
"""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

load_dotenv()

PALABRAS_PROHIBIDAS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|MERGE|EXEC|EXECUTE|"
    r"CREATE|GRANT|REVOKE|DENY|sp_)\b",
    re.IGNORECASE,
)


class ConsultaNoPermitida(Exception):
    pass


def _quitar_comentarios(sql_text: str) -> str:
    """Elimina comentarios /* */ y -- para que la validacion mire solo el
    codigo real. Sin esto, un .sql que empieza con un comentario seria
    rechazado, y una palabra prohibida escrita dentro de un comentario
    bloquearia una consulta que en realidad es inofensiva."""
    sin_bloque = re.sub(r"/\*.*?\*/", " ", sql_text, flags=re.DOTALL)
    sin_linea = re.sub(r"--[^\n]*", " ", sin_bloque)
    return sin_linea


def _validar_solo_lectura(sql_text: str) -> None:
    texto = _quitar_comentarios(sql_text).strip()
    if not re.match(r"^(SELECT|WITH)\b", texto, re.IGNORECASE):
        raise ConsultaNoPermitida(
            "La consulta debe empezar con SELECT o WITH. "
            "Este proyecto no ejecuta escrituras."
        )
    hallazgo = PALABRAS_PROHIBIDAS.search(texto)
    if hallazgo:
        raise ConsultaNoPermitida(
            f"La consulta contiene la palabra prohibida '{hallazgo.group(0)}'."
        )


def _connection_string() -> str:
    driver = os.environ["DB_DRIVER"]
    server = os.environ["DB_SERVER"]
    database = os.environ["DB_DATABASE"]
    username = os.environ["DB_USERNAME"]
    password = os.environ["DB_PASSWORD"]
    return (
        f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};"
        f"UID={username};PWD={password};"
        "Encrypt=no;TrustServerCertificate=yes;"
    )


@contextmanager
def conexion_solo_lectura():
    """Abre una conexion en modo solo-lectura y hace ROLLBACK siempre,
    pase lo que pase, para que ninguna escritura accidental persista."""
    conn = pyodbc.connect(_connection_string(), autocommit=False)
    try:
        cur = conn.cursor()
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED")
        yield conn
    finally:
        conn.rollback()
        conn.close()


def cargar_sql(nombre_archivo: str) -> str:
    """Lee una consulta desde sql/<nombre_archivo> y la valida."""
    ruta = Path(__file__).resolve().parent.parent / "sql" / nombre_archivo
    texto = ruta.read_text(encoding="utf-8")
    _validar_solo_lectura(texto)
    return texto


def ejecutar_query(nombre_archivo: str, parametros: dict | None = None):
    """Ejecuta un archivo .sql de sql/ y devuelve (columnas, filas)."""
    texto = cargar_sql(nombre_archivo)
    with conexion_solo_lectura() as conn:
        cur = conn.cursor()
        if parametros:
            cur.execute(texto, list(parametros.values()))
        else:
            cur.execute(texto)
        columnas = [c[0] for c in cur.description]
        filas = cur.fetchall()
        return columnas, filas
