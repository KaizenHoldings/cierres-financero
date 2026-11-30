"""Costo por producto, para la hoja "costo x producto".

Traduccion del Power Query que parte de Costo_Produccion:

  1. Costo por lote  = suma de los componentes de cada ajuste de produccion.
  2. Se descartan outliers: por producto se calcula el percentil 90 de los
     costos de lote y se eliminan los lotes por encima.
  3. Promedio movil de los ULTIMOS 3 LOTES de cada producto (incluido el
     actual), ignorando los costos mayores a 28 USD.
  4. Se lleva a SubGrupo y se resume por Anio / Mes.

Nota sobre el paso 2: en el M original la variable se llama "Percentil95" pero
List.Percentile recibe 0.90. Se respeta el 0.90, que es lo que de verdad se
estaba aplicando.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.db import ejecutar_query
from src.periodo import MESES

log = logging.getLogger(__name__)

ARCHIVO_SQL = "costo_produccion.sql"
PERCENTIL = 0.90
COSTO_MAXIMO = 28.0
VENTANA_LOTES = 3
# Margen para dar por caja un codigo cuyo KILOS*1000/GRAMAJE_TOTAL ronda 1.
# KEY_PR redondea KILOS a dos decimales, asi que el cociente no da exacto.
TOLERANCIA_CAJA = 0.05

COLUMNAS = ["Año", "Mes", "SubGrupo", "Costo total ogando"]
ANCHOS = {"Año": 8, "Mes": 12, "SubGrupo": 30, "Costo total ogando": 20}


# Columnas que llegan como Decimal desde pyodbc y hay que pasar a float:
# pandas las deja en dtype object, y sobre object no se puede calcular un
# percentil ni un promedio movil.
NUMERICAS = ["costo_art", "costobs_art", "ultcosto_art",
             "total_artterminado", "total_componentes", "cost_unit_om"]


def obtener_costo_produccion(hasta) -> pd.DataFrame:
    columnas, filas = ejecutar_query(ARCHIVO_SQL, {"fin": hasta})
    df = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)

    for col in NUMERICAS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["feccom"] = pd.to_datetime(df["feccom"], errors="coerce")

    log.info("Costo_Produccion -> %d renglones de componentes", len(df))
    return df


def costo_por_lote(df: pd.DataFrame) -> pd.DataFrame:
    """Paso 1: un costo por lote de produccion."""
    return (
        df.groupby(["ajue_num", "co_artterminado", "art_terminado", "feccom"],
                   as_index=False, dropna=False)["costo_art"]
        .sum()
        .rename(columns={"costo_art": "Costo_Lote"})
    )


def quitar_outliers(lotes: pd.DataFrame) -> pd.DataFrame:
    """Paso 2: fuera los lotes por encima del percentil 90 de su producto."""
    p = (
        lotes.groupby("co_artterminado")["Costo_Lote"]
        .quantile(PERCENTIL)          # interpolacion lineal, como List.Percentile
        .rename("Percentil")
    )
    con_p = lotes.merge(p, how="left", left_on="co_artterminado", right_index=True)
    antes = len(con_p)
    filtrado = con_p[
        (con_p["Costo_Lote"] <= con_p["Percentil"]) | con_p["Percentil"].isna()
    ].drop(columns="Percentil")
    log.info("Outliers descartados: %d de %d lotes", antes - len(filtrado), antes)
    return filtrado


def promedio_movil(lotes: pd.DataFrame) -> pd.DataFrame:
    """Paso 3: promedio de los ultimos 3 lotes del producto, ignorando los
    costos superiores a 28 USD. Si en la ventana no queda ninguno valido, el
    promedio es nulo (no cero)."""
    orden = lotes.sort_values(["co_artterminado", "feccom", "ajue_num"]).copy()

    def promedio(ventana: pd.Series) -> float:
        validos = ventana[(ventana.notna()) & (ventana <= COSTO_MAXIMO)]
        return validos.mean() if len(validos) else np.nan

    orden["CostoPromedio"] = (
        orden.groupby("co_artterminado")["Costo_Lote"]
        .transform(lambda s: s.rolling(VENTANA_LOTES, min_periods=1).apply(promedio, raw=False))
    )
    return orden[["feccom", "co_artterminado", "art_terminado", "CostoPromedio"]]


PRESENTACIONES_CAJA = {"CAJA", "CAJAS", "BOLSON", "BOLSONES"}


def es_presentacion_caja(articulo) -> bool:
    """True si la descripcion corresponde a la presentacion de CAJA.

    Se miran los dos ultimos segmentos separados por guion, no solo el ultimo,
    porque los codigos de exportacion agregan el destino al final:
        "...- 35 UNID -CAJA-CHILE EXPORT"  ->  segmentos [..., CAJA, CHILE EXPORT]
    Y se exige que el segmento sea exactamente la presentacion, para no
    confundir "10 UNID x CAJA- UNIDADES" (que es la presentacion de unidades)
    con una caja.
    """
    if not isinstance(articulo, str):
        return False
    partes = [p.strip().upper() for p in articulo.split("-")]
    return any(p in PRESENTACIONES_CAJA for p in partes[-2:])


def resumir_por_subgrupo(costos: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """Paso 4: del producto al SubGrupo, resumido por Anio y Mes.

    Solo entran los lotes producidos con el codigo de CAJA.

    El motivo: costo_art se calcula dividiendo el costo de los componentes
    entre ra.total_art, que viene en las unidades del codigo producido. Un lote
    hecho con el codigo de caja da un costo por caja (~15 USD) y uno hecho con
    el codigo de unidad da un costo por unidad (~1,5 USD). Promediar ambos
    mezcla unidades distintas y hunde el resultado.

    Para saber cual es cual se lee la PRESENTACION al final de ARTICULO, que
    es el unico campo confiable de KEY_PR. Los otros dos candidatos fallan:

      * FACTOR_CAJAS: MIX-OBR-180GR es la presentacion de UNIDADES y esta
        marcada 1.0000; V0725010602 es una CAJA legitima marcada 0.1000.
      * GRAMAJE_TOTAL: para YS286R-56U trae el peso de la caja (1568) pero
        para PLA34GR-56U trae el de la unidad (34), siendo ambas UNIDADES.

    ARTICULO en cambio siempre termina con la presentacion, y basta mirar los
    dos ultimos segmentos separados por guion para cubrir tambien los codigos
    de exportacion ("...- 35 UNID -CAJA-CHILE EXPORT").

    Entre los lotes que quedan se promedia, que es el criterio natural porque
    CostoPromedio ya es un costo unitario y no un acumulado.
    """
    df = costos.copy()
    df["codigo"] = df["co_artterminado"].astype("string").str.strip()
    columnas_master = ["Codigo", "SubGrupo"]
    if "Articulo" in master.columns:
        columnas_master.append("Articulo")
    df = df.merge(
        master[columnas_master], how="left", left_on="codigo", right_on="Codigo"
    )

    if "Articulo" in df.columns:
        es_caja = df["Articulo"].map(es_presentacion_caja)
        log.info(
            "Costo: %d de %d lotes son a nivel CAJA (los demas son unidad, manga o pote)",
            int(es_caja.sum()), len(df),
        )
        sin_desc = int(df["Articulo"].isna().sum())
        if sin_desc:
            log.info(
                "Costo: %d lotes sin ARTICULO en KEY_PR, no se puede saber su "
                "presentacion y quedan fuera", sin_desc,
            )
        df = df[es_caja]

    sin_subgrupo = df["SubGrupo"].isna().sum()
    if sin_subgrupo:
        log.info(
            "Costo: %d de %d lotes sin SubGrupo en el maestro (quedan fuera)",
            sin_subgrupo, len(df),
        )
    df = df[df["SubGrupo"].notna() & df["CostoPromedio"].notna()]

    fechas = pd.to_datetime(df["feccom"])
    df["Año"] = fechas.dt.year
    df["mes_num"] = fechas.dt.month

    r = (
        df.groupby(["Año", "mes_num", "SubGrupo"], as_index=False)["CostoPromedio"]
        .mean()
        .rename(columns={"CostoPromedio": "Costo total ogando"})
    )
    r["Mes"] = r["mes_num"].map(lambda m: MESES[int(m) - 1].lower())
    r = r.sort_values(["Año", "mes_num", "SubGrupo"])
    return r[COLUMNAS].reset_index(drop=True)


def generar(hasta, master: pd.DataFrame) -> pd.DataFrame:
    crudo = obtener_costo_produccion(hasta)
    if crudo.empty:
        raise RuntimeError("Costo_Produccion no devolvio filas.")
    lotes = quitar_outliers(costo_por_lote(crudo))
    costos = promedio_movil(lotes)
    resumen = resumir_por_subgrupo(costos, master)
    log.info("costo x producto -> %d filas (Anio/Mes/SubGrupo)", len(resumen))
    return resumen
