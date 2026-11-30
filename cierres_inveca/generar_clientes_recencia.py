r"""Reporte "Clientes - Recencia y Actividad".

Una fila por cliente con su LISTA_PRECIO, su CANAL, la fecha de su ultima
factura, la recencia en dias, la venta en USD del anio y si esta activo a 6 y
12 meses.

Sin argumentos usa el MES ANTERIOR al actual como fecha de corte y trae TODOS
los clientes del maestro.

    .\.venv\Scripts\python.exe generar_clientes_recencia.py
    .\.venv\Scripts\python.exe generar_clientes_recencia.py --periodo 2026-08
    .\.venv\Scripts\python.exe generar_clientes_recencia.py --lista-precio "CLIENTES ESPECIALES"
    .\.venv\Scripts\python.exe generar_clientes_recencia.py --validar "C:\ruta\Inveca. 2023-Actualidad.xlsx"

Con --lista-precio se limita a esa lista de precio (los "clientes
tradicionales" son los de "CLIENTES ESPECIALES").

Con --validar compara el total "Venta USD <anio>" contra la hoja Detalle del
reporte de Gerencia, del mismo anio (y de la misma lista de precio, si se
filtro). Deben cuadrar al centavo.

Recordatorio: hay que estar en la red de la empresa (sin VPN) para que
responda el servidor 192.168.1.254.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.periodo import etiqueta_periodo, periodo_anterior
from src.reportes import clientes_recencia

RAIZ = Path(__file__).resolve().parent
TOLERANCIA = 0.01  # un centavo


def _sufijo_archivo(lista_precio: str | None) -> str:
    if not lista_precio:
        return "Todos"
    limpio = re.sub(r"[^A-Za-z0-9 ]", "", lista_precio).strip().title()
    return limpio or "Filtrado"


def validar_contra_gerencia(resumen: dict, ruta_gerencia: Path) -> bool:
    """Compara el total 'Venta USD <anio>' del reporte contra la hoja Detalle
    de 'Inveca. 2023-Actualidad.xlsx', del mismo anio (y de la misma lista de
    precio, si se filtro). Como ambos salen de construir_consolidado_rango()
    sumando el mismo campo NETO_USD, el residuo esperado es 0.00."""
    anio = resumen["anio"]
    lista_precio = resumen.get("lista_precio")
    detalle = pd.read_excel(ruta_gerencia, sheet_name="Detalle")

    del_anio = pd.to_numeric(detalle["Año"], errors="coerce") == anio
    mask = del_anio
    if lista_precio:
        lp = detalle["LISTA_PRECIO"].astype("string").fillna("").str.strip().str.upper()
        mask = mask & (lp == lista_precio.strip().upper())
    total_gerencia = pd.to_numeric(detalle.loc[mask, "NETO_USD"], errors="coerce").sum()

    total_reporte = resumen["total_usd_anio"]
    dif = total_reporte - float(total_gerencia)

    print()
    print("=" * 78)
    print("  VALIDACION: total Venta USD contra", ruta_gerencia.name)
    print("=" * 78)
    print(f"  Anio comparado ................ {anio}")
    print(f"  Lista de precio ............... {lista_precio or '(todas)'}")
    print(f"  Total en este reporte ......... {total_reporte:>18,.2f} USD")
    print(f"  Total en Detalle de Gerencia .. {float(total_gerencia):>18,.2f} USD")
    print(f"  Diferencia .................... {dif:>18,.2f} USD")
    ok = abs(dif) <= TOLERANCIA
    print("  Estado ....................... " + ("OK (cuadra al centavo)" if ok
                                                 else "REVISAR: no cuadra"))
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description='Reporte "Clientes - Recencia y Actividad".')
    parser.add_argument("--periodo", default=None,
                        help="Fecha de corte AAAA-MM. Por defecto, el mes anterior.")
    parser.add_argument("--lista-precio", default=None,
                        help='Filtra a una lista de precio, p.ej. "CLIENTES ESPECIALES".')
    parser.add_argument("--validar", default=None,
                        help="Ruta a 'Inveca. 2023-Actualidad.xlsx' para cuadrar el total USD.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    log = logging.getLogger(__name__)

    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    periodo = args.periodo or periodo_anterior()
    etiqueta = etiqueta_periodo(periodo)

    if args.periodo is None:
        log.info("Sin --periodo: corte = mes anterior -> %s (%s)", periodo, etiqueta)

    destino = (
        RAIZ / config["carpeta_salidas"] / periodo
        / f"Clientes Recencia. {_sufijo_archivo(args.lista_precio)}. {etiqueta}.xlsx"
    )
    resumen = clientes_recencia.generar(
        periodo, destino, config["ruta_master_producto"], lista_precio=args.lista_precio
    )

    print()
    print(f"  Clientes - Recencia y Actividad (corte {resumen['corte']})")
    if resumen.get("lista_precio"):
        print(f"  Lista de precio: {resumen['lista_precio']}")
    print(f"  {destino}")
    print(f"  Clientes ...................... {resumen['clientes']:>8,}")
    print(f"  Con factura desde 2021 ....... {resumen['con_factura_historica']:>8,}")
    print(f"  Activos 6 meses .............. {resumen['activos_6m']:>8,}")
    print(f"  Activos 12 meses ............. {resumen['activos_12m']:>8,}")
    print(f"  {resumen['col_usd']} total ....... {resumen['total_usd_anio']:>14,.2f} USD")

    if args.validar:
        ruta = Path(args.validar)
        if not ruta.exists():
            log.error("No existe el archivo de validacion: %s", ruta)
            return 1
        ok = validar_contra_gerencia(resumen, ruta)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
