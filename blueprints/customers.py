from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pyodbc

from auth import login_required, permission_required
from db import get_connection, fetch_all_dicts, set_session_user

customers_bp = Blueprint("customers", __name__, url_prefix="/customers")


@customers_bp.route("/")
@login_required
@permission_required("read")
def index():
    q = request.args.get("q", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                m.tc, m.ad, m.soyad, m.adres,
                ISNULL(STRING_AGG(mt.telno, ', '), '') AS telefonlar
            FROM dbo.Musteri m
            LEFT JOIN dbo.MusteriTelefon mt ON mt.tc = m.tc
            WHERE (? = '' OR m.tc LIKE '%' + ? + '%' OR m.ad LIKE N'%' + ? + N'%' OR m.soyad LIKE N'%' + ? + N'%')
            GROUP BY m.tc, m.ad, m.soyad, m.adres
            ORDER BY m.ad, m.soyad
            """,
            (q, q, q, q),
        )
        customers = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT TOP 20 arsivId, tc, ad, soyad, adres, silinmeTarihi, silenKullanici
            FROM dbo.SilinenMusteri
            ORDER BY silinmeTarihi DESC
            """
        )
        archived = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template(
        "customers.html",
        active_page="customers",
        customers=customers,
        archived=archived,
        q=q,
    )


@customers_bp.route("/add", methods=["POST"])
@login_required
@permission_required("create")
def add_customer():
    tc = request.form.get("tc", "").strip()
    ad = request.form.get("ad", "").strip()
    soyad = request.form.get("soyad", "").strip()
    adres = request.form.get("adres", "").strip() or None
    telno = request.form.get("telno", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO dbo.Musteri (tc, ad, soyad, adres) VALUES (?, ?, ?, ?)",
            (tc, ad, soyad, adres),
        )
        if telno:
            cursor.execute(
                "INSERT INTO dbo.MusteriTelefon (tc, telno) VALUES (?, ?)",
                (tc, telno),
            )
        conn.commit()
        flash("Yeni müşteri kaydı oluşturuldu.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"Müşteri eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("customers.index"))


@customers_bp.route("/update/<tc>", methods=["POST"])
@login_required
@permission_required("update")
def update_customer(tc):
    ad = request.form.get("ad", "").strip()
    soyad = request.form.get("soyad", "").strip()
    adres = request.form.get("adres", "").strip() or None
    yeni_telno = request.form.get("yeniTelno", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE dbo.Musteri SET ad = ?, soyad = ?, adres = ? WHERE tc = ?",
            (ad, soyad, adres, tc),
        )
        if yeni_telno:
            cursor.execute(
                """
                IF NOT EXISTS (SELECT 1 FROM dbo.MusteriTelefon WHERE tc = ? AND telno = ?)
                    INSERT INTO dbo.MusteriTelefon (tc, telno) VALUES (?, ?)
                """,
                (tc, yeni_telno, tc, yeni_telno),
            )
        conn.commit()
        flash("Müşteri bilgileri güncellendi.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"Müşteri güncellenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("customers.index"))


@customers_bp.route("/delete/<tc>", methods=["POST"])
@login_required
@permission_required("delete")
def delete_customer(tc):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        set_session_user(cursor, session.get("username"))
        cursor.execute("DELETE FROM dbo.Musteri WHERE tc = ?", (tc,))
        conn.commit()
        flash(f"{tc} TC numaralı müşteri silindi ve SilinenMusteri tablosuna arşivlendi.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"Müşteri silinemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("customers.index"))
