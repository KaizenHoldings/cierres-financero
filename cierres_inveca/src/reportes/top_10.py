"""Reporte "TOP 10. Activaciones": los 10 clientes que mas cajas le compraron
a cada vendedor, mes a mes.

Igual que Activaciones, el archivo conserva el acumulado del anio y deja la
tabla filtrada al ultimo mes.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pandas as pd

from src.db import ejecutar_query
from src.excel import escribir_tabla
from src.periodo import etiqueta_periodo, rango_fechas

log = logging.getLogger(__name__)

ARCHIVO_SQL = "top_10.sql"
HOJA = "TOP 10"
ESTILO = "TableStyleMedium2"
NOMBRE_TABLA = "sadf"          # mismo nombre interno del archivo original

COLUMNAS = ["Mes", "Nombre_cliente", "Total", "Nombre_vendedor", "Top_10"]

ANCHOS = {
    "Mes": 10.66,
    "Nombre_cliente": 80.89,
    "Total": 10.66,
    "Nombre_vendedor": 42.0,
    "Top_10": 10.66,
}


def obtener_top_10(desde: date, hasta: date) -> pd.DataFrame:
    columnas, filas = ejecutar_query(ARCHIVO_SQL, {"ini": desde, "fin": hasta})
    df = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)
    return df[COLUMNAS]


def generar(periodo: str, destino: Path) -> Path:
    """Genera el Excel del TOP 10 con el acumulado del anio hasta 'periodo',
    filtrado al ultimo mes."""
    anio, mes = int(periodo[:4]), int(periodo[5:])
    _, fin = rango_fechas(periodo)
    inicio = date(anio, 1, 1)

    df = obtener_top_10(inicio, fin)
    if df.empty:
        raise RuntimeError(
            f"El query del TOP 10 no devolvio filas para {inicio} - {fin}."
        )

    del_mes = df[df["Mes"] == mes]
    if del_mes.empty:
        raise RuntimeError(
            f"No hay TOP 10 del periodo {periodo} ({etiqueta_periodo(periodo)}). "
            f"Meses con datos: {sorted(df['Mes'].unique().tolist())}"
        )

    log.info(
        "TOP 10: %d filas (meses %s) | %s: %d filas, %d vendedores",
        len(df),
        sorted(df["Mes"].unique().tolist()),
        etiqueta_periodo(periodo),
        len(del_mes),
        del_mes["Nombre_vendedor"].nunique(),
    )

    incompletos = (
        del_mes.groupby("Nombre_vendedor").size().pipe(lambda s: s[s < 10]).to_dict()
    )
    if incompletos:
        log.info(
            "Vendedores con menos de 10 clientes en el mes: %s",
            ", ".join(f"{v.strip()} ({n})" for v, n in sorted(incompletos.items())),
        )

    return escribir_tabla(
        df,
        destino,
        nombre_tabla=NOMBRE_TABLA,
        hoja=HOJA,
        estilo=ESTILO,
        anchos=ANCHOS,
        filtros={"Mes": [mes]},
        congelar=None,
    )
