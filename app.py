import os
import pyodbc
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash

from auth import login_required
from db import get_connection, fetch_one_dict, fetch_all_dicts
from blueprints.vehicles import vehicles_bp
from blueprints.customers import customers_bp
from blueprints.sales import sales_bp
from blueprints.service import service_bp
from blueprints.inventory import inventory_bp
from blueprints.reports import reports_bp
from blueprints.admin_ops import admin_bp

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "arac-satis-servis-gelistirme-anahtari")

app.register_blueprint(vehicles_bp)
app.register_blueprint(customers_bp)
app.register_blueprint(sales_bp)
app.register_blueprint(service_bp)
app.register_blueprint(inventory_bp)
app.register_blueprint(reports_bp)
app.register_blueprint(admin_bp)


@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        try:
            conn = get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT
                        k.kullaniciId, k.kullaniciadi, k.sifre, k.aktifMi, k.tcno,
                        p.ad, p.soyad, g.gorev,
                        g.okumaIzni, g.eklemeIzni, g.guncellemeIzni, g.silmeIzni
                    FROM dbo.KullaniciHesap k
                    INNER JOIN dbo.Personel p ON p.tcno = k.tcno
                    INNER JOIN dbo.GorevRol g ON g.gorevId = p.gorevId
                    WHERE k.kullaniciadi = ?
                    """,
                    (username,),
                )
                user = fetch_one_dict(cursor)
            finally:
                conn.close()
        except pyodbc.Error as exc:
            flash(f"Veritabanı bağlantı hatası: {exc}", "danger")
            return render_template("login.html")

        if not user or not check_password_hash(user["sifre"], password):
            flash("Kullanıcı adı veya şifre hatalı.", "danger")
            return render_template("login.html")

        if not user["aktifMi"]:
            flash("Bu kullanıcı hesabı pasif durumdadır. Yönetici ile iletişime geçin.", "warning")
            return render_template("login.html")

        session.clear()
        session["logged_in"] = True
        session["user_id"] = user["kullaniciId"]
        session["username"] = user["kullaniciadi"]
        session["tcno"] = user["tcno"]
        session["full_name"] = f"{user['ad']} {user['soyad']}"
        session["initials"] = f"{user['ad'][0]}{user['soyad'][0]}".upper()
        session["role"] = user["gorev"]
        session["is_admin"] = user["gorev"].strip().lower() == "admin"
        session["perms"] = {
            "read": bool(user["okumaIzni"]),
            "create": bool(user["eklemeIzni"]),
            "update": bool(user["guncellemeIzni"]),
            "delete": bool(user["silmeIzni"]),
        }
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM dbo.Arac) AS total_vehicles,
                (SELECT COUNT(*) FROM dbo.Arac WHERE durum = N'Stokta') AS stock_vehicles,
                (SELECT COUNT(*) FROM dbo.Musteri) AS total_customers,
                (SELECT COUNT(*) FROM dbo.Satis) AS total_sales,
                (SELECT COUNT(*) FROM dbo.Servis) AS total_services
            """
        )
        stats = fetch_one_dict(cursor)

        cursor.execute(
            """
            SELECT TOP 6 * FROM (
                SELECT
                    'satis' AS tur,
                    N'Araç Satışı · ' + s.faturaNo AS baslik,
                    am.marka + N' ' + am.model + N' — ' + mu.ad + N' ' + mu.soyad AS detay,
                    s.satisTarihi AS tarih,
                    N'Tamamlandı' AS durum
                FROM dbo.Satis s
                INNER JOIN dbo.Arac a       ON a.saseno   = s.saseno
                INNER JOIN dbo.AracModel am ON am.modelId = a.modelId
                INNER JOIN dbo.Musteri mu   ON mu.tc      = s.musteriTc
                UNION ALL
                SELECT
                    'servis' AS tur,
                    N'Servis #' + CAST(sv.servisId AS NVARCHAR(20)) AS baslik,
                    am.marka + N' ' + am.model + N' — ' + mu.ad + N' ' + mu.soyad AS detay,
                    sv.gelisTarihi AS tarih,
                    CASE WHEN sv.teslimTarihi IS NOT NULL THEN N'Tamamlandı' ELSE N'Devam ediyor' END AS durum
                FROM dbo.Servis sv
                INNER JOIN dbo.Arac a       ON a.saseno   = sv.saseno
                INNER JOIN dbo.AracModel am ON am.modelId = a.modelId
                INNER JOIN dbo.Musteri mu   ON mu.tc      = sv.musteriTc
            ) AS birlesik
            ORDER BY tarih DESC
            """
        )
        recent_items = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        stats=stats,
        recent_items=recent_items,
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
