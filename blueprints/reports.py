from datetime import date, datetime
from decimal import Decimal
import pyodbc
from flask import Blueprint, render_template, request, flash

from auth import login_required, permission_required
from db import get_connection
from export_utils import build_excel_response, build_csv_response

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")

REPORT_TABS = [
    ("arac_arama", "1. Araç Marka / Model Arama"),
    ("musteri_arama", "2. Müşteri Ad / Soyad Arama"),
    ("satis_tarih", "3. Tarih Aralığı Satış"),
    ("servis_gecmisi", "4. Servis Geçmişi"),
    ("stok_durumu", "5. Araç Stok Raporu"),
]


def _format_cell(val):
    if val is None:
        return "-"
    if isinstance(val, bool):
        return "Evet" if val else "Hayır"
    if isinstance(val, datetime):
        return val.strftime("%d.%m.%Y %H:%M")
    if isinstance(val, date):
        return val.strftime("%d.%m.%Y")
    if isinstance(val, Decimal):
        return f"{val:,.2f}"
    return val


def _run_report(tab, args):
    marka = (args.get("marka") or "").strip() or None
    model = (args.get("model") or "").strip() or None
    durum = (args.get("durum") or "").strip() or None
    ad = (args.get("ad") or "").strip() or None
    soyad = (args.get("soyad") or "").strip() or None
    tc = (args.get("tc") or "").strip() or None
    baslangic = (args.get("baslangic") or "").strip() or None
    bitis = (args.get("bitis") or "").strip() or None
    plaka = (args.get("plaka") or "").strip() or None
    saseno = (args.get("saseno") or "").strip() or None

    queries = {
        "arac_arama": (
            "EXEC dbo.sp_Rapor_AracMarkaModelAra @Marka=?, @Model=?, @Durum=?",
            (marka, model, durum),
            ["Şasi No", "Motor No", "Plaka", "Marka", "Model", "Yıl", "Motor", "Vites", "Renk", "Liste Fiyatı", "Durum"],
        ),
        "musteri_arama": (
            "EXEC dbo.sp_Rapor_MusteriAra @Ad=?, @Soyad=?, @Tc=?",
            (ad, soyad, tc),
            ["TC Kimlik", "Ad", "Soyad", "Adres", "Telefonlar", "Satış Adedi", "Servis Adedi"],
        ),
        "satis_tarih": (
            "EXEC dbo.sp_Rapor_TarihAraligiSatis @BaslangicTarihi=?, @BitisTarihi=?",
            (baslangic, bitis),
            ["Fatura No", "Satış Tarihi", "Marka", "Model", "Yıl", "Şasi No", "Müşteri TC", "Müşteri", "Satıcı", "Satış Fiyatı", "Ödenen"],
        ),
        "servis_gecmisi": (
            "EXEC dbo.sp_Rapor_ServisGecmisi @Plaka=?, @Saseno=?, @MusteriTc=?",
            (plaka, saseno, tc),
            ["Servis #", "Geliş", "Teslim", "Şasi No", "Plaka", "Model", "Müşteri", "Kabul Eden", "KM", "Garanti", "Şikâyet", "Hizmet ₺", "Parça ₺", "Toplam ₺", "Ödenen ₺"],
        ),
        "stok_durumu": (
            "EXEC dbo.sp_Rapor_AracStokDurumu @Marka=?",
            (marka,),
            ["Model ID", "Marka", "Model", "Yıl", "Vites", "Liste Fiyatı", "Toplam", "Stokta", "Rezerve", "Satılan", "Serviste"],
        ),
    }

    sql, params, headers = queries.get(tab, queries["arac_arama"])
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = [list(r) for r in cursor.fetchall()]
    finally:
        conn.close()
    return headers, rows


@reports_bp.route("/")
@login_required
@permission_required("read")
def index():
    tab = request.args.get("tab", "arac_arama")
    if tab not in dict(REPORT_TABS):
        tab = "arac_arama"

    try:
        headers, raw_rows = _run_report(tab, request.args)
        rows = [[_format_cell(c) for c in r] for r in raw_rows]
    except pyodbc.Error as exc:
        flash(f"Rapor çalıştırılamadı: {exc}", "danger")
        headers, rows = [], []

    return render_template(
        "reports.html",
        active_page="reports",
        tabs=REPORT_TABS,
        active_tab=tab,
        headers=headers,
        rows=rows,
        filters=request.args,
    )


@reports_bp.route("/export/<fmt>")
@login_required
@permission_required("read")
def export_report(fmt):
    tab = request.args.get("tab", "arac_arama")
    if tab not in dict(REPORT_TABS):
        tab = "arac_arama"

    headers, rows = _run_report(tab, request.args)
    if fmt == "xlsx":
        return build_excel_response(headers, rows, f"rapor_{tab}.xlsx", sheet_title=tab)
    return build_csv_response(headers, rows, f"rapor_{tab}.csv")
