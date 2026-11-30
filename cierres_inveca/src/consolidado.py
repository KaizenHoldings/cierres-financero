"""Construye la tabla Consolidado, equivalente a la consulta homonima de
Power Query, pero leyendo directo de SQL Server.

Equivalencias con el codigo M original:

    Table.Combine({FACTURA, NOTA, DEVO, CREDITO})  ->  pd.concat
    Text.TrimEnd([CO_ART])                         ->  .str.rstrip()
    NestedJoin(..., JoinKind.LeftOuter) + Expand   ->  pd.merge(how="left")
    Table.SelectRows(FACT_NUM <> 16144/16145)      ->  filtro final

Diferencias deliberadas respecto al M (acordadas con el usuario):
  - Se excluye el bloque NOTA (TIPO_DOC = 'NOTA', notas de entrega).
  - Se eliminan los lookups a COSTO y a "Costo Nro lote", junto con las
    columnas ult_cos_om, cos_pro_om, unidad y Costo, y la auxiliar "cruce"
    que solo existia para ese cruce.
  - Se excluyen las notas de diferencial cambiario (ver consolidado_credito.sql).
  - Se filtra por periodo (mes) directamente en SQL, en vez de traer el
    historico completo.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.db import ejecutar_query
from src.periodo import rango_fechas

log = logging.getLogger(__name__)

# El bloque NOTA (notas de entrega, TIPO_DOC = 'NOTA') queda EXCLUIDO del
# reporte por decision del usuario. No se filtra despues de traerlo: no se
# consulta, que ademas ahorra una consulta a la base.
# El archivo sql/consolidado_nota.sql se conserva por si algun dia hay que
# reincorporarlo; para eso basta con volver a agregar la linea aqui.
# Excluirlo no quita ninguna columna: todas las que traia NOTA vienen tambien
# en FACTURA.
BLOQUES = {
    "FACTURA": "consolidado_factura.sql",
    "DEVO": "consolidado_devo.sql",
    "CREDITO": "consolidado_credito.sql",
}

# Documentos excluidos en el paso final del M ("Filas filtradas" 1 y 2).
# Para FACTURA y DEVO ya vienen excluidos desde el SQL; en la practica este
# filtro solo alcanza a NOTA y CREDITO.
FACT_NUM_EXCLUIDOS = {"16144", "16145"}


def _leer_bloque(nombre: str, archivo_sql: str, inicio, fin) -> pd.DataFrame:
    columnas, filas = ejecutar_query(archivo_sql, {"ini": inicio, "fin": fin})
    df = pd.DataFrame.from_records([tuple(f) for f in filas], columns=columnas)
    log.info("Bloque %-8s -> %6d filas", nombre, len(df))
    return df


def _normalizar_fact_num(serie: pd.Series) -> pd.Series:
    """FACT_NUM llega como entero en unos bloques y como texto en otros; tras
    el concat la columna queda mixta. Se normaliza a texto sin '.0' para poder
    comparar contra la lista de excluidos de forma confiable."""
    def limpiar(v):
        if pd.isna(v):
            return ""
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v).strip()

    return serie.map(limpiar)


def cargar_master_producto(
    ruta: str | Path, extra: tuple[str, ...] = ()
) -> pd.DataFrame:
    """Lee el Master Producto y devuelve solo las columnas que el Consolidado
    necesita. Aborta si hay codigos duplicados: en un left join eso multiplica
    renglones y por lo tanto infla las ventas."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(
            f"No se encontro el Master Producto en:\n  {ruta}\n"
            "Revisa la ruta en config.yaml o que OneDrive haya sincronizado."
        )

    master = pd.read_excel(ruta, sheet_name=0)

    requeridas = {"Codigo", "SubGrupo", "Fruta", *extra}
    faltantes = requeridas - set(master.columns)
    if faltantes:
        raise ValueError(
            f"Al Master Producto le faltan columnas: {sorted(faltantes)}. "
            f"Columnas encontradas: {list(master.columns)}"
        )

    master = master[["Codigo", "SubGrupo", "Fruta", *extra]].copy()
    master["Codigo"] = master["Codigo"].astype("string").str.strip()

    duplicados = master[master["Codigo"].duplicated(keep=False)]
    if not duplicados.empty:
        raise ValueError(
            "El Master Producto tiene codigos duplicados, lo que duplicaria "
            "renglones de venta al cruzarlo:\n"
            f"{duplicados.sort_values('Codigo').to_string(index=False)}"
        )

    log.info("Master Producto -> %d codigos desde %s", len(master), ruta.name)
    return master


