"""Reporte "Clientes - Recencia y Actividad".

Lista clientes del maestro con, para cada uno:

    LISTA_PRECIO      tipo_cli.des_tipo   (los "clientes tradicionales" son los
                      de LISTA_PRECIO = "CLIENTES ESPECIALES")
    CANAL             segmento.seg_des
    Ultima venta      fecha de su ultima FACTURA (TIPO_DOC = 'FACT').
    Recencia (dias)   dias entre esa fecha y la fecha de corte (fin del mes
                      del periodo). Solo facturas: devoluciones y notas no
                      cuentan como "tuve venta".
    Venta USD <anio>  suma de NETO_USD de TODOS los documentos del anio del
                      corte (FACT + DEVO + notas), igual que el reporte del
                      Gerente General, para que ambos cuadren.
    Activo 6 meses    "Si" si tuvo alguna factura en los ultimos 6 meses.
    Activo 12 meses   "Si" si tuvo alguna factura en los ultimos 12 meses.

Con lista_precio se filtra el universo a esa lista (comparacion sin acentos ni
espacios); sin filtro entran todos los clientes.

Fuente de ventas: construir_consolidado_rango(), la misma que usa gerencia.py.

OJO (rareza heredada del Consolidado): en el campo NETO_USD las devoluciones
entran como 0 (su neto real viaja en otra columna), asi que NO restan al
"Venta USD". Se deja asi a proposito para cuadrar con el reporte de Gerencia
("Inveca. 2023-Actualidad.xlsx").
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from src.consolidado import construir_consolidado_rango
from src.db import ejecutar_query
from src.excel import escribir_tabla
from src.periodo import rango_fechas

log = logging.getLogger(__name__)

ARCHIVO_SQL_UNIVERSO = "clientes_recencia.sql"

# Desde cuando se escanean las facturas para calcular la recencia. Se va mas
# atras que el periodo para que un cliente cuya ultima compra es vieja igual
# muestre una recencia real (y no quede en blanco como si nunca hubiera comprado).
INICIO_HISTORICO = date(2021, 1, 1)

HOJA = "Clientes Recencia"
ESTILO = "TableStyleMedium2"          # cabecera azul (accent1 del tema INVECA)
NOMBRE_TABLA = "ClientesRecencia"

ANCHOS = {
    "CO_CLI": 12,
    "RIF": 16,
    "Cliente": 55,
    "LISTA_PRECIO": 20,
    "CANAL": 18,
    "Última venta": 14,
    "Recencia (días)": 15,
    "Activo 6 meses": 14,
    "Activo 12 meses": 15,
}
FMT_USD = r"\$#,##0.00"


def restar_meses(primero_de_mes: date, n: int) -> date:
    """Resta n meses a una fecha que cae en dia 1, y devuelve el dia 1 que
    resulta. Se usa para las ventanas de 6 y 12 meses: como el limite superior
    del periodo (fin) siempre es el dia 1 del mes siguiente, las ventanas
    quedan alineadas a inicio de mes, sin depender de cuantos dias tiene cada mes."""
    indice = primero_de_mes.year * 12 + (primero_de_mes.month - 1) - n
    return date(indice // 12, indice % 12 + 1, 1)


def _norm(serie: pd.Series) -> pd.Series:
    """Texto sin relleno (los campos CHAR de Profit vienen con espacios)."""
    return serie.astype("string").fillna("").str.strip()


def _clave_lista(serie: pd.Series) -> pd.Series:
    """Normaliza LISTA_PRECIO para comparar: sin espacios y en mayusculas."""
    return _norm(serie).str.upper()


def cargar_universo(lista_precio: str | None = None) -> pd.DataFrame:
    """Clientes del maestro con LISTA_PRECIO y CANAL. Si lista_precio no es
    None, se filtra a esa lista (sin distinguir acentos/espacios/mayusculas)."""
    columnas, filas = ejecutar_query(ARCHIVO_SQL_UNIVERSO)
    df = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)
    for c in ["CO_CLI", "RIF", "Cliente", "LISTA_PRECIO", "CANAL"]:
        df[c] = _norm(df[c])

    total_maestro = len(df)
    if lista_precio is not None:
        objetivo = lista_precio.strip().upper()
        df = df[_clave_lista(df["LISTA_PRECIO"]) == objetivo]
        log.info(
            "Universo filtrado a LISTA_PRECIO = %r -> %d de %d clientes del maestro",
            lista_precio, len(df), total_maestro,
        )

    antes = len(df)
    df = df.drop_duplicates(subset="CO_CLI", keep="first")
    if len(df) != antes:
        log.warning("Universo: %d CO_CLI repetidos en el maestro clientes", antes - len(df))

    sin_rif = int((df["RIF"] == "").sum())
    if sin_rif:
        log.warning("Universo: %d clientes sin RIF en el maestro", sin_rif)
    rif_repetido = df[df["RIF"].ne("") & df["RIF"].duplicated(keep=False)]
    if not rif_repetido.empty:
        log.warning(
            "Universo: %d clientes comparten RIF con otro (mismo RIF, distinto CO_CLI)",
            len(rif_repetido),
        )
    sin_canal = int((df["CANAL"] == "").sum())
    if sin_canal:
        log.warning("Universo: %d clientes sin CANAL en el maestro", sin_canal)
    sin_lista = int((df["LISTA_PRECIO"] == "").sum())
    if sin_lista:
        log.warning("Universo: %d clientes sin LISTA_PRECIO en el maestro", sin_lista)

    log.info("Universo -> %d clientes", len(df))
    return df[["CO_CLI", "RIF", "Cliente", "LISTA_PRECIO", "CANAL"]]


def ultima_factura_por_cliente(cons: pd.DataFrame) -> pd.DataFrame:
    """Fecha de la ultima FACTURA de cada cliente. Solo TIPO_DOC = 'FACT'."""
    fact = cons[_norm(cons["TIPO_DOC"]) == "FACT"].copy()
    fact["CO_CLI"] = _norm(fact["CO_CLI"])
    fact["FEC_EMIS"] = pd.to_datetime(fact["FEC_EMIS"], errors="coerce")
    g = fact.groupby("CO_CLI", as_index=False)["FEC_EMIS"].max()
    return g.rename(columns={"FEC_EMIS": "ultima_factura"})


def venta_usd_del_anio(
    cons: pd.DataFrame, anio: int, co_cli_objetivo: set[str]
) -> pd.DataFrame:
    """Suma de NETO_USD del anio indicado, por cliente, con TODOS los tipos de
    documento (FACT + DEVO + notas), igual que el reporte de Gerencia."""
    df = cons.copy()
    df["CO_CLI"] = _norm(df["CO_CLI"])
    df["FEC_EMIS"] = pd.to_datetime(df["FEC_EMIS"], errors="coerce")
    df["NETO_USD"] = pd.to_numeric(df["NETO_USD"], errors="coerce")
    del_anio = df[df["FEC_EMIS"].dt.year == anio]

    nulos = del_anio[
        del_anio["CO_CLI"].isin(co_cli_objetivo) & del_anio["NETO_USD"].isna()
    ]
    if not nulos.empty:
        log.warning(
            "%d renglon(es) de %d con NETO_USD vacio (TASA 0 o nula en la "
            "factura): no suman al 'Venta USD %d'.",
            len(nulos), anio, anio,
        )

    g = del_anio.groupby("CO_CLI", as_index=False)["NETO_USD"].sum(min_count=1)
    return g.rename(columns={"NETO_USD": "venta_usd_anio"})


def _chequear_cobertura_maestro(cons: pd.DataFrame, co_cli_maestro: set[str]) -> None:
    """Avisa si el Consolidado tiene ventas de un CO_CLI que no esta en el
    maestro (esas ventas no entrarian al reporte). Solo tiene sentido cuando el
    universo NO esta filtrado por lista de precio."""
    con_ventas = set(_norm(cons["CO_CLI"]))
    faltan = con_ventas - co_cli_maestro
    if faltan:
        log.warning(
            "%d CO_CLI con ventas en el Consolidado que NO estan en el maestro "
            "de clientes: %s",
            len(faltan), ", ".join(sorted(faltan)[:20]),
        )


def construir(
    universo: pd.DataFrame,
    cons: pd.DataFrame,
    periodo: str,
    universo_completo: bool = True,
) -> tuple[pd.DataFrame, dict]:
    """Arma la tabla final del reporte. Separado de generar() para probarlo sin BD."""
    _, fin = rango_fechas(periodo)               # dia 1 del mes siguiente al periodo
    corte = fin - timedelta(days=1)              # ultimo dia del periodo
    anio = int(periodo[:4])
    desde_6 = restar_meses(fin, 6)
    desde_12 = restar_meses(fin, 12)
    col_usd = f"Venta USD {anio}"

    log.info(
        "Corte %s | Venta USD del anio %d | Activo 6m: factura desde %s | "
        "Activo 12m: factura desde %s",
        corte, anio, desde_6, desde_12,
    )

    co_cli_objetivo = set(universo["CO_CLI"])
    if universo_completo:
        _chequear_cobertura_maestro(cons, co_cli_objetivo)

    ult = ultima_factura_por_cliente(cons)
    usd = venta_usd_del_anio(cons, anio, co_cli_objetivo)

    rep = (
        universo.merge(ult, on="CO_CLI", how="left")
        .merge(usd, on="CO_CLI", how="left")
    )
    rep["venta_usd_anio"] = pd.to_numeric(rep["venta_usd_anio"], errors="coerce").fillna(0.0)

    corte_ts = pd.Timestamp(corte)
    dias = (corte_ts - rep["ultima_factura"]).dt.days

    tuvo_factura = rep["ultima_factura"].notna()
    rep["Activo 6 meses"] = (tuvo_factura & (rep["ultima_factura"] >= pd.Timestamp(desde_6))).map(
        {True: "Sí", False: "No"}
    )
    rep["Activo 12 meses"] = (tuvo_factura & (rep["ultima_factura"] >= pd.Timestamp(desde_12))).map(
        {True: "Sí", False: "No"}
    )

    # object con None (no NaT / pd.NA): escribir_tabla vuelca las celdas tal
    # cual y openpyxl no acepta esos valores.
    rep["Última venta"] = [None if pd.isna(v) else v for v in rep["ultima_factura"].dt.date]
    rep["Recencia (días)"] = [None if pd.isna(v) else int(v) for v in dias]
    rep = rep.rename(columns={"venta_usd_anio": col_usd})
    rep[col_usd] = rep[col_usd].astype(float)

    columnas = [
        "CO_CLI", "RIF", "Cliente", "LISTA_PRECIO", "CANAL",
        "Última venta", "Recencia (días)", col_usd, "Activo 6 meses", "Activo 12 meses",
    ]
    rep = (
        rep[columnas]
        .sort_values([col_usd, "Cliente"], ascending=[False, True])
        .reset_index(drop=True)
    )

    resumen = {
        "periodo": periodo,
        "corte": corte,
        "anio": anio,
        "col_usd": col_usd,
        "clientes": len(rep),
        "con_factura_historica": int(tuvo_factura.sum()),
        "activos_6m": int((rep["Activo 6 meses"] == "Sí").sum()),
        "activos_12m": int((rep["Activo 12 meses"] == "Sí").sum()),
        "total_usd_anio": float(rep[col_usd].sum()),
        "sin_factura_desde_2021": int((~tuvo_factura).sum()),
    }
    return rep, resumen


def generar(
    periodo: str,
    destino: Path,
    ruta_master: str | Path,
    lista_precio: str | None = None,
) -> dict:
    universo = cargar_universo(lista_precio)

    cons = construir_consolidado_rango(
        INICIO_HISTORICO, rango_fechas(periodo)[1], ruta_master, fuente_master="keypr",
    )

    rep, resumen = construir(
        universo, cons, periodo, universo_completo=(lista_precio is None)
    )
    resumen["lista_precio"] = lista_precio

    log.info(
        "Clientes: %d | con factura historica: %d | activos 6m: %d | "
        "activos 12m: %d | Venta USD %d total: %s USD",
        resumen["clientes"], resumen["con_factura_historica"],
        resumen["activos_6m"], resumen["activos_12m"],
        resumen["anio"], f"{resumen['total_usd_anio']:,.2f}",
    )
    if resumen["sin_factura_desde_2021"]:
        log.warning(
            "%d clientes sin ninguna factura desde %s (recencia en blanco).",
            resumen["sin_factura_desde_2021"], INICIO_HISTORICO,
        )

    escribir_tabla(
        rep,
        destino,
        nombre_tabla=NOMBRE_TABLA,
        hoja=HOJA,
        estilo=ESTILO,
        anchos={**ANCHOS, resumen["col_usd"]: 16},
        formatos={resumen["col_usd"]: FMT_USD},
        totales={resumen["col_usd"]: "sum"},
    )
    resumen["destino"] = destino
    resumen["reporte"] = rep
    return resumen
