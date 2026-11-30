"""Smoke test: confirma que la conexion funciona y que es realmente
solo-lectura (un INSERT de prueba debe ser rechazado antes de llegar a la BD)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.db import ConsultaNoPermitida, ejecutar_query, _validar_solo_lectura


def main():
    print("1) Probando que se bloquea una escritura...")
    try:
        _validar_solo_lectura("INSERT INTO algo VALUES (1)")
        print("   FALLO: no se bloqueo. Revisar db.py")
    except ConsultaNoPermitida:
        print("   OK: la escritura fue rechazada antes de tocar la BD.")

    print("2) Probando conexion real de solo lectura contra la BD...")
    columnas, filas = ejecutar_query("prueba_conexion.sql")
    print("   Columnas:", columnas)
    for fila in filas:
        print("  ", tuple(fila))
    print("   OK: conexion y consulta exitosas.")


if __name__ == "__main__":
    main()
