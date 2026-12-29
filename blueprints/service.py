from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pyodbc

from auth import login_required, permission_required, role_required
from db import get_connection, fetch_all_dicts, fetch_one_dict

service_bp = Blueprint("service", __name__, url_prefix="/service")


@service_bp.route("/")
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("read")
def index():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                sv.servisId, sv.gelisTarihi, sv.teslimTarihi, sv.sikayetNotu,
                sv.garantiKapsamindaMi, sv.girisKilometresi,
                a.saseno, a.plaka, am.marka, am.model,
                mu.ad + N' ' + mu.soyad AS musteriAdSoyad,
                ISNULL((SELECT SUM(uygulananUcret) FROM ServisHizmetDetay sh WHERE sh.servisId = sv.servisId), 0) AS hizmetToplam,
                ISNULL((SELECT SUM(birimSatisFiyati * adet) FROM ServisParcaDetay sp WHERE sp.servisId = sv.servisId), 0) AS parcaToplam,
                ISNULL((SELECT SUM(tutar) FROM ServisOdeme so WHERE so.servisId = sv.servisId), 0) AS odenenToplam
            FROM Servis sv
            INNER JOIN Arac a       ON a.saseno   = sv.saseno
            INNER JOIN AracModel am ON am.modelId = a.modelId
            INNER JOIN Musteri mu   ON mu.tc      = sv.musteriTc
            ORDER BY sv.gelisTarihi DESC
            """
        )
        services = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT a.saseno, a.plaka, am.marka, am.model
            FROM Arac a
            INNER JOIN AracModel am ON am.modelId = a.modelId
            WHERE a.durum IN (N'Satıldı', N'Serviste')
            ORDER BY am.marka, am.model
            """
        )
        vehicles = fetch_all_dicts(cursor)

        cursor.execute("SELECT tc, ad, soyad FROM Musteri ORDER BY ad, soyad")
        customers = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template(
        "service.html",
        active_page="service",
        services=services,
        vehicles=vehicles,
        customers=customers,
    )


