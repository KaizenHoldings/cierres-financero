"""Inspeccion de las tablas eva / eva1 de EMP009_A (solo lectura).

Sirve para resolver dos dudas antes de escribir el reporte "Clientes Ventas 0":
que columnas existen (en particular si hay una llamada "eva" ademas de "EVA"),
y en que formato se guarda el campo "mes".

    .\\.venv\\Scripts\\python.exe explorar_eva.py

No modifica nada: solo hace SELECT sobre INFORMATION_SCHEMA y un conteo.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.db import ejecutar_query


def mostrar(titulo: str, columnas, filas) -> None:
    print()
    print("=" * 70)
    print(titulo)
    print("=" * 70)
    print(" | ".join(str(c) for c in columnas))
    print("-" * 70)
    for f in filas:
        print(" | ".join("" if v is None else str(v) for v in f))
    print(f"({len(filas)} filas)")


def main() -> int:
    cols, filas = ejecutar_query("explorar_eva.sql")
    mostrar("COLUMNAS DE eva Y eva1", cols, filas)

    cols, filas = ejecutar_query("explorar_eva_mes.sql")
    mostrar("VALORES DEL CAMPO mes EN eva", cols, filas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
