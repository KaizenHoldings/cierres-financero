"""Prueba de la logica pura del reporte de Clientes - Recencia, sin tocar la BD.

Arma un Consolidado sintetico y un universo de clientes a mano y verifica que
recencia, ventanas de actividad y suma de USD del anio salgan como se espera.

    .\\.venv\\Scripts\\python.exe tests\\clientes_recencia.py
"""

import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.reportes.clientes_recencia import construir, restar_meses

PERIODO = "2026-08"          # corte = 2026-08-31 ; fin = 2026-09-01
CORTE = date(2026, 8, 31)


def _cons():
    """Consolidado sintetico. Columnas que usa construir(): TIPO_DOC, CO_CLI,
    FEC_EMIS, NETO_USD."""
    filas = [
        ("FACT", "A", "2026-08-15", 1000.0),
        ("FACT", "A", "2026-02-10", 500.0),
        ("DESC", "A", "2026-03-01", -100.0),
        ("FACT", "A", "2025-01-01", 999.0),      # no cuenta al USD 2026
        ("FACT", "B", "2025-06-01", 700.0),      # fuera de la ventana de 12 meses
        ("GIRO", "D", "2026-05-05", 50.0),       # sin factura, pero USD si acumula
        ("FACT", "E", "2026-03-01", 300.0),      # justo en el borde de los 6 meses
        ("DEVO", "A", "2026-07-01", 0.0),        # NETO_USD 0 (regla del Consolidado)
    ]
    return pd.DataFrame(filas, columns=["TIPO_DOC", "CO_CLI", "FEC_EMIS", "NETO_USD"])


def _universo():
    return pd.DataFrame(
        [
            ("A", "J-001", "CLIENTE A", "CLIENTES ESPECIALES", "TRADICIONAL"),
            ("B", "J-002", "CLIENTE B", "MAYORISTA", "DISTRIBUIDORES"),
            ("C", "J-003", "CLIENTE C", "OTROS", "TRADICIONAL"),   # sin ninguna venta
            ("D", "J-004", "CLIENTE D", "CLIENTES ESPECIALES", "CUENTAS CLAVES"),
            ("E", "J-005", "CLIENTE E", "MAYORISTA", "TRADICIONAL"),
        ],
        columns=["CO_CLI", "RIF", "Cliente", "LISTA_PRECIO", "CANAL"],
    )


def main():
    assert restar_meses(date(2026, 9, 1), 6) == date(2026, 3, 1)
    assert restar_meses(date(2026, 9, 1), 12) == date(2025, 9, 1)
    assert restar_meses(date(2026, 1, 1), 1) == date(2025, 12, 1)

    rep, resumen = construir(_universo(), _cons(), PERIODO)
    assert list(rep.columns) == [
        "CO_CLI", "RIF", "Cliente", "LISTA_PRECIO", "CANAL",
        "Última venta", "Recencia (días)", "Venta USD 2026",
        "Activo 6 meses", "Activo 12 meses",
    ]
    rep = rep.set_index("CO_CLI")
    usd = resumen["col_usd"]

    a = rep.loc["A"]
    assert a["LISTA_PRECIO"] == "CLIENTES ESPECIALES" and a["CANAL"] == "TRADICIONAL"
    assert a["Última venta"] == date(2026, 8, 15)
    assert a["Recencia (días)"] == 16
    assert a["Activo 6 meses"] == "Sí" and a["Activo 12 meses"] == "Sí"
    assert round(a[usd], 2) == 1400.00      # 1000 + 500 - 100 ; la de 2025 no entra

    b = rep.loc["B"]
    assert b["Activo 6 meses"] == "No" and b["Activo 12 meses"] == "No"
    assert b["Recencia (días)"] == (CORTE - date(2025, 6, 1)).days
    assert round(b[usd], 2) == 0.00

    c = rep.loc["C"]
    assert pd.isna(c["Última venta"]) and pd.isna(c["Recencia (días)"])
    assert c["Activo 6 meses"] == "No" and c["Activo 12 meses"] == "No"

    d = rep.loc["D"]
    assert pd.isna(d["Última venta"])
    assert d["Activo 6 meses"] == "No"      # actividad = solo facturas
    assert round(d[usd], 2) == 50.00        # USD = todos los documentos

    e = rep.loc["E"]
    assert e["Activo 6 meses"] == "Sí" and e["Activo 12 meses"] == "Sí"
    assert round(e[usd], 2) == 300.00

    assert resumen["clientes"] == 5
    assert resumen["con_factura_historica"] == 3      # A, B, E
    assert resumen["activos_6m"] == 2                 # A, E
    assert resumen["activos_12m"] == 2                # A, E
    assert resumen["sin_factura_desde_2021"] == 2     # C, D
    assert round(resumen["total_usd_anio"], 2) == 1750.00   # A 1400 + D 50 + E 300

    print("OK: recencia, ventanas de actividad, LISTA_PRECIO/CANAL y suma USD correctas.")


if __name__ == "__main__":
    main()
