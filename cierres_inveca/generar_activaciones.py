"""Reporte de Activaciones INVECA.

Sin argumentos, genera SIEMPRE el del MES ANTERIOR al actual:
si hoy es agosto 2026, produce "Activaciones Julio 2026.xlsx".

    .\\.venv\\Scripts\\python.exe generar_activaciones.py
    .\\.venv\\Scripts\\python.exe generar_activaciones.py --periodo 2026-06

Recordatorio: hay que estar en la red de la empresa (sin VPN).
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.periodo import etiqueta_periodo, periodo_anterior
from src.reportes import activaciones

RAIZ = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera el reporte de Activaciones.")
    parser.add_argument(
        "--periodo",
        default=None,
        help="Periodo AAAA-MM. Si no se indica, usa el mes anterior al actual.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    log = logging.getLogger(__name__)

    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    periodo = args.periodo or periodo_anterior()
    etiqueta = etiqueta_periodo(periodo)

    if args.periodo is None:
        log.info("Sin --periodo: se toma el mes anterior -> %s (%s)", periodo, etiqueta)

    destino = RAIZ / config["carpeta_salidas"] / periodo / f"Activaciones {etiqueta}.xlsx"
    activaciones.generar(periodo, config["activaciones_desde"], destino)

    print()
    print(f"  Activaciones {etiqueta}")
    print(f"  {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
