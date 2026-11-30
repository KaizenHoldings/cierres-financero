"""Reporte "Top 60 Clientes por Kilos, agrupado por trimestre".

Una pestana por LISTA_PRECIO (excepto las excluidas en LISTAS_EXCLUIDAS). En
cada pestana: los N clientes con mas Kilos vendidos en todo el rango, con
Cajas / Kilos / Venta Neta ($) desglosados por trimestre.

Fuente de datos: construir_consolidado_rango(), la misma que usan gerencia.py
y clientes_recencia.py (bloques FACTURA + DEVO + CREDITO). Se usa
fuente_master="keypr" porque este reporte no necesita SubGrupo/Fruta del
Master Producto, solo el cruce para traer KEY_PR.KILOS via el propio SQL de
consolidado (ya viene resuelto en cada bloque).

Medidas (mismas convenciones que el resto del cierre):

    Cajas       = NUMERO_CAJAS1
    Kilos       = KILOS * total_art   (KEY_PR.KILOS es por unidad de venta,
                  NUNCA multiplicar por numero de cajas -- ver
                  Cerebro base de datos/04-reglas-de-negocio.md)
    Venta Neta  = NETO_USD (¡ojo!: en el bloque DEVO viene fijo en 0 -- las
                  devoluciones no restan de esta columna. Es una rareza
                  heredada del Power BI original que se mantiene a proposito
                  para cuadrar con el resto de los reportes del cierre; ver
                  Cerebro base de datos/05-problemas-de-datos-conocidos.md.)
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path

import pandas as pd

from src.consolidado import construir_consolidado_rango

log = logging.getLogger(__name__)

# Listas de precio que NO se reportan (decision de Santiago, 2026-09-28).
# Las 6 LISTA_PRECIO que existen hoy en la base son: CLIENTES ESPECIALES,
# CUENTAS CLAVES, DISTRIBUIDOR, FARMATODO, MAYORISTA, OTROS (verificado
# corriendo el reporte). GAMA, ISOLA y COCACOLA NO son valores de LISTA_PRECIO
# -- se descarto excluirlos por ese campo.
# Se comparan normalizadas (mayusculas, sin acentos, sin espacios/guiones) para
# no fallar por variantes de escritura.
LISTAS_EXCLUIDAS_NORM = {"FARMATODO", "OTROS"}

SIN_LISTA_PRECIO = "(Sin Lista de Precio)"

MEDIDAS = ["Cajas", "Kilos", "Venta Neta ($)"]
FMT_NUM = "#,##0.00"
FMT_USD = r"\$#,##0.00"


def _normalizar_clave(valor: object) -> str:
    """Mayusculas, sin acentos, sin espacios ni signos. Para comparar listas
    de precio de forma robusta a variantes de escritura."""
    texto = "" if pd.isna(valor) else str(valor)
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return re.sub(r"[^A-Z0-9]", "", sin_acentos.upper())


def _trimestre(fecha: pd.Timestamp) -> tuple[int, int]:
    return fecha.year, (fecha.month - 1) // 3 + 1


def etiqueta_trimestre(anio: int, trimestre: int) -> str:
    return f"Q{trimestre} {anio}"


def listar_trimestres(desde: pd.Timestamp, hasta_incl: pd.Timestamp) -> list[tuple[int, int]]:
    """Todos los (anio, trimestre) entre 'desde' y 'hasta_incl', en orden
    cronologico, sin repetir."""
    vistos: list[tuple[int, int]] = []
    cursor = pd.Timestamp(desde.year, desde.month, 1)
    fin = pd.Timestamp(hasta_incl.year, hasta_incl.month, 1)
    while cursor <= fin:
        clave = _trimestre(cursor)
        if clave not in vistos:
            vistos.append(clave)
        # avanzar un mes
        cursor = (cursor + pd.offsets.MonthBegin(1))
    return vistos


def preparar(cons: pd.DataFrame) -> pd.DataFrame:
    """Agrega al Consolidado las columnas que este reporte necesita:
    Cliente, LISTA_PRECIO (recortada), Trimestre y las 3 medidas."""
    df = cons.copy()

    df["FEC_EMIS"] = pd.to_datetime(df["FEC_EMIS"])
    df["CO_CLI"] = df["CO_CLI"].astype("string").fillna("").str.strip()
    df["Cliente"] = df["CLI_DES"].astype("string").fillna("").str.strip()
    lista = df["LISTA_PRECIO"].astype("string").fillna("").str.strip()
    df["LISTA_PRECIO"] = lista.where(lista != "", SIN_LISTA_PRECIO)

    for col in ["NUMERO_CAJAS1", "KILOS", "total_art", "NETO_USD"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["Cajas"] = df["NUMERO_CAJAS1"]
    df["Kilos"] = df["KILOS"] * df["total_art"]
    df["Venta Neta ($)"] = df["NETO_USD"]

    trims = df["FEC_EMIS"].map(_trimestre)
    df["Anio_Trim"] = [t[0] for t in trims]
    df["Num_Trim"] = [t[1] for t in trims]
    df["Trimestre"] = [
        etiqueta_trimestre(a, t) for a, t in zip(df["Anio_Trim"], df["Num_Trim"])
    ]
    return df


def nombre_hoja(nombre: str) -> str:
    """Excel no acepta : \\ / ? * [ ] en el nombre de hoja, ni mas de 31
    caracteres."""
    limpio = re.sub(r"[:\\/?*\[\]]", "-", nombre).strip()
    return limpio[:31] or "Hoja"


def construir_tablas(
    df: pd.DataFrame, trimestres: list[tuple[int, int]], top_n: int = 60
) -> dict[str, pd.DataFrame]:
    """Una tabla por LISTA_PRECIO (excluyendo LISTAS_EXCLUIDAS_NORM), con el
    top_n de clientes por Kilos totales del rango completo, desglosado por
    trimestre."""
    etiquetas_trim = [etiqueta_trimestre(a, t) for a, t in trimestres]

    listas_presentes = sorted(df["LISTA_PRECIO"].unique())
    excluidas_encontradas = [
        lp for lp in listas_presentes if _normalizar_clave(lp) in LISTAS_EXCLUIDAS_NORM
    ]
    log.info(
        "Listas de precio encontradas (%d): %s",
        len(listas_presentes), ", ".join(listas_presentes),
    )
    log.info("Listas de precio EXCLUIDAS de este reporte: %s", ", ".join(excluidas_encontradas) or "(ninguna coincidio)")

    faltantes = LISTAS_EXCLUIDAS_NORM - {_normalizar_clave(lp) for lp in excluidas_encontradas}
    if faltantes:
        log.warning(
            "OJO: las exclusiones %s no coincidieron con ninguna LISTA_PRECIO real "
            "de los datos. Revisar si el nombre cambio.",
            sorted(faltantes),
        )

    tablas: dict[str, pd.DataFrame] = {}
    for lista_precio in listas_presentes:
        if _normalizar_clave(lista_precio) in LISTAS_EXCLUIDAS_NORM:
            continue

        sub = df[df["LISTA_PRECIO"] == lista_precio]
        agg = (
            sub.groupby(["CO_CLI", "Cliente", "Trimestre"], as_index=False)[
                ["Cajas", "Kilos", "Venta Neta ($)"]
            ]
            .sum(min_count=1)
            .fillna(0.0)
        )

        pivote = agg.pivot_table(
            index=["CO_CLI", "Cliente"],
            columns="Trimestre",
            values=["Cajas", "Kilos", "Venta Neta ($)"],
            aggfunc="sum",
            fill_value=0.0,
        ).reset_index()

        columnas_final = ["CO_CLI", "Cliente"]
        tabla = pd.DataFrame({"CO_CLI": pivote["CO_CLI"], "Cliente": pivote["Cliente"]})
        for etiqueta in etiquetas_trim:
            for medida in MEDIDAS:
                col = f"{etiqueta} {medida}"
                if (medida, etiqueta) in pivote.columns:
                    tabla[col] = pivote[(medida, etiqueta)].astype(float)
                else:
                    tabla[col] = 0.0
                columnas_final.append(col)

        for medida in MEDIDAS:
            cols_medida = [f"{e} {medida}" for e in etiquetas_trim]
            tabla[f"Total {medida}"] = tabla[cols_medida].sum(axis=1)
            columnas_final.append(f"Total {medida}")

        tabla = (
            tabla[columnas_final]
            .sort_values(["Total Kilos", "Cliente"], ascending=[False, True])
            .head(top_n)
            .reset_index(drop=True)
        )
        tabla.insert(0, "#", range(1, len(tabla) + 1))

        tablas[lista_precio] = tabla
        log.info(
            "  %-28s -> %3d clientes en el top (de %d con venta)",
            lista_precio, len(tabla), len(pivote),
        )

    return tablas


def generar(
    desde: str,
    hasta: str,
    top_n: int = 60,
) -> dict:
    """desde / hasta en formato 'AAAA-MM'. El rango de datos es
    [primer dia de 'desde', primer dia del mes SIGUIENTE a 'hasta') -- igual
    que rango_fechas(), asi que 'hasta' incluye el mes completo (o lo que
    lleve cargado, si el mes esta en curso)."""
    anio_d, mes_d = int(desde[:4]), int(desde[5:])
    anio_h, mes_h = int(hasta[:4]), int(hasta[5:])
    inicio = pd.Timestamp(anio_d, mes_d, 1)
    fin_excl = pd.Timestamp(anio_h, mes_h, 1) + pd.offsets.MonthBegin(1)

    log.info("Consolidado: %s a %s (exclusivo)", inicio.date(), fin_excl.date())
    cons = construir_consolidado_rango(
        inicio.date(), fin_excl.date(), ruta_master="", fuente_master="keypr"
    )
    log.info("Consolidado -> %d renglones", len(cons))

    df = preparar(cons)
    trimestres = listar_trimestres(inicio, fin_excl - pd.Timedelta(days=1))
    log.info("Trimestres en el rango: %s", ", ".join(etiqueta_trimestre(a, t) for a, t in trimestres))

    tablas = construir_tablas(df, trimestres, top_n=top_n)

    return {
        "desde": desde,
        "hasta": hasta,
        "trimestres": [etiqueta_trimestre(a, t) for a, t in trimestres],
        "tablas": tablas,
        "consolidado": df,
    }
