r"""Inspeccion (solo lectura) para replicar el reporte del Gerente General.

Busca el origen de las columnas RUTA, ESTADO y Clasificacion, que el
Consolidado actual no trae.

    .\.venv\Scripts\python.exe explorar_gerencia.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.db import ejecutar_query


def mostrar(titulo: str, archivo: str) -> None:
    print()
    print("=" * 72)
    print(titulo)
    print("=" * 72)
    columnas, filas = ejecutar_query(archivo)
    print(" | ".join(str(c) for c in columnas))
    print("-" * 72)
    for f in filas:
        print(" | ".join("" if v is None else str(v) for v in f))
    print(f"({len(filas)} filas)")


def main() -> int:
    mostrar("COLUMNAS DE VENTAS_YE (EMP009_A)", "explorar_ventas_ye.sql")
    mostrar("COLUMNAS DE CLIENTES Y TABLAS DE RUTA/ZONA/ESTADO (EMP014_A)",
            "explorar_cliente_ruta.sql")
    mostrar("COLUMNAS DE KEY_PR (EMP009_A)", "explorar_key_pr.sql")
    mostrar("MUESTRA DE KEY_PR", "explorar_key_pr_muestra.sql")
    mostrar("CODIGOS Y FACTOR_CAJAS DE LOS SUBGRUPOS CON DIFERENCIA DE COSTO",
            "explorar_costo_subgrupo.sql")
    mostrar("CON QUE CODIGO SE PRODUCEN LOS LOTES (2026)",
            "explorar_costo_lotes.sql")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
