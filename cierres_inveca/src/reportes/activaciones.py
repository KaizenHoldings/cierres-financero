"""Reporte de Activaciones: clientes distintos por vendedor y mes.

El archivo conserva el historico completo (desde la fecha configurada) y deja
la tabla filtrada al ultimo mes, que es como se venia entregando.

No hace falta "arrastrar" el archivo del mes anterior: el query trae todos los
meses del rango en cada corrida, igual que el query original, que tampoco tenia
tope superior. Lo unico que cambia mes a mes es hasta donde llega el rango.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.db import ejecutar_query
from src.excel import escribir_tabla
from src.periodo import etiqueta_periodo, rango_fechas

log = logging.getLogger(__name__)

ARCHIVO_SQL = "activaciones.sql"
HOJA = "Activaciones."          # el punto final es parte del nombre original
ESTILO = "TableStyleMedium16"   # cabecera azul (accent1 del tema)
NOMBRE_TABLA = "Tabla13"

ANCHOS = {
    "Año": 6.33,
    "mes": 6.78,
    "nombre_vendedor": 42.0,
    "cantidad_cliente": 17.22,
}


def obtener_activaciones(desde, hasta) -> pd.DataFrame:
    columnas, filas = ejecutar_query(ARCHIVO_SQL, {"ini": desde, "fin": hasta})
    df = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)
    # El SQL devuelve la columna como "Anio" (sin enie, para no depender de la
    # codificacion del archivo .sql); el Excel la muestra como "Año".
    df = df.rename(columns={"Anio": "Año"})
    return df[["Año", "mes", "nombre_vendedor", "cantidad_cliente"]]


def generar(periodo: str, desde: str, destino: Path) -> Path:
    """Genera el Excel de Activaciones con el historico hasta 'periodo',
    filtrado al ultimo mes."""
    _, fin = rango_fechas(periodo)
    inicio = pd.Timestamp(desde).date()

    df = obtener_activaciones(inicio, fin)
    if df.empty:
        raise RuntimeError(
            f"El query de activaciones no devolvio filas para {inicio} - {fin}."
        )

    anio, mes = int(periodo[:4]), int(periodo[5:])
    del_mes = df[(df["Año"] == anio) & (df["mes"] == mes)]
    if del_mes.empty:
        raise RuntimeError(
            f"No hay activaciones del periodo {periodo} ({etiqueta_periodo(periodo)}). "
            f"Meses disponibles: {sorted(df.groupby(['Año','mes']).groups.keys())[-6:]}"
        )

    log.info(
        "Activaciones: %d filas (%d meses) | %s: %d vendedores, %d clientes",
        len(df),
        df.groupby(["Año", "mes"]).ngroups,
        etiqueta_periodo(periodo),
        len(del_mes),
        int(del_mes["cantidad_cliente"].sum()),
    )

    return escribir_tabla(
        df,
        destino,
        nombre_tabla=NOMBRE_TABLA,
        hoja=HOJA,
        estilo=ESTILO,
        anchos=ANCHOS,
        totales={"cantidad_cliente": "sum"},
        filtros={"Año": [anio], "mes": [mes]},
        congelar=None,
    )
