"""Escritura de libros de varias hojas con el formato del reporte que se le
entrega al Gerente General.

A diferencia de src/excel/formato.py, que escribe una sola hoja como tabla de
Excel con estilo, aqui las hojas son rangos normales con el encabezado pintado
a mano: azul FF1F4E78, texto blanco, Arial 10 en negrita y centrado, tal como
el archivo original.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

log = logging.getLogger(__name__)

AZUL_ENCABEZADO = "FF1F4E78"
FUENTE_ENCABEZADO = Font(name="Arial", size=10, bold=True, color="FFFFFFFF")
RELLENO_ENCABEZADO = PatternFill("solid", fgColor=AZUL_ENCABEZADO)
CENTRADO = Alignment(horizontal="center")

FMT_NUM = "#,##0.00"
FMT_USD = r"\$#,##0.00"


@dataclass
class Hoja:
    """Una hoja del libro."""

    nombre: str
    datos: pd.DataFrame
    anchos: dict[str, float] = field(default_factory=dict)
    formatos: dict[str, str] = field(default_factory=dict)
    congelar: str | None = "A2"
    autofiltro: bool = False


def escribir_libro(hojas: list[Hoja], destino: Path | str) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    wb.remove(wb.active)

    for hoja in hojas:
        ws = wb.create_sheet(hoja.nombre)
        df = hoja.datos

        ws.append([str(c) for c in df.columns])
        for celda in ws[1]:
            celda.font = FUENTE_ENCABEZADO
            celda.fill = RELLENO_ENCABEZADO
            celda.alignment = CENTRADO

        for fila in df.itertuples(index=False, name=None):
            # NaN se escribe como celda vacia, no como el texto "nan".
            ws.append([None if pd.isna(v) else v for v in fila])

        for idx, columna in enumerate(df.columns, start=1):
            letra = get_column_letter(idx)
            if columna in hoja.anchos:
                ws.column_dimensions[letra].width = hoja.anchos[columna]
            formato = hoja.formatos.get(columna)
            if formato:
                for fila_num in range(2, len(df) + 2):
                    ws.cell(fila_num, idx).number_format = formato

        if hoja.congelar:
            ws.freeze_panes = hoja.congelar
        if hoja.autofiltro:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}"

        log.info("  hoja %-18s %7d filas x %d columnas", hoja.nombre, len(df), len(df.columns))

    wb.save(destino)
    log.info("Libro escrito: %s", destino.name)
    return destino
