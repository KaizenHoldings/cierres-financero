r"""Reporte consolidado para el Gerente General.

Sin argumentos genera desde enero 2023 hasta el MES ANTERIOR al actual.

    .\.venv\Scripts\python.exe generar_gerencia.py
    .\.venv\Scripts\python.exe generar_gerencia.py --periodo 2026-07
    .\.venv\Scripts\python.exe generar_gerencia.py --backtest "C:\ruta\archivo_del_colega.xlsx"

Con --backtest, ademas de generar el archivo compara mes a mes contra el que
paso el colega y reporta las diferencias.

Recordatorio: hay que estar en la red de la empresa (sin VPN).
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.periodo import periodo_anterior, rango_fechas
from src.reportes import gerencia

RAIZ = Path(__file__).resolve().parent
TOLERANCIA = 0.01  # un centavo


def backtest(mensual_mio: pd.DataFrame, ruta_colega: Path) -> bool:
    """Compara mes a mes contra el Resumen_Mensual del archivo del colega."""
    suyo = pd.read_excel(ruta_colega, sheet_name="Resumen_Mensual")
    suyo = suyo[suyo["Año"].notna()].copy()
    mio = mensual_mio[mensual_mio["Año"].notna()].copy()

    for d in (suyo, mio):
        d["Año"] = d["Año"].astype(int)
        d["Mes"] = d["Mes"].astype(int)
        # Un lado viene de Excel (float) y el otro de la base (Decimal);
        # sin homogeneizar, restarlos revienta.
        for m in gerencia.MEDIDAS:
            if m in d.columns:
                d[m] = pd.to_numeric(d[m], errors="coerce")

    j = suyo.merge(mio, on=["Año", "Mes"], suffixes=("_suyo", "_mio"), how="outer")
    print()
    print("=" * 88)
    print("  BACKTESTING contra", ruta_colega.name)
    print("=" * 88)
    print(f"  {'Periodo':9s} {'Cajas dif':>14s} {'NETO_USD dif':>16s} {'Kilos dif':>16s}   estado")
    print("  " + "-" * 84)

    todo_ok = True
    for _, f in j.sort_values(["Año", "Mes"]).iterrows():
        difs = {}
        for m in gerencia.MEDIDAS:
            a, b = f.get(f"{m}_suyo"), f.get(f"{m}_mio")
            difs[m] = (0.0 if pd.isna(a) else a) - (0.0 if pd.isna(b) else b)
        ok = all(abs(v) <= TOLERANCIA for v in difs.values())
        # Los kilos del archivo del colega estan mal calculados; se marca aparte.
        solo_kilos = ok is False and all(
            abs(difs[m]) <= TOLERANCIA for m in ["Numero de Cajas", "NETO_USD"]
        )
        estado = "OK" if ok else ("solo KILOS (esperado)" if solo_kilos else "REVISAR")
        if not ok and not solo_kilos:
            todo_ok = False
        print(
            f"  {int(f['Año'])}-{int(f['Mes']):02d}  "
            f"{difs['Numero de Cajas']:>14,.2f} {difs['NETO_USD']:>16,.2f} "
            f"{difs['Total Kilos']:>16,.2f}   {estado}"
        )
    return todo_ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Reporte para el Gerente General.")
    parser.add_argument("--periodo", default=None,
                        help="Mes final AAAA-MM. Por defecto, el mes anterior.")
    parser.add_argument("--desde", default="2023-01",
                        help="Mes inicial AAAA-MM (por defecto 2023-01).")
    parser.add_argument("--backtest", default=None,
                        help="Ruta al archivo del colega para comparar mes a mes.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    log = logging.getLogger(__name__)

    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    periodo = args.periodo or periodo_anterior()
    inicio, _ = rango_fechas(args.desde)
    _, fin = rango_fechas(periodo)

    if args.periodo is None:
        log.info("Sin --periodo: mes final = mes anterior -> %s", periodo)

    # Nombre fijo: no lleva las fechas exactas, porque este reporte siempre
    # arranca en 2023 y llega hasta el mes anterior al actual.
    nombre = "Inveca. 2023-Actualidad.xlsx"
    destino = RAIZ / config["carpeta_salidas"] / periodo / nombre

    resultado = gerencia.generar(
        inicio, fin, config["ruta_master_producto"], destino,
        excluidos=set(config.get("clientes_excluidos") or []),
    )
    mensual = resultado["mensual"]
    print()
    print(f"  Reporte Gerente General: {inicio} a {periodo}")
    print(f"  {destino}")

    if args.backtest:
        ruta = Path(args.backtest)
        ok = backtest(mensual, ruta)
        print()
        print("  Cajas y NETO_USD cuadran en todos los meses." if ok
              else "  Hay meses con diferencias en cajas o NETO_USD (ver arriba).")
        comparar_costos(resultado["costos"], ruta)
        return 0
    return 0


def comparar_costos(mios: pd.DataFrame | None, ruta_colega: Path) -> None:
    """Contrasta la hoja de costo calculada contra la del archivo del colega."""
    if mios is None or mios.empty:
        print()
        print("  No se calculo la hoja de costo, no hay nada que comparar.")
        return
    try:
        suyos = pd.read_excel(ruta_colega, sheet_name="costo x producto")
    except Exception as exc:
        print()
        print(f"  No se pudo leer 'costo x producto' del archivo del colega: {exc}")
        return

    clave = ["Año", "Mes", "SubGrupo"]
    j = suyos.merge(mios, on=clave, how="outer", suffixes=("_suyo", "_mio"))
    a, b = "Costo total ogando_suyo", "Costo total ogando_mio"
    ambos = j[j[a].notna() & j[b].notna()].copy()
    ambos["dif"] = ambos[b] - ambos[a]
    ambos["dif_pct"] = (ambos["dif"] / ambos[a] * 100).abs()

    print()
    print("=" * 88)
    print("  COSTO POR PRODUCTO: calculado vs el del archivo")
    print("=" * 88)
    print(f"  Filas suyas: {len(suyos)} | mias: {len(mios)} | comparables: {len(ambos)}")
    if ambos.empty:
        print("  No hay combinaciones Anio/Mes/SubGrupo en comun.")
        return
    print(f"  Diferencia absoluta: mediana {ambos['dif'].abs().median():,.2f} USD, "
          f"maxima {ambos['dif'].abs().max():,.2f} USD")
    print(f"  Diferencia relativa: mediana {ambos['dif_pct'].median():,.1f}%, "
          f"dentro de +-10% el {(ambos['dif_pct'] <= 10).mean() * 100:,.0f}% de los casos")
    print()
    print("  Mayores diferencias:")
    peor = ambos.reindex(ambos["dif"].abs().sort_values(ascending=False).index).head(10)
    for _, f in peor.iterrows():
        print(f"    {int(f['Año'])} {str(f['Mes']):<10} {str(f['SubGrupo'])[:28]:28s} "
              f"suyo {f[a]:>8,.2f}  mio {f[b]:>8,.2f}  dif {f['dif']:>8,.2f}")


if __name__ == "__main__":
    raise SystemExit(main())
