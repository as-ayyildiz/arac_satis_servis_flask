from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pyodbc

from auth import login_required, permission_required
from db import get_connection, fetch_all_dicts

sales_bp = Blueprint("sales", __name__, url_prefix="/sales")


@sales_bp.route("/")
@login_required
@permission_required("read")
def index():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                s.faturaNo, s.satisTarihi, s.satisFiyati, s.saseno,
                am.marka, am.model, am.yil,
                mu.tc AS musteriTc, mu.ad + N' ' + mu.soyad AS musteriAdSoyad,
                p.ad + N' ' + p.soyad AS saticiAdSoyad,
                ISNULL((SELECT SUM(so.tutar) FROM dbo.SatisOdeme so WHERE so.faturaNo = s.faturaNo), 0) AS toplamOdenen
            FROM dbo.Satis s
            INNER JOIN dbo.Arac a       ON a.saseno   = s.saseno
            INNER JOIN dbo.AracModel am ON am.modelId = a.modelId
            INNER JOIN dbo.Musteri mu   ON mu.tc      = s.musteriTc
            INNER JOIN dbo.Personel p   ON p.tcno     = s.saticiTcno
            ORDER BY s.satisTarihi DESC
            """
        )
        sales = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT a.saseno, am.marka, am.model, am.yil, am.listeFiyati, a.renk
            FROM dbo.Arac a
            INNER JOIN dbo.AracModel am ON am.modelId = a.modelId
            WHERE a.durum IN (N'Stokta', N'Rezerve')
            ORDER BY am.marka, am.model
            """
        )
        available_vehicles = fetch_all_dicts(cursor)

        cursor.execute("SELECT tc, ad, soyad FROM dbo.Musteri ORDER BY ad, soyad")
        customers = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT sd.tcno, p.ad, p.soyad
            FROM dbo.SaticiDetay sd
            INNER JOIN dbo.Personel p ON p.tcno = sd.tcno
            ORDER BY p.ad, p.soyad
            """
        )
        sellers = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template(
        "sales.html",
        active_page="sales",
        sales=sales,
        available_vehicles=available_vehicles,
        customers=customers,
        sellers=sellers,
    )


@sales_bp.route("/add", methods=["POST"])
@login_required
@permission_required("create")
def add_sale():
    fatura_no = request.form.get("faturaNo", "").strip().upper()
    saseno = request.form.get("saseno", "").strip()
    musteri_tc = request.form.get("musteriTc", "").strip()
    satici_tc = request.form.get("saticiTcno", "").strip()
    satis_fiyati = request.form.get("satisFiyati", "").strip()
    odeme_tutari = request.form.get("odemeTutari", "").strip()
    odeme_turu = request.form.get("odemeTuru", "Havale/EFT").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        # Satis eklenince trg_Satis_AracDurumGuncelle aracın durumunu otomatik 'Satıldı' yapar
        cursor.execute(
            """
            INSERT INTO dbo.Satis (faturaNo, satisFiyati, saseno, saticiTcno, musteriTc)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fatura_no, float(satis_fiyati), saseno, satici_tc, musteri_tc),
        )
        if odeme_tutari and float(odeme_tutari) > 0:
            cursor.execute(
                """
                INSERT INTO dbo.SatisOdeme (tutar, odemeTuru, faturaNo, personelTcno)
                VALUES (?, ?, ?, ?)
                """,
                (float(odeme_tutari), odeme_turu, fatura_no, session.get("tcno")),
            )
        conn.commit()
        flash(f"{fatura_no} numaralı satış kaydedildi (araç durumu trigger ile Satıldı yapıldı).", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Satış oluşturulamadı: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("sales.index"))


@sales_bp.route("/payment/<fatura_no>", methods=["POST"])
@login_required
@permission_required("create")
def add_payment(fatura_no):
    tutar = request.form.get("tutar", "").strip()
    odeme_turu = request.form.get("odemeTuru", "Nakit").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO dbo.SatisOdeme (tutar, odemeTuru, faturaNo, personelTcno)
            VALUES (?, ?, ?, ?)
            """,
            (float(tutar), odeme_turu, fatura_no, session.get("tcno")),
        )
        conn.commit()
        flash(f"{fatura_no} faturasına ödeme eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Ödeme eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("sales.index"))
