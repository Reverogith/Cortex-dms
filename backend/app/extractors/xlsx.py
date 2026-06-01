"""Extraktor für Excel-Tabellen (.xlsx) via openpyxl."""

from __future__ import annotations

import io


def extract(data: bytes, **_) -> str:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheets = []
        for sheet in wb.worksheets:
            rows = []
            for row in sheet.iter_rows(values_only=True):
                cells = [str(c) if c is not None else "" for c in row]
                if any(c.strip() for c in cells):
                    rows.append(" | ".join(cells))
            if rows:
                sheets.append(f"[Tabelle: {sheet.title}]\n" + "\n".join(rows))
        wb.close()
        return "\n\n".join(sheets).strip()
    except Exception as e:
        return f"[XLSX-Extraktion fehlgeschlagen: {e}]"
