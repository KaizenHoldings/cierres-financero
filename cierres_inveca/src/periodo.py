"""Manejo del periodo del cierre.

Convencion: el cierre corre siempre sobre el MES ANTERIOR al actual.
Si hoy es agosto 2026, el periodo por defecto es 2026-07.
"""

from __future__ import annotations

import re
from datetime import date


class PeriodoInvalido(ValueError):
    pass


def periodo_anterior(hoy: date | None = None) -> str:
    """Devuelve el periodo AAAA-MM del mes anterior a 'hoy'."""
    hoy = hoy or date.today()
    if hoy.month == 1:
        return f"{hoy.year - 1}-12"
    return f"{hoy.year}-{hoy.month - 1:02d}"


def rango_fechas(periodo: str) -> tuple[date, date]:
    """Convierte 'AAAA-MM' en el rango [primer dia del mes, primer dia del mes
    siguiente). El limite superior es exclusivo a proposito: FEC_EMIS es
    datetime, y usar '<= ultimo dia' perderia los registros del ultimo dia que
    tengan hora distinta de medianoche."""
    if not re.fullmatch(r"\d{4}-\d{2}", periodo or ""):
        raise PeriodoInvalido(
            f"Periodo '{periodo}' invalido. Formato esperado: AAAA-MM (ej. 2026-04)."
        )
    anio, mes = int(periodo[:4]), int(periodo[5:])
    if not 1 <= mes <= 12:
        raise PeriodoInvalido(f"Periodo '{periodo}' invalido: el mes debe estar entre 01 y 12.")

    inicio = date(anio, mes, 1)
    fin = date(anio + 1, 1, 1) if mes == 12 else date(anio, mes + 1, 1)
    return inicio, fin


MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


def nombre_mes(periodo: str) -> str:
    """'2026-06' -> 'Junio'"""
    rango_fechas(periodo)  # valida el formato
    return MESES[int(periodo[5:]) - 1]


def etiqueta_periodo(periodo: str) -> str:
    """'2026-06' -> 'Junio 2026', para nombrar el archivo igual que siempre."""
    return f"{nombre_mes(periodo)} {periodo[:4]}"
