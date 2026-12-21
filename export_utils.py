import csv
import io
from datetime import date, datetime
from decimal import Decimal
from flask import send_file
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def _normalize_cell(val):
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.strftime("%d.%m.%Y %H:%M")
    if isinstance(val, date):
        return val.strftime("%d.%m.%Y")
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, bool):
        return "Evet" if val else "Hayır"
    return val


def build_excel_response(headers, rows, filename, sheet_title="Rapor"):
    """Verilen başlık ve satır listesinden .xlsx indirme yanıtı üretir."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]

    header_fill = PatternFill(start_color="17243A", end_color="17243A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws.append([_normalize_cell(v) for v in row])

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(
        buf,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def build_csv_response(headers, rows, filename):
    """UTF-8 BOM destekli CSV indirme yanıtı üretir (Excel ile Türkçe uyumlu)."""
    text_buf = io.StringIO()
    writer = csv.writer(text_buf, delimiter=";")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_normalize_cell(v) for v in row])

    byte_buf = io.BytesIO(("\ufeff" + text_buf.getvalue()).encode("utf-8"))
    byte_buf.seek(0)
    return send_file(
        byte_buf,
        as_attachment=True,
        download_name=filename,
        mimetype="text/csv; charset=utf-8",
    )
