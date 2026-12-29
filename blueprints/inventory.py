from flask import Blueprint, render_template, request, redirect, url_for, flash
import pyodbc

from auth import login_required, permission_required, role_required
from db import get_connection, fetch_all_dicts

inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@inventory_bp.route("/")
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("read")
def index():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT parcaId, parcaKodu, parcaAdi, stokAdedi, birimFiyat FROM YedekParca ORDER BY parcaAdi")
        parts = fetch_all_dicts(cursor)

        cursor.execute("SELECT hizmetId, hizmetAdi, standartUcret FROM Hizmet ORDER BY hizmetAdi")
        services = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template("inventory.html", active_page="inventory", parts=parts, services=services)


@inventory_bp.route("/part/add", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("create")
def add_part():
    kod = request.form.get("parcaKodu", "").strip().upper()
    ad = request.form.get("parcaAdi", "").strip()
    stok = request.form.get("stokAdedi", "0").strip()
    fiyat = request.form.get("birimFiyat", "0").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO YedekParca (parcaKodu, parcaAdi, stokAdedi, birimFiyat) VALUES (?, ?, ?, ?)",
            (kod, ad, int(stok), float(fiyat)),
        )
        conn.commit()
        flash("Yedek parça eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Parça eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/part/update/<int:parca_id>", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("update")
def update_part(parca_id):
    stok = request.form.get("stokAdedi", "0").strip()
    fiyat = request.form.get("birimFiyat", "0").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE YedekParca SET stokAdedi = ?, birimFiyat = ? WHERE parcaId = ?",
            (int(stok), float(fiyat), parca_id),
        )
        conn.commit()
        flash("Parça stoğu/fiyatı güncellendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Parça güncellenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/hizmet/add", methods=["POST"])
@login_required
@role_required("Servis Danışmanı", "Teknisyen")
@permission_required("create")
def add_hizmet():
    ad = request.form.get("hizmetAdi", "").strip()
    ucret = request.form.get("standartUcret", "0").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Hizmet (hizmetAdi, standartUcret) VALUES (?, ?)", (ad, float(ucret)))
        conn.commit()
        flash("Yeni servis hizmeti eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Hizmet eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("inventory.index"))
