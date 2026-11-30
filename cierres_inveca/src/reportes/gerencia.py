"""Reporte consolidado para el Gerente General.

Replica el archivo "Inveca_<desde>_al_<hasta>_E5.xlsx" que se venia armando a
mano, con tres hojas calculadas desde la base:

    Detalle           ventas agregadas por mes / cliente / producto / canal
    Resumen_Mensual   totales por mes
    Resumen_SubGrupo  totales por linea de producto

Correccion importante respecto al archivo original:

    Total Kilos = KILOS * total_art        (NO KILOS * NUMERO_CAJAS1)

KEY_PR.KILOS no siempre esta expresado por caja: para unos codigos viene por
caja (V0725990879 = 3.24) y para otros por unidad (SALSE270G = 0.27, o sea los
270 gramos del envase). Como total_art esta en la misma unidad que KILOS, el
producto de ambos da los kilos correctos en los dos casos. Multiplicar por
NUMERO_CAJAS1 solo funciona para los codigos que ya venian por caja, y es lo
que produjo el error de julio 2026, donde los kilos cayeron a 25.068 en vez de
los ~111.000 que corresponden.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.consolidado import cargar_master_keypr, construir_consolidado_rango
from src.db import ejecutar_query
from src.excel.libro import FMT_NUM, FMT_USD, Hoja, escribir_libro
from src.periodo import MESES
from src.reportes import costo as costo_producto
from src.reportes.clasificacion import calcular as calcular_clasificacion

log = logging.getLogger(__name__)

SIN_SUBGRUPO = "(Sin SubGrupo)"
SIN_COINCIDENCIA = "(Sin Coincidencia)"
TOTAL_GENERAL = "TOTAL GENERAL"

DIMENSIONES = [
    "Año", "Mes", "Mes_Nombre", "Cliente", "VEN_DES", "RUTA", "ESTADO",
    "SubGrupo", "Marca", "CANAL", "LISTA_PRECIO", "Clasificacion",
]
MEDIDAS = ["Numero de Cajas", "NETO_USD", "Total Kilos"]

# Clientes a dejar fuera del reporte. Se configura en config.yaml
# (clientes_excluidos). Por defecto NO se excluye a nadie: las ventas a
# empleados ya quedan identificadas como VENTA INTERNA en Clasificacion, asi
# que se pueden filtrar al mirar el reporte sin que el total deje de cuadrar
# con contabilidad.
# El archivo que se venia entregando excluia a GLOBAL ISELA FOODS, C.A
# (206.308,11 USD en 43 meses); para reproducirlo tal cual, agregarlo alli.
CLIENTES_EXCLUIDOS: set[str] = set()

ANCHOS_DETALLE = {
    "Año": 8, "Mes": 6, "Mes_Nombre": 13, "Cliente": 50, "VEN_DES": 22,
    "RUTA": 18, "ESTADO": 16, "SubGrupo": 30, "Marca": 13, "CANAL": 16,
    "LISTA_PRECIO": 13, "Clasificacion": 13,
    "Numero de Cajas": 14, "NETO_USD": 16, "Total Kilos": 14,
}
ANCHOS_MENSUAL = {
    "Año": 8, "Mes": 6, "Mes_Nombre": 13,
    "Numero de Cajas": 18, "NETO_USD": 16, "Total Kilos": 13,
}
ANCHOS_SUBGRUPO = {
    "SubGrupo": 30, "Numero de Cajas": 18, "NETO_USD": 16, "Total Kilos": 13,
}
FORMATOS = {"Numero de Cajas": FMT_NUM, "NETO_USD": FMT_USD, "Total Kilos": FMT_NUM}


def cargar_master_cliente() -> pd.DataFrame:
    """Trae RUTA y ESTADO por cliente. La clave de cruce replica las columnas
    calculadas de Power BI: vendedor & "-" & cliente."""
    columnas, filas = ejecutar_query("master_cliente.sql")
    mc = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)
    mc["clave"] = (
        mc["vendedor"].astype("string").fillna("").str.strip()
        + "-"
        + mc["cliente"].astype("string").fillna("").str.strip()
    )
    mc = mc[["clave", "ruta", "estado"]].rename(
        columns={"ruta": "RUTA", "estado": "ESTADO"}
    )
    # Un mismo vendedor-cliente puede aparecer repetido; se deja uno solo para
    # que el cruce no multiplique renglones de venta.
    antes = len(mc)
    mc = mc.drop_duplicates(subset="clave", keep="first")
    if len(mc) != antes:
        log.info("Master Cliente: %d claves repetidas descartadas", antes - len(mc))
    log.info("Master Cliente -> %d claves vendedor-cliente", len(mc))
    return mc


def preparar_detalle(
    cons: pd.DataFrame,
    master_cliente: pd.DataFrame,
    excluidos: set[str] | None = None,
) -> pd.DataFrame:
    df = cons.copy()
    excluidos = CLIENTES_EXCLUIDOS if excluidos is None else set(excluidos)

    if excluidos:
        cli_norm = df["CLI_DES"].astype("string").fillna("").str.strip()
        fuera = cli_norm.isin(excluidos)
        if fuera.any():
            log.info(
                "Clientes excluidos del reporte: %d filas, %.2f USD (%s)",
                int(fuera.sum()),
                df.loc[fuera, "NETO_USD"].sum(),
                ", ".join(sorted(excluidos)),
            )
            df = df[~fuera].copy()

    fechas = pd.to_datetime(df["FEC_EMIS"])
    df["Año"] = fechas.dt.year
    df["Mes"] = fechas.dt.month
    df["Mes_Nombre"] = df["Mes"].map(lambda m: MESES[int(m) - 1])

    df["Cliente"] = df["CLI_DES"]
    df["Clasificacion"] = calcular_clasificacion(df)

    # La correccion del calculo de kilos (ver docstring del modulo).
    df["Total Kilos"] = df["KILOS"] * df["total_art"]
    df["Numero de Cajas"] = df["NUMERO_CAJAS1"]

    # pyodbc devuelve Decimal en las columnas decimales y pandas las deja en
    # dtype object. Se pasan a float para poder sumarlas, compararlas contra
    # valores leidos de Excel y escribirlas como numero en el reporte.
    for medida in MEDIDAS:
        df[medida] = pd.to_numeric(df[medida], errors="coerce")

    # Cruce con Master Cliente. Se compara recortando ambos lados: en el origen
    # CLI_DES trae espacios sobrantes y el Master Cliente ya viene con Text.Trim,
    # asi que sin recortar el cruce fallaria justo para esos clientes.
    df["clave"] = (
        df["VEN_DES"].astype("string").fillna("").str.strip()
        + "-"
        + df["CLI_DES"].astype("string").fillna("").str.strip()
    )
    antes = len(df)
    df = df.merge(master_cliente, how="left", on="clave")
    if len(df) != antes:
        raise RuntimeError(
            f"El cruce con Master Cliente cambio el numero de filas "
            f"({antes} -> {len(df)})."
        )
    sin_ruta = df["RUTA"].isna().sum()
    if sin_ruta:
        log.info(
            "Master Cliente: %d de %d filas sin RUTA/ESTADO (%.1f%%)",
            sin_ruta, len(df), sin_ruta / len(df) * 100,
        )

    for col, relleno in [
        ("SubGrupo", SIN_SUBGRUPO),
        ("RUTA", SIN_COINCIDENCIA),
        ("ESTADO", SIN_COINCIDENCIA),
        ("Marca", SIN_SUBGRUPO),
    ]:
        df[col] = df[col].astype("object").where(df[col].notna(), relleno)

    for col in ["Cliente", "VEN_DES", "CANAL", "LISTA_PRECIO"]:
        df[col] = df[col].astype("object").where(df[col].notna(), SIN_COINCIDENCIA)

    detalle = (
        df.groupby(DIMENSIONES, dropna=False, as_index=False)[MEDIDAS]
        .sum(min_count=1)
        .sort_values(["Año", "Mes", "Cliente", "SubGrupo"])
        .reset_index(drop=True)
    )
    return detalle[DIMENSIONES + MEDIDAS]


def _con_total(df: pd.DataFrame, etiqueta_en: str) -> pd.DataFrame:
    """Agrega una fila en blanco y una de TOTAL GENERAL, como el original."""
    blanco = {c: None for c in df.columns}
    total = {c: None for c in df.columns}
    total[etiqueta_en] = TOTAL_GENERAL
    for m in MEDIDAS:
        total[m] = df[m].sum()
    return pd.concat([df, pd.DataFrame([blanco, total])], ignore_index=True)


def resumen_mensual(detalle: pd.DataFrame) -> pd.DataFrame:
    r = (
        detalle.groupby(["Año", "Mes", "Mes_Nombre"], as_index=False)[MEDIDAS]
        .sum()
        .sort_values(["Año", "Mes"])
        .reset_index(drop=True)
    )
    return _con_total(r, "Mes_Nombre")


def resumen_subgrupo(detalle: pd.DataFrame) -> pd.DataFrame:
    r = (
        detalle.groupby(["SubGrupo"], as_index=False)[MEDIDAS]
        .sum()
        .sort_values("NETO_USD", ascending=False)
        .reset_index(drop=True)
    )
    return _con_total(r, "SubGrupo")


def generar(
    inicio,
    fin,
    ruta_master: str | Path,
    destino: Path,
    excluidos: set[str] | None = None,
) -> dict:
    """Genera el libro y devuelve tambien las hojas en memoria, para no tener
    que releer del Excel las 200.000 filas del Detalle."""
    log.info("Consolidado del Gerente General: %s a %s (exclusivo)", inicio, fin)
    cons = construir_consolidado_rango(
        inicio, fin, ruta_master, master_extra=("Marca",), fuente_master="keypr"
    )
    detalle = preparar_detalle(cons, cargar_master_cliente(), excluidos)

    mensual = resumen_mensual(detalle)
    subgrupo = resumen_subgrupo(detalle)

    hojas = [
        Hoja("Detalle", detalle, ANCHOS_DETALLE, FORMATOS, congelar="A2"),
        Hoja("Resumen_Mensual", mensual, ANCHOS_MENSUAL, FORMATOS,
             congelar="A2", autofiltro=True),
        Hoja("Resumen_SubGrupo", subgrupo, ANCHOS_SUBGRUPO, FORMATOS,
             congelar="A2", autofiltro=True),
    ]

    # La hoja de costo depende de datos de produccion que pueden no estar
    # completos; si falla, se entrega el resto del libro igual y se avisa.
    costos = None
    try:
        costos = costo_producto.generar(fin, cargar_master_keypr(extra=("Articulo",)))
        hojas.append(
            Hoja("costo x producto", costos, costo_producto.ANCHOS,
                 {"Costo total ogando": FMT_NUM}, congelar="A2")
        )
    except Exception as exc:
        log.error("No se pudo calcular 'costo x producto': %s", exc)
        log.error("El libro se genera SIN esa hoja.")

    escribir_libro(hojas, destino)
    return {
        "destino": destino,
        "detalle": detalle,
        "mensual": mensual,
        "subgrupo": subgrupo,
        "costos": costos,
    }
