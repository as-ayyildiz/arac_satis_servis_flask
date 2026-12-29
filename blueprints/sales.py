from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pyodbc

from auth import login_required, permission_required, role_required
from db import get_connection, fetch_all_dicts

sales_bp = Blueprint("sales", __name__, url_prefix="/sales")


@sales_bp.route("/")
@login_required
@role_required("Satış Danışmanı")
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
                ISNULL((SELECT TOP 1 so.odemeTuru FROM SatisOdeme so WHERE so.faturaNo = s.faturaNo ORDER BY so.odemeId DESC), N'-') AS odemeTuru,
                ISNULL((SELECT SUM(so.tutar) FROM SatisOdeme so WHERE so.faturaNo = s.faturaNo), 0) AS toplamOdenen
            FROM Satis s
            INNER JOIN Arac a       ON a.saseno   = s.saseno
            INNER JOIN AracModel am ON am.modelId = a.modelId
            INNER JOIN Musteri mu   ON mu.tc      = s.musteriTc
            INNER JOIN Personel p   ON p.tcno     = s.saticiTcno
            ORDER BY s.satisTarihi DESC
            """
        )
        sales = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT a.saseno, am.marka, am.model, am.yil, am.listeFiyati, a.renk
            FROM Arac a
            INNER JOIN AracModel am ON am.modelId = a.modelId
            WHERE a.durum IN (N'Stokta', N'Rezerve')
            ORDER BY am.marka, am.model
            """
        )
        available_vehicles = fetch_all_dicts(cursor)

        cursor.execute("SELECT tc, ad, soyad FROM Musteri ORDER BY ad, soyad")
        customers = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT sd.tcno, p.ad, p.soyad
            FROM SaticiDetay sd
            INNER JOIN Personel p ON p.tcno = sd.tcno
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
@role_required("Satış Danışmanı")
@permission_required("create")
def add_sale():
    fatura_no = request.form.get("faturaNo", "").strip().upper()
    saseno = request.form.get("saseno", "").strip()
    musteri_tc = request.form.get("musteriTc", "").strip()
    satici_tc = request.form.get("saticiTcno", "").strip()
    satis_fiyati = request.form.get("satisFiyati", "").strip()
    odeme_turu = request.form.get("odemeTuru", "Havale/EFT").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        fiyat = float(satis_fiyati)
        # Satis eklenince trg_Satis_AracDurumGuncelle aracın durumunu otomatik 'Satıldı' yapar
        cursor.execute(
            """
            INSERT INTO Satis (faturaNo, satisFiyati, saseno, saticiTcno, musteriTc)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fatura_no, fiyat, saseno, satici_tc, musteri_tc),
        )
        cursor.execute(
            """
            INSERT INTO SatisOdeme (tutar, odemeTuru, faturaNo, personelTcno)
            VALUES (?, ?, ?, ?)
            """,
            (fiyat, odeme_turu, fatura_no, session.get("tcno")),
        )
        conn.commit()
        flash(f"{fatura_no} numaralı satış ve {odeme_turu} ödemesi kaydedildi (araç durumu trigger ile Satıldı yapıldı).", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Satış oluşturulamadı: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("sales.index"))
