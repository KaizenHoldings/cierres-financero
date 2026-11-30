r"""Extraccion para el analisis Costo-Volumen-Utilidad (Comite de Precios).

Trae las ventas de julio 2025 a agosto 2026 a nivel dia + codigo de articulo +
cliente, que es el nivel al que el tablero cruza el costo diario de cada
codigo ("Costo Desglosado x Fecha"). El reporte de Gerencia viene resumido por
mes y SubGrupo, y a ese nivel el costo no se puede calcular igual que en el
tablero.

    .\.venv\Scripts\python.exe extraer_cvu.py

Deja el archivo en salidas\cvu\ventas_cvu_2025-07_2026-08.pkl. No escribe
nada en la base (solo consulta, igual que el resto del proyecto).

Recordatorio: hay que estar en la red de la empresa (sin VPN) para que
responda el servidor 192.168.1.254.
"""

from __future__ import annotations

import logging
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.consolidado import construir_consolidado_rango
from src.reportes.clasificacion import calcular as calcular_clasificacion

RAIZ = Path(__file__).resolve().parent
INICIO = date(2025, 7, 1)
FIN = date(2026, 9, 1)  # exclusivo: no entra septiembre

DIMENSIONES = [
    "FEC_EMIS", "TIPO_DOC", "CO_ART.1", "CLI_DES", "VEN_DES", "CANAL",
    "LISTA_PRECIO", "SubGrupo", "Marca", "Fruta", "Clasificacion",
]
MEDIDAS = ["total_art", "NUMERO_CAJAS1", "NETO_USD", "NETO_USD_SDESC", "NETO_PRL"]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    log = logging.getLogger(__name__)

    cons = construir_consolidado_rango(
        INICIO, FIN, ruta_master=None, master_extra=("Marca",), fuente_master="keypr"
    )
    cons["Clasificacion"] = calcular_clasificacion(cons)
    cons["FEC_EMIS"] = pd.to_datetime(cons["FEC_EMIS"]).dt.normalize()
    for m in MEDIDAS:
        cons[m] = pd.to_numeric(cons.get(m), errors="coerce")
    for c in DIMENSIONES:
        if c not in ("FEC_EMIS",):
            cons[c] = cons[c].astype("string").str.strip().fillna("(vacio)")

    ventas = cons.groupby(DIMENSIONES, dropna=False, as_index=False)[MEDIDAS].sum(min_count=1)

    destino = RAIZ / "salidas" / "cvu" / "ventas_cvu_2025-07_2026-08.pkl"
    destino.parent.mkdir(parents=True, exist_ok=True)
    ventas.to_pickle(destino)

    # Control rapido: cajas NACIONAL por mes. Deben dar lo mismo que el tablero
    # (ene-2026 62.842, feb 64.125, mar 63.968, abr 59.170, may 51.080,
    #  jun 56.779, jul 51.323, ago 57.481).
    nac = ventas[ventas["Clasificacion"] == "NACIONAL"]
    control = nac.groupby(nac["FEC_EMIS"].dt.to_period("M"))[["NUMERO_CAJAS1", "NETO_USD"]].sum()
    print("\nControl NACIONAL por mes:")
    print(control.round(0).to_string())
    print(f"\nListo. {len(ventas):,} filas guardadas en:\n  {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