def construir_consolidado(periodo: str, ruta_master: str | Path) -> pd.DataFrame:
    """Devuelve el Consolidado de un solo mes (formato AAAA-MM)."""
    inicio, fin = rango_fechas(periodo)
    log.info("Periodo %s -> desde %s hasta %s (exclusivo)", periodo, inicio, fin)
    return construir_consolidado_rango(inicio, fin, ruta_master)


def cargar_master_keypr(extra: tuple[str, ...] = ()) -> pd.DataFrame:
    """Master Producto leido de EMP009_A.dbo.KEY_PR en vez del Excel.

    El Excel de 104 codigos dejaba 65 codigos con movimiento sin clasificar;
    KEY_PR es la tabla que la propia empresa mantiene y cubre el catalogo
    completo."""
    columnas, filas = ejecutar_query("master_producto_keypr.sql")
    master = pd.DataFrame.from_records(
        [tuple(f) for f in filas], columns=columnas
    )
    master["Codigo"] = master["Codigo"].astype("string").str.strip()

    duplicados = master[master["Codigo"].duplicated(keep=False)]
    if not duplicados.empty:
        raise ValueError(
            "KEY_PR devolvio codigos repetidos, lo que duplicaria renglones "
            "de venta:\n"
            f"{duplicados.sort_values('Codigo').to_string(index=False)}"
        )

    log.info("Master Producto -> %d codigos desde KEY_PR", len(master))
    return master[["Codigo", "SubGrupo", "Fruta", *extra]]


def construir_consolidado_rango(
    inicio,
    fin,
    ruta_master: str | Path,
    master_extra: tuple[str, ...] = (),
    fuente_master: str = "excel",
) -> pd.DataFrame:
    """Devuelve el Consolidado de un rango [inicio, fin) cualquiera.

    El reporte de Ventas usa un solo mes; el del Gerente General necesita
    varios anios, y por eso el rango va por parametro en vez de derivarse
    siempre de un periodo AAAA-MM.
    """

    bloques = [_leer_bloque(n, archivo, inicio, fin) for n, archivo in BLOQUES.items()]

    # Table.Combine: alinea por nombre de columna y rellena con nulos las que
    # cada bloque no trae (NOTA no trae NUMERO_CAJAS1, CREDITO trae MTO_BRU, etc.)
    df = pd.concat(bloques, ignore_index=True, sort=False)
    log.info("Consolidado combinado -> %d filas, %d columnas", len(df), len(df.columns))

    # Paso M "Personalizada agregada": CO_ART.1 = Text.TrimEnd([CO_ART])
    df["CO_ART.1"] = df["CO_ART"].astype("string").str.rstrip()

    # Lookup Master Producto (left join por codigo de articulo)
    if fuente_master == "keypr":
        master = cargar_master_keypr(extra=master_extra)
    else:
        master = cargar_master_producto(ruta_master, extra=master_extra)
    antes = len(df)
    df = df.merge(master, how="left", left_on="CO_ART.1", right_on="Codigo")
    df = df.drop(columns=["Codigo"])
    if len(df) != antes:
        raise RuntimeError(
            f"El cruce con Master Producto cambio el numero de filas "
            f"({antes} -> {len(df)}). Indica codigos duplicados en el maestro."
        )

    # Filtro final del M
    fact_num = _normalizar_fact_num(df["FACT_NUM"])
    df = df[~fact_num.isin(FACT_NUM_EXCLUIDOS)].reset_index(drop=True)

    _reportar_cobertura_master(df)
    return df


def _reportar_cobertura_master(df: pd.DataFrame) -> None:
    """Avisa que codigos de articulo con venta no existen en el Master.
    Esas filas quedan con SubGrupo y Fruta en nulo, y si el reporte agrupa
    por esos campos, se van a un grupo vacio en vez de sumar donde deben."""
    con_articulo = df[df["CO_ART.1"].notna() & (df["CO_ART.1"] != "")]
    sin_master = con_articulo[con_articulo["SubGrupo"].isna()]
    if sin_master.empty:
        log.info("Cobertura Master Producto: 100%% de los articulos cruzaron.")
        return

    codigos = sorted(sin_master["CO_ART.1"].unique())
    log.warning(
        "ATENCION: %d codigo(s) con movimiento NO estan en el Master Producto "
        "(quedan sin SubGrupo/Fruta): %s",
        len(codigos),
        ", ".join(codigos[:20]) + (" ..." if len(codigos) > 20 else ""),
    )
