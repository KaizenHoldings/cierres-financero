"""Escritura de los Excel del cierre con el mismo formato de tabla y colores
que los archivos que se venian haciendo a mano.

Los colores no son rellenos puestos a mano: salen del estilo de tabla, que
pinta la cabecera con un accent del tema del libro. En el tema nuevo de Office
accent1 es azul (156082) y accent3 es verde (196B24), pero en el tema por
defecto que trae openpyxl esos accents son otros. Por eso se copia el tema de
los archivos originales (tema_inveca.xml); sin eso, las tablas saldrian del
color equivocado.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.filters import AutoFilter, FilterColumn, Filters
from openpyxl.worksheet.table import Table, TableColumn, TableStyleInfo

log = logging.getLogger(__name__)

RUTA_TEMA = Path(__file__).resolve().parent / "tema_inveca.xml"

ANCHO_MIN, ANCHO_MAX = 10, 45


def _ancho_columna(serie: pd.Series, encabezado: str) -> float:
    muestra = serie.dropna().astype(str).head(500)
    largo_datos = muestra.map(len).max() if not muestra.empty else 0
    return min(max(len(encabezado) + 2, largo_datos + 2, ANCHO_MIN), ANCHO_MAX)


def _nombre_tabla_valido(nombre: str) -> str:
    """Excel no acepta espacios ni signos en el nombre de una tabla."""
    limpio = "".join(ch for ch in nombre if ch.isalnum() or ch == "_")
    if limpio and limpio[0].isdigit():
        limpio = "T" + limpio
    return limpio or "Tabla1"


def escribir_tabla(
    df: pd.DataFrame,
    destino: Path | str,
    nombre_tabla: str,
    hoja: str = "Hoja1",
    estilo: str = "TableStyleMedium18",
    formatos: dict[str, str] | None = None,
    anchos: dict[str, float] | None = None,
    totales: dict[str, str] | None = None,
    filtros: dict[str, list] | None = None,
    congelar: str | None = "A2",
) -> Path:
    """Guarda el DataFrame como tabla de Excel con formato y colores.

    totales: {columna: funcion}, p.ej. {"cantidad_cliente": "sum"}. Agrega la
        fila de totales de la tabla con un SUBTOTAL, que respeta el filtro.
    filtros: {columna: [valores]}, p.ej. {"Año": [2026], "mes": [7]}. Deja el
        filtro aplicado y oculta las filas que no calzan, para que al abrir el
        archivo se vea solo lo filtrado y el SUBTOTAL cuadre de una vez.
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    formatos, anchos = formatos or {}, anchos or {}
    totales, filtros = totales or {}, filtros or {}

    if df.empty:
        raise ValueError(
            "El DataFrame esta vacio: no se genera el Excel para no dejar un "
            "archivo de cierre en blanco que parezca correcto."
        )

    wb = Workbook()
    ws = wb.active
    ws.title = hoja

    if RUTA_TEMA.exists():
        wb.loaded_theme = RUTA_TEMA.read_bytes()
    else:
        log.warning(
            "No se encontro %s; la tabla saldra con los colores por defecto.",
            RUTA_TEMA.name,
        )

    ws.append(list(df.columns))
    for fila in df.itertuples(index=False, name=None):
        ws.append(fila)

    fila_ultimo_dato = len(df) + 1
    ultima_letra = get_column_letter(len(df.columns))

    # Fila de totales: va DEBAJO de los datos y entra en el ref de la tabla,
    # pero queda fuera del rango del autofiltro.
    fila_totales = fila_ultimo_dato + 1 if totales else None
    if totales:
        for columna, funcion in totales.items():
            idx = list(df.columns).index(columna) + 1
            ws.cell(fila_totales, idx).value = (
                f"=SUBTOTAL(109,{_nombre_tabla_valido(nombre_tabla)}[{columna}])"
                if funcion == "sum"
                else f"=SUBTOTAL(101,{_nombre_tabla_valido(nombre_tabla)}[{columna}])"
            )

    fila_final = fila_totales or fila_ultimo_dato
    columnas_tabla = [
        TableColumn(id=i, name=str(c)) for i, c in enumerate(df.columns, start=1)
    ]
    for columna, funcion in totales.items():
        columnas_tabla[list(df.columns).index(columna)].totalsRowFunction = funcion

    tabla = Table(
        displayName=_nombre_tabla_valido(nombre_tabla),
        ref=f"A1:{ultima_letra}{fila_final}",
        tableColumns=columnas_tabla,
        totalsRowCount=1 if totales else None,
    )
    tabla.tableStyleInfo = TableStyleInfo(
        name=estilo,
        showRowStripes=True,
        showColumnStripes=False,
        showFirstColumn=False,
        showLastColumn=False,
    )

    if filtros:
        auto = AutoFilter(ref=f"A1:{ultima_letra}{fila_ultimo_dato}")
        visibles = pd.Series(True, index=df.index)
        for columna, valores in filtros.items():
            col_id = list(df.columns).index(columna)
            auto.filterColumn.append(
                FilterColumn(
                    colId=col_id,
                    filters=Filters(filter=[str(v) for v in valores]),
                )
            )
            visibles &= df[columna].isin(valores)
        tabla.autoFilter = auto
        # Excel guarda el filtro y ademas que filas quedan ocultas. Si solo se
        # guarda el filtro, al abrir se ven todas las filas y el SUBTOTAL suma
        # de mas hasta que alguien toque el filtro.
        for pos, visible in enumerate(visibles, start=2):
            if not visible:
                ws.row_dimensions[pos].hidden = True
        log.info(
            "Filtro aplicado (%s): %d de %d filas visibles",
            ", ".join(f"{k}={v}" for k, v in filtros.items()),
            int(visibles.sum()),
            len(df),
        )

    ws.add_table(tabla)

    for idx, columna in enumerate(df.columns, start=1):
        letra = get_column_letter(idx)
        ws.column_dimensions[letra].width = anchos.get(
            columna, _ancho_columna(df[columna], str(columna))
        )
        formato = formatos.get(columna)
        if formato:
            for fila in range(2, fila_ultimo_dato + 1):
                ws.cell(fila, idx).number_format = formato

    if congelar:
        ws.freeze_panes = congelar

    wb.save(destino)
    log.info("Excel escrito: %s (%d filas de datos)", destino.name, len(df))
    return destino
