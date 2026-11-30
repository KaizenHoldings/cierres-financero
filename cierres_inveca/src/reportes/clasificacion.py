"""Columna calculada "Clasificacion" del tablero de Power BI.

Traduccion de la medida DAX del CONSOLIDADO. El orden de evaluacion importa:
las reglas se aplican en cascada y la primera que se cumple gana, asi que una
venta de exportacion nunca llega a evaluarse como maquila.

DAX original:

    Clasificacion =
    IF(CANAL = "EXPORTACION" || CLI_DES IN {...}, "EXPORTACION",
    IF(CANAL = "VENTA INTERNA" || VEN_DES IN {...}, "VENTA INTERNA",
    IF(CANAL = "VIGIA" || VEN_DES IN {...}, "VIGIA",
    IF(TIPO_DOC = "GIRO" && CANAL <> "VENTA INTERNA", "GIRO",
    IF(CLI_DES IN {...} || CO_ART IN {...}, "MAQUILA",
    "NACIONAL")))))
"""

from __future__ import annotations

import pandas as pd

CLI_EXPORTACION = {"PRIDA IMPORT EXPORT LLC"}

VEN_VENTA_INTERNA = {
    "GERENCIA RRHH",
    "GERENCIA DE OPERACIONES",
    "GERENCIA DE MERCADEO",
    "GERENCIA VENTA",
    "GERENCIA ADMON Y FINANZA",
}

VEN_VIGIA = {"VIGIA - PRODUCTO DESCARTADO", "VIGIA - VENTAS PLANTA"}

CLI_MAQUILA = {
    "PRODUCTORA RIOJANA C.A. (PRODUCTORA RIOJANA C.A.)",
    "CORPORACION VIVA, C.A (CORPORACION VIVA, C.A)",
}

ART_MAQUILA = {"V0725010645", "V0725010646"}


def _txt(serie: pd.Series) -> pd.Series:
    """Los campos vienen de columnas CHAR y traen relleno a la derecha; se
    normalizan para comparar, igual que hace Power BI al mostrarlos."""
    return serie.astype("string").fillna("").str.strip()


def calcular(df: pd.DataFrame) -> pd.Series:
    canal = _txt(df["CANAL"])
    cli = _txt(df["CLI_DES"])
    ven = _txt(df["VEN_DES"])
    art = _txt(df["CO_ART"])
    tipo = _txt(df["TIPO_DOC"])

    resultado = pd.Series("NACIONAL", index=df.index, dtype="object")

    # De la ultima regla a la primera, para que la primera del DAX quede encima.
    es_maquila = cli.isin(CLI_MAQUILA) | art.isin(ART_MAQUILA)
    resultado[es_maquila] = "MAQUILA"

    es_giro = (tipo == "GIRO") & (canal != "VENTA INTERNA")
    resultado[es_giro] = "GIRO"

    es_vigia = (canal == "VIGIA") | ven.isin(VEN_VIGIA)
    resultado[es_vigia] = "VIGIA"

    es_interna = (canal == "VENTA INTERNA") | ven.isin(VEN_VENTA_INTERNA)
    resultado[es_interna] = "VENTA INTERNA"

    es_export = (canal == "EXPORTACION") | cli.isin(CLI_EXPORTACION)
    resultado[es_export] = "EXPORTACION"

    return resultado
