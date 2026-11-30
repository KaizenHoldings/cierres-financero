"""Genera la tabla Consolidado de un periodo y la guarda para revisarla.

Uso:
    .\\.venv\\Scripts\\python.exe generar_consolidado.py                 (mes anterior)
    .\\.venv\\Scripts\\python.exe generar_consolidado.py --periodo 2026-04
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.consolidado import construir_consolidado
from src.periodo import periodo_anterior

RAIZ = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera el Consolidado de un periodo.")
    parser.add_argument(
        "--periodo",
        default=None,
        help="Periodo AAAA-MM. Por defecto, el mes anterior al actual.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)-8s %(message)s",
    )

    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    periodo = args.periodo or periodo_anterior()

    df = construir_consolidado(periodo, config["ruta_master_producto"])

    salida = RAIZ / config["carpeta_salidas"] / periodo
    salida.mkdir(parents=True, exist_ok=True)
    destino = salida / f"consolidado_{periodo}.xlsx"
    df.to_excel(destino, index=False)

    print()
    print(f"Consolidado {periodo}: {len(df):,} filas x {len(df.columns)} columnas")
    print(f"Guardado en: {destino}")
    print()
    print("Filas por TIPO_DOC:")
    print(df["TIPO_DOC"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