@service_bp.route("/add", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("create")
def add_service():
    saseno = request.form.get("saseno", "").strip()
    musteri_tc = request.form.get("musteriTc", "").strip()
    sikayet = request.form.get("sikayetNotu", "").strip()
    ekspertiz = request.form.get("hasarEkspertizNotu", "").strip() or None
    km = request.form.get("girisKilometresi", "0").strip()
    garanti = 1 if request.form.get("garantiKapsamindaMi") == "1" else 0

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT durum FROM Arac WHERE saseno = ?", (saseno,))
        row = cursor.fetchone()
        if not row or row[0] not in ("Satıldı", "Serviste"):
            flash("Yalnızca satılmış araçlar için servis kabulü açılabilir.", "warning")
            return redirect(url_for("service.index"))

        cursor.execute(
            """
            INSERT INTO Servis
                (sikayetNotu, hasarEkspertizNotu, garantiKapsamindaMi, girisKilometresi, saseno, musteriTc, kabulEdenTcno)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (sikayet, ekspertiz, garanti, int(km), saseno, musteri_tc, session.get("tcno")),
        )
        conn.commit()
        flash("Servis kabul kaydı oluşturuldu.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Servis kaydı oluşturulamadı: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("service.index"))


@service_bp.route("/<int:servis_id>")
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("read")
def detail(servis_id):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                sv.*, a.plaka, am.marka, am.model,
                mu.ad + N' ' + mu.soyad AS musteriAdSoyad,
                p.ad + N' ' + p.soyad AS kabulEdenAdSoyad
            FROM Servis sv
            INNER JOIN Arac a       ON a.saseno   = sv.saseno
            INNER JOIN AracModel am ON am.modelId = a.modelId
            INNER JOIN Musteri mu   ON mu.tc      = sv.musteriTc
            INNER JOIN Personel p   ON p.tcno     = sv.kabulEdenTcno
            WHERE sv.servisId = ?
            """,
            (servis_id,),
        )
        srv = fetch_one_dict(cursor)
        if not srv:
            flash("Servis kaydı bulunamadı.", "warning")
            return redirect(url_for("service.index"))

        cursor.execute(
            """
            SELECT sh.hizmetId, h.hizmetAdi, sh.uygulananUcret, p.ad + N' ' + p.soyad AS teknisyenAdSoyad
            FROM ServisHizmetDetay sh
            INNER JOIN Hizmet h   ON h.hizmetId = sh.hizmetId
            INNER JOIN Personel p ON p.tcno     = sh.teknisyenTcno
            WHERE sh.servisId = ?
            """,
            (servis_id,),
        )
        applied_services = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT sp.parcaId, yp.parcaKodu, yp.parcaAdi, sp.birimSatisFiyati, sp.adet,
                   (sp.birimSatisFiyati * sp.adet) AS araToplam
            FROM ServisParcaDetay sp
            INNER JOIN YedekParca yp ON yp.parcaId = sp.parcaId
            WHERE sp.servisId = ?
            """,
            (servis_id,),
        )
        used_parts = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT so.odemeId, so.odemeTarihi, so.tutar, so.odemeTuru, p.ad + N' ' + p.soyad AS personelAdSoyad
            FROM ServisOdeme so
            INNER JOIN Personel p ON p.tcno = so.personelTcno
            WHERE so.servisId = ?
            ORDER BY so.odemeTarihi DESC
            """,
            (servis_id,),
        )
        payments = fetch_all_dicts(cursor)

        cursor.execute("SELECT hizmetId, hizmetAdi, standartUcret FROM Hizmet ORDER BY hizmetAdi")
        all_hizmet = fetch_all_dicts(cursor)

        cursor.execute("SELECT parcaId, parcaKodu, parcaAdi, stokAdedi, birimFiyat FROM YedekParca ORDER BY parcaAdi")
        all_parts = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT td.tcno, p.ad, p.soyad, td.uzmanlikAlani
            FROM TeknisyenDetay td
            INNER JOIN Personel p ON p.tcno = td.tcno
            ORDER BY p.ad, p.soyad
            """
        )
        technicians = fetch_all_dicts(cursor)
    finally:
        conn.close()

    total_service = sum(float(x["uygulananUcret"]) for x in applied_services)
    total_parts = sum(float(x["araToplam"]) for x in used_parts)
    total_paid = sum(float(x["tutar"]) for x in payments)

    return render_template(
        "service_detail.html",
        active_page="service",
        srv=srv,
        applied_services=applied_services,
        used_parts=used_parts,
        payments=payments,
        all_hizmet=all_hizmet,
        all_parts=all_parts,
        technicians=technicians,
        total_cost=total_service + total_parts,
        total_paid=total_paid,
    )


@service_bp.route("/<int:servis_id>/add-hizmet", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("create")
def add_hizmet(servis_id):
    hizmet_id = request.form.get("hizmetId", "").strip()
    teknisyen_tc = request.form.get("teknisyenTcno", "").strip()
    ucret = request.form.get("uygulananUcret", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO ServisHizmetDetay (servisId, hizmetId, uygulananUcret, teknisyenTcno)
            VALUES (?, ?, ?, ?)
            """,
            (servis_id, int(hizmet_id), float(ucret), teknisyen_tc),
        )
        conn.commit()
        flash("Servise hizmet eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Hizmet eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("service.detail", servis_id=servis_id))


@service_bp.route("/<int:servis_id>/add-part", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("create")
def add_part(servis_id):
    parca_id = request.form.get("parcaId", "").strip()
    adet = request.form.get("adet", "1").strip()
    fiyat = request.form.get("birimSatisFiyati", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        # ServisParcaDetay eklenince trg_ServisParca_StokKontrol stok kontrolü ve düşümü yapar
        cursor.execute(
            """
            INSERT INTO ServisParcaDetay (servisId, parcaId, birimSatisFiyati, adet)
            VALUES (?, ?, ?, ?)
            """,
            (servis_id, int(parca_id), float(fiyat), int(adet)),
        )
        conn.commit()
        flash("Yedek parça eklendi ve stok adedi trigger ile güncellendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Parça eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("service.detail", servis_id=servis_id))


@service_bp.route("/<int:servis_id>/payment", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("create")
def add_payment(servis_id):
    tutar = request.form.get("tutar", "").strip()
    odeme_turu = request.form.get("odemeTuru", "Nakit").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO ServisOdeme (tutar, odemeTuru, servisId, personelTcno)
            VALUES (?, ?, ?, ?)
            """,
            (float(tutar), odeme_turu, servis_id, session.get("tcno")),
        )
        conn.commit()
        flash("Servis ödemesi kaydedildi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Ödeme eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("service.detail", servis_id=servis_id))


@service_bp.route("/<int:servis_id>/deliver", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("update")
def deliver(servis_id):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE Servis SET teslimTarihi = GETDATE() WHERE servisId = ?", (servis_id,))
        conn.commit()
        flash("Servis kaydı teslim edildi olarak işaretlendi.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"İşlem başarısız: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("service.detail", servis_id=servis_id))
