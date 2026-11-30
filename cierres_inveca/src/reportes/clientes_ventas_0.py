"""Reporte "Clientes Ventas 0": clientes que tienen meta asignada pero no
registraron ventas en el mes.

Replica la tabla del dashboard de Power BI, que se alimenta de "Consulta 1"
(el join de eva con eva1) y aplica el filtro que antes se hacia a mano en
Excel: meta distinta de 0 y sin Nro de Ventas.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.db import ejecutar_query
from src.excel import escribir_tabla

log = logging.getLogger(__name__)

ARCHIVO_SQL = "clientes_ventas_0.sql"
HOJA = "Clientes Ventas 0"
ESTILO = "TableStyleMedium2"     # cabecera azul (accent1 del tema)
NOMBRE_TABLA = "sddsavvdsa"      # mismo nombre interno del archivo original

COLUMNAS = ["Nombre Cliente", "nombre_vendedor", "meta", "Nro Ventas", "eva"]

ANCHOS = {
    "Nombre Cliente": 80.89,
    "nombre_vendedor": 18.33,
    "meta": 7.55,
    "Nro Ventas": 12.22,
    "eva": 6.11,
}


def obtener_consulta1(mes) -> pd.DataFrame:
    """Devuelve la tabla "Consulta 1" del mes, con los nombres de columna ya
    cambiados como en Power Query (EVA->meta, POS->Nombre Cliente, tx->Nro Ventas)."""
    columnas, filas = ejecutar_query(ARCHIVO_SQL, {"mes": mes})
    df = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)
    log.info("Consulta 1 (mes=%s) -> %d filas, columnas: %s", mes, len(df), list(df.columns))
    return df


def filtrar_sin_ventas(df: pd.DataFrame) -> pd.DataFrame:
    """Clientes con meta asignada que no vendieron: meta distinta de 0 y
    Nro Ventas nulo o 0. Es el filtro que antes se hacia a mano en Excel."""
    meta = pd.to_numeric(df["meta"], errors="coerce").fillna(0)
    ventas = pd.to_numeric(df["Nro Ventas"], errors="coerce")
    sin_ventas = ventas.isna() | (ventas == 0)
    return df[(meta != 0) & sin_ventas]


def agrupar_como_el_visual(df: pd.DataFrame) -> pd.DataFrame:
    """El visual de Power BI agrupa por Nombre Cliente + nombre_vendedor y suma
    meta, Nro Ventas y eva. Se replica para que una misma combinacion no
    aparezca repetida."""
    for c in ["meta", "Nro Ventas", "eva"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    agrupado = (
        df.groupby(["Nombre Cliente", "nombre_vendedor"], dropna=False, as_index=False)[
            ["meta", "Nro Ventas", "eva"]
        ]
        .sum(min_count=1)  # min_count=1 deja NaN si no habia ningun valor
        .sort_values(["Nombre Cliente", "nombre_vendedor"])
        .reset_index(drop=True)
    )
    return agrupado[COLUMNAS]


def generar(periodo: str, destino: Path) -> Path:
    mes = int(periodo[5:])
    log.warning(
        "La tabla eva guarda el mes sin anio y solo contiene el anio en curso: "
        "se consulta MES=%d sin poder verificar que corresponda a %s.",
        mes,
        periodo,
    )
    df = obtener_consulta1(mes)

    faltantes = [c for c in COLUMNAS if c not in df.columns]
    if faltantes:
        raise ValueError(
            f"A Consulta 1 le faltan columnas: {faltantes}. "
            f"Columnas devueltas: {list(df.columns)}"
        )

    filtrado = filtrar_sin_ventas(df)
    resultado = agrupar_como_el_visual(filtrado)

    log.info(
        "Clientes Ventas 0: %d filas tras el filtro (de %d de Consulta 1)",
        len(resultado),
        len(df),
    )

    return escribir_tabla(
        resultado,
        destino,
        nombre_tabla=NOMBRE_TABLA,
        hoja=HOJA,
        estilo=ESTILO,
        anchos=ANCHOS,
        congelar=None,
    )
