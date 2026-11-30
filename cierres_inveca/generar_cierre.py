"""Corre TODOS los reportes del cierre de INVECA de una sola vez.

Sin argumentos, genera SIEMPRE el MES ANTERIOR al actual.

    .\\.venv\\Scripts\\python.exe generar_cierre.py
    .\\.venv\\Scripts\\python.exe generar_cierre.py --periodo 2026-05

Si un reporte falla, los demas se generan igual y al final se resume que salio
y que no, para no tener que descubrirlo reporte por reporte.

Recordatorio: hay que estar en la red de la empresa (sin VPN).
"""

from __future__ import annotations

import argparse
import logging
import sys
import traceback
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.consolidado import construir_consolidado
from src.excel import escribir_tabla
from src.periodo import etiqueta_periodo, nombre_mes, periodo_anterior
from src.reportes import activaciones, clientes_ventas_0, top_10

RAIZ = Path(__file__).resolve().parent
log = logging.getLogger(__name__)


def _ventas(periodo: str, etiqueta: str, config: dict, carpeta: Path) -> Path:
    df = construir_consolidado(periodo, config["ruta_master_producto"])
    return escribir_tabla(
        df,
        carpeta / f"Ventas {etiqueta}.xlsx",
        nombre_tabla=f"Ventas{nombre_mes(periodo)}",
    )


def _activaciones(periodo: str, etiqueta: str, config: dict, carpeta: Path) -> Path:
    return activaciones.generar(
        periodo, config["activaciones_desde"], carpeta / f"Activaciones {etiqueta}.xlsx"
    )


def _clientes_ventas_0(periodo: str, etiqueta: str, config: dict, carpeta: Path) -> Path:
    return clientes_ventas_0.generar(
        periodo, carpeta / f"Clientes Ventas 0. {etiqueta}.xlsx"
    )


def _top_10(periodo: str, etiqueta: str, config: dict, carpeta: Path) -> Path:
    return top_10.generar(periodo, carpeta / f"TOP 10. Activaciones. {etiqueta}.xlsx")


REPORTES = {
    "Ventas": _ventas,
    "Activaciones": _activaciones,
    "Clientes Ventas 0": _clientes_ventas_0,
    "TOP 10": _top_10,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera todos los reportes del cierre.")
    parser.add_argument(
        "--periodo",
        default=None,
        help="Periodo AAAA-MM. Si no se indica, usa el mes anterior al actual.",
    )
    parser.add_argument(
        "--solo",
        default=None,
        help=f"Genera un solo reporte. Opciones: {', '.join(REPORTES)}",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")

    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    periodo = args.periodo or periodo_anterior()
    etiqueta = etiqueta_periodo(periodo)
    carpeta = RAIZ / config["carpeta_salidas"] / periodo

    if args.periodo is None:
        log.info("Sin --periodo: se toma el mes anterior -> %s (%s)", periodo, etiqueta)

    pendientes = REPORTES
    if args.solo:
        if args.solo not in REPORTES:
            parser.error(f"--solo debe ser uno de: {', '.join(REPORTES)}")
        pendientes = {args.solo: REPORTES[args.solo]}

    resultados: list[tuple[str, str, str]] = []
    for nombre, funcion in pendientes.items():
        print()
        log.info("--- %s ---", nombre)
        try:
            destino = funcion(periodo, etiqueta, config, carpeta)
            resultados.append((nombre, "OK", destino.name))
        except Exception as exc:  # se sigue con los demas reportes
            log.error("%s fallo: %s", nombre, exc)
            log.debug(traceback.format_exc())
            resultados.append((nombre, "FALLO", str(exc)[:90]))

    print()
    print("=" * 68)
    print(f"  CIERRE {etiqueta.upper()}")
    print("=" * 68)
    for nombre, estado, detalle in resultados:
        print(f"  [{estado:5s}] {nombre:20s} {detalle}")
    print()
    print(f"  Carpeta: {carpeta}")

    return 0 if all(e == "OK" for _, e, _ in resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
