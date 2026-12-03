"""Informes completos y exportación de faltantes."""

import csv
import os
import tempfile
from pathlib import Path


def summary(result):
    return (
        ("Inicio del rango", result.start),
        ("Fin del rango", result.end),
        ("Facturas esperadas", result.expected if result.counts else None),
        ("Facturas encontradas dentro del rango", result.found),
        ("Facturas faltantes", result.missing_count if result.counts else None),
        ("Números duplicados", len(result.duplicates)),
        ("Líneas inválidas", len(result.invalid)),
        ("Números fuera del rango", len(result.outside)),
    )


def status(result):
    if not result.counts:
        return "No se encontraron archivos con nombres de factura válidos."
    if not result.missing_count:
        return "SECUENCIA COMPLETA. NO FALTAN FACTURAS"
    return f"Facturas faltantes: {result.missing_count}"


def missing_lines(result):
    for number in result.missing_numbers():
        yield f"{number}\n"


def full_text(result):
    yield f"RESUMEN DEL ANÁLISIS\n{status(result)}\n"
    for label, value in summary(result):
        yield f"{label}: {'—' if value is None else value}\n"
    yield "\nFACTURAS FALTANTES\n"
    yield from missing_lines(result)
    yield "\nDUPLICADOS\n"
    for number, count in result.duplicates.items():
        yield f"{number} ({count} apariciones)\n"
    yield "\nNÚMEROS FUERA DEL RANGO\n"
    for number in result.outside:
        yield f"{number} ({result.counts[number]} apariciones)\n"
    yield "\nARCHIVOS NO RECONOCIDOS\n"
    for index, entry, reason in result.invalid:
        yield f"Línea {index}: {entry} — {reason}\n"


def _spreadsheet_text(value):
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def csv_rows(result):
    yield ("Sección", "Concepto", "Valor", "Línea", "Entrada", "Motivo")
    yield ("Resumen", "Estado", status(result), "", "", "")
    for label, value in summary(result):
        yield ("Resumen", label, value, "", "", "")
    for number in result.missing_numbers():
        yield ("Faltantes", "Número", number, "", "", "")
    for number, count in result.duplicates.items():
        yield ("Duplicados", number, count, "", "", "")
    for number in result.outside:
        yield ("Fuera del rango", number, result.counts[number], "", "", "")
    for index, entry, reason in result.invalid:
        yield ("Archivos no reconocidos", "", "", index, _spreadsheet_text(entry), reason)


def export(result, destination, report_type, protected_source=None):
    destination = Path(destination)
    if destination.suffix.lower() == ".pdf":
        raise ValueError("El informe debe guardarse como TXT o CSV.")
    if protected_source and destination.exists() and destination.samefile(protected_source):
        raise ValueError("Selecciona un destino distinto del TXT importado.")
    temporary = None
    try:
        encoding = "utf-8-sig" if report_type == "csv" else "utf-8"
        with tempfile.NamedTemporaryFile(
            mode="w", encoding=encoding, newline="", dir=destination.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            if report_type == "csv":
                csv.writer(stream, delimiter=";").writerows(csv_rows(result))
            else:
                stream.writelines(missing_lines(result) if report_type == "missing" else full_text(result))
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
