r"""Reporte "Top 60 Clientes por Kilos, agrupado por trimestre" (Ventas).

Una pestana por LISTA_PRECIO (se excluyen FARMATODO y OTROS; quedan
CLIENTES ESPECIALES, CUENTAS CLAVES, DISTRIBUIDOR y MAYORISTA).
En cada pestana, los 60 clientes con mas Kilos vendidos en todo el rango,
con Cajas / Kilos / Venta Neta ($) desglosados por trimestre.

Sin argumentos: desde Julio 2025 hasta el mes en curso (o sea, el trimestre
que este corriendo, con datos parciales si no ha cerrado).

    .\.venv\Scripts\python.exe generar_top_clientes_trimestral.py
    .\.venv\Scripts\python.exe generar_top_clientes_trimestral.py --desde 2025-07 --hasta 2026-09
    .\.venv\Scripts\python.exe generar_top_clientes_trimestral.py --top 30

Recordatorio: hay que estar en la red de la empresa (sin VPN) para que
responda el servidor 192.168.1.254.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.excel.libro import FMT_NUM, FMT_USD, Hoja, escribir_libro
from src.reportes import top_clientes_trimestral as reporte
from src.reportes.top_clientes_trimestral import MEDIDAS, nombre_hoja

RAIZ = Path(__file__).resolve().parent


def _formatos_y_anchos(trimestres: list[str]) -> tuple[dict, dict]:
    formatos = {"#": FMT_NUM}
    anchos = {"#": 5, "CO_CLI": 12, "Cliente": 48}
    for etiqueta in trimestres:
        for medida in MEDIDAS:
            col = f"{etiqueta} {medida}"
            formatos[col] = FMT_USD if "Venta Neta" in medida else FMT_NUM
            anchos[col] = 16
    for medida in MEDIDAS:
        col = f"Total {medida}"
        formatos[col] = FMT_USD if "Venta Neta" in medida else FMT_NUM
        anchos[col] = 16
    return formatos, anchos


def main() -> int:
    parser = argparse.ArgumentParser(
        description='Reporte "Top 60 Clientes por Kilos, agrupado por trimestre".'
    )
    parser.add_argument("--desde", default="2025-07", help="Periodo inicial AAAA-MM (por defecto 2025-07).")
    parser.add_argument(
        "--hasta", default=None,
        help="Periodo final AAAA-MM, incluido (por defecto, el mes en curso).",
    )
    parser.add_argument("--top", type=int, default=60, help="Cuantos clientes por pestana (por defecto 60).")
    parser.add_argument("--destino", default=None, help="Ruta del Excel de salida.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    log = logging.getLogger(__name__)

    hoy = date.today()
    hasta = args.hasta or f"{hoy.year}-{hoy.month:02d}"

    resumen = reporte.generar(args.desde, hasta, top_n=args.top)
    tablas = resumen["tablas"]
    trimestres = resumen["trimestres"]

    if not tablas:
        log.error("No se genero ninguna pestana (todas las listas de precio quedaron excluidas o sin datos).")
        return 1

    formatos, anchos = _formatos_y_anchos(trimestres)

    destino = Path(args.destino) if args.destino else (
        RAIZ / "salidas" / "top_clientes"
        / f"Top {args.top} Clientes por Kilos. {resumen['trimestres'][0]} a {resumen['trimestres'][-1]}.xlsx"
    )

    hojas = [
        Hoja(nombre_hoja(lista_precio), tabla, anchos, formatos, congelar="A2", autofiltro=True)
        for lista_precio, tabla in tablas.items()
    ]
    escribir_libro(hojas, destino)

    print()
    print(f"  Top {args.top} Clientes por Kilos, por trimestre")
    print(f"  Rango: {args.desde} a {hasta} ({', '.join(trimestres)})")
    print(f"  {destino}")
    for lista_precio, tabla in tablas.items():
        total_kilos = tabla["Total Kilos"].sum()
        print(f"  {lista_precio:<28} {len(tabla):>4} clientes | {total_kilos:>14,.2f} kg (top {args.top})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
