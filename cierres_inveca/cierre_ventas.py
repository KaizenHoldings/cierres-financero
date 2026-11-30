"""Cierre de Ventas INVECA.

Sin argumentos, genera SIEMPRE el cierre del MES ANTERIOR al actual:
si hoy es agosto 2026, produce "Ventas Julio 2026.xlsx".

    .\\.venv\\Scripts\\python.exe cierre_ventas.py
    .\\.venv\\Scripts\\python.exe cierre_ventas.py --periodo 2026-04   (para rehacer un mes)

Recordatorio: hay que estar en la red de la empresa (sin VPN) para que
responda el servidor 192.168.1.254.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.consolidado import construir_consolidado
from src.excel import escribir_tabla
from src.periodo import etiqueta_periodo, nombre_mes, periodo_anterior

RAIZ = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera el cierre de ventas de INVECA.")
    parser.add_argument(
        "--periodo",
        default=None,
        help="Periodo AAAA-MM. Si no se indica, usa el mes anterior al actual.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")

    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    periodo = args.periodo or periodo_anterior()
    #periodo = '2026-11'
    etiqueta = etiqueta_periodo(periodo)

    if args.periodo is None:
        log = logging.getLogger(__name__)
        log.info("Sin --periodo: se toma el mes anterior -> %s (%s)", periodo, etiqueta)

    df = construir_consolidado(periodo, config["ruta_master_producto"])

    destino = RAIZ / config["carpeta_salidas"] / periodo / f"Ventas {etiqueta}.xlsx"
    escribir_tabla(df, destino, nombre_tabla=f"Ventas{nombre_mes(periodo)}")

    print()
    print(f"  Cierre de ventas {etiqueta}")
    print(f"  {len(df):,} filas x {len(df.columns)} columnas")
    print(f"  {destino}")
    print()
    print("  Filas por TIPO_DOC:")
    for tipo, n in df["TIPO_DOC"].value_counts().items():
        print(f"    {tipo:6s} {n:>7,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
