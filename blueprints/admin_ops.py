import csv
import io
import os
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from openpyxl import load_workbook
from werkzeug.security import generate_password_hash
import pyodbc

from auth import login_required, admin_required, permission_required
from db import get_connection, fetch_all_dicts
from export_utils import build_excel_response, build_csv_response

admin_bp = Blueprint("admin_ops", __name__)


# ============================================================================
# 1. KULLANICI YÖNETİMİ VE YETKİLENDİRME (/users) - Sadece Admin
# ============================================================================

@admin_bp.route("/users")
@login_required
@admin_required
def users_index():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT k.kullaniciId, k.kullaniciadi, k.aktifMi, k.tcno,
                   p.ad, p.soyad, p.maas, g.gorevId, g.gorev
            FROM dbo.KullaniciHesap k
            INNER JOIN dbo.Personel p ON p.tcno = k.tcno
            INNER JOIN dbo.GorevRol g ON g.gorevId = p.gorevId
            ORDER BY g.gorevId, p.ad
            """
        )
        users = fetch_all_dicts(cursor)

        cursor.execute("SELECT gorevId, gorev, okumaIzni, eklemeIzni, guncellemeIzni, silmeIzni FROM dbo.GorevRol ORDER BY gorevId")
        roles = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template("users.html", active_page="users", users=users, roles=roles)


@admin_bp.route("/users/add", methods=["POST"])
@login_required
@admin_required
def add_user():
    tcno = request.form.get("tcno", "").strip()
    ad = request.form.get("ad", "").strip()
    soyad = request.form.get("soyad", "").strip()
    maas = request.form.get("maas", "35000").strip()
    adres = request.form.get("adres", "").strip() or None
    telno = request.form.get("telno", "").strip()
    gorev_id = int(request.form.get("gorevId", "2"))
    kullaniciadi = request.form.get("kullaniciadi", "").strip()
    sifre = request.form.get("sifre", "")
    uzmanlik = request.form.get("uzmanlikAlani", "Genel Bakım").strip()
    kota = request.form.get("kotabilgileri", "Aylık 3 Araç").strip()

    if len(sifre) < 4:
        flash("Şifre en az 4 karakter olmalıdır.", "warning")
        return redirect(url_for("admin_ops.users_index"))

    hashed = generate_password_hash(sifre)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT gorev FROM dbo.GorevRol WHERE gorevId = ?", (gorev_id,))
        role_row = cursor.fetchone()
        role_name = role_row[0].lower() if role_row else ""

        cursor.execute(
            """
            INSERT INTO dbo.Personel (tcno, ad, soyad, maas, adres, gorevId, yoneticiTcno)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (tcno, ad, soyad, float(maas), adres, gorev_id, session.get("tcno")),
        )
        if telno:
            cursor.execute("INSERT INTO dbo.PersonelTelefon (tcno, telno) VALUES (?, ?)", (tcno, telno))

        if "satış" in role_name or "satis" in role_name:
            cursor.execute("INSERT INTO dbo.SaticiDetay (tcno, kotabilgileri, primucreti) VALUES (?, ?, 5000)", (tcno, kota))
        elif "teknisyen" in role_name:
            cursor.execute("INSERT INTO dbo.TeknisyenDetay (tcno, uzmanlikAlani) VALUES (?, ?)", (tcno, uzmanlik))

        cursor.execute(
            "INSERT INTO dbo.KullaniciHesap (kullaniciadi, sifre, aktifMi, tcno) VALUES (?, ?, 1, ?)",
            (kullaniciadi, hashed, tcno),
        )
        conn.commit()
        flash(f"{kullaniciadi} kullanıcısı hashlenmiş şifreyle oluşturuldu.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Kullanıcı oluşturulamadı: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_ops.users_index"))


@admin_bp.route("/users/toggle/<int:kullanici_id>", methods=["POST"])
@login_required
@admin_required
def toggle_user(kullanici_id):
    if kullanici_id == session.get("user_id"):
        flash("Kendi aktif oturum hesabınızı pasif yapamazsınız.", "warning")
        return redirect(url_for("admin_ops.users_index"))

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE dbo.KullaniciHesap SET aktifMi = CASE WHEN aktifMi = 1 THEN 0 ELSE 1 END WHERE kullaniciId = ?", (kullanici_id,))
        conn.commit()
        flash("Kullanıcı hesap durumu güncellendi.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"İşlem başarısız: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_ops.users_index"))


@admin_bp.route("/users/roles/<int:gorev_id>", methods=["POST"])
@login_required
@admin_required
def update_role_perms(gorev_id):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT gorev FROM dbo.GorevRol WHERE gorevId = ?", (gorev_id,))
        row = cursor.fetchone()
        if row and row[0].strip().lower() == "admin":
            flash("Admin rolü her zaman tüm yetkilere sahip olmalıdır.", "info")
            return redirect(url_for("admin_ops.users_index"))

        okuma = 1 if request.form.get("okumaIzni") == "1" else 0
        ekleme = 1 if request.form.get("eklemeIzni") == "1" else 0
        guncelleme = 1 if request.form.get("guncellemeIzni") == "1" else 0
        silme = 1 if request.form.get("silmeIzni") == "1" else 0

        cursor.execute(
            """
            UPDATE dbo.GorevRol
            SET okumaIzni = ?, eklemeIzni = ?, guncellemeIzni = ?, silmeIzni = ?
            WHERE gorevId = ?
            """,
            (okuma, ekleme, guncelleme, silme, gorev_id),
        )
        conn.commit()
        flash("Rol yetkileri güncellendi.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"Yetki güncellenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_ops.users_index"))


# ============================================================================
# 2. VERİ İÇE / DIŞA AKTARMA (/data)
# ============================================================================

EXPORT_TABLES = {
    "araclar": (
        "SELECT a.saseno, a.motorNo, a.plaka, m.marka, m.model, m.yil, a.renk, a.durum, m.listeFiyati FROM dbo.Arac a INNER JOIN dbo.AracModel m ON m.modelId = a.modelId ORDER BY m.marka",
        ["Şasi No", "Motor No", "Plaka", "Marka", "Model", "Yıl", "Renk", "Durum", "Liste Fiyatı"],
    ),
    "musteriler": (
        "SELECT m.tc, m.ad, m.soyad, m.adres, ISNULL(STRING_AGG(mt.telno, ', '), '') AS tel FROM dbo.Musteri m LEFT JOIN dbo.MusteriTelefon mt ON mt.tc = m.tc GROUP BY m.tc, m.ad, m.soyad, m.adres",
        ["TC", "Ad", "Soyad", "Adres", "Telefonlar"],
    ),
    "yedek_parca": (
        "SELECT parcaKodu, parcaAdi, stokAdedi, birimFiyat FROM dbo.YedekParca ORDER BY parcaAdi",
        ["Parça Kodu", "Parça Adı", "Stok Adedi", "Birim Fiyat"],
    ),
}


def _read_uploaded_rows(file_storage):
    filename = (file_storage.filename or "").lower()
    raw = file_storage.read()
    if filename.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(raw), data_only=True)
        ws = wb.active
        all_rows = [[str(c).strip() if c is not None else "" for c in row] for row in ws.iter_rows(values_only=True)]
        return all_rows[1:] if len(all_rows) > 1 else []
    else:
        text = raw.decode("utf-8-sig", errors="replace")
        delimiter = ";" if ";" in text.splitlines()[0] else ","
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        all_rows = [row for row in reader if any(cell.strip() for cell in row)]
        return all_rows[1:] if len(all_rows) > 1 else []


@admin_bp.route("/data")
@login_required
@permission_required("read")
def data_index():
    return render_template("data_io.html", active_page="data")


@admin_bp.route("/data/import", methods=["POST"])
@login_required
@permission_required("create")
def import_data():
    target = request.form.get("target_table", "")
    uploaded = request.files.get("datafile")
    if not uploaded or not uploaded.filename:
        flash("Lütfen bir CSV, TXT veya Excel (.xlsx) dosyası seçin.", "warning")
        return redirect(url_for("admin_ops.data_index"))

    try:
        rows = _read_uploaded_rows(uploaded)
    except Exception as exc:
        flash(f"Dosya okunamadı: {exc}", "danger")
        return redirect(url_for("admin_ops.data_index"))

    if not rows:
        flash("Dosyada içe aktarılacak veri satırı bulunamadı.", "warning")
        return redirect(url_for("admin_ops.data_index"))

    conn = get_connection()
    inserted = 0
    try:
        cursor = conn.cursor()
        for row in rows:
            if target == "musteri" and len(row) >= 3:
                tc, ad, soyad = row[0].strip(), row[1].strip(), row[2].strip()
                adres = row[3].strip() if len(row) > 3 and row[3].strip() else None
                tel = row[4].strip() if len(row) > 4 else ""
                cursor.execute("INSERT INTO dbo.Musteri (tc, ad, soyad, adres) VALUES (?, ?, ?, ?)", (tc, ad, soyad, adres))
                if tel:
                    cursor.execute("INSERT INTO dbo.MusteriTelefon (tc, telno) VALUES (?, ?)", (tc, tel))
                inserted += 1
            elif target == "yedek_parca" and len(row) >= 4:
                kod, ad, stok, fiyat = row[0].strip().upper(), row[1].strip(), int(float(row[2])), float(row[3].replace(",", "."))
                cursor.execute("INSERT INTO dbo.YedekParca (parcaKodu, parcaAdi, stokAdedi, birimFiyat) VALUES (?, ?, ?, ?)", (kod, ad, stok, fiyat))
                inserted += 1
            elif target == "arac_model" and len(row) >= 6:
                marka, model, yil, motor, vites, fiyat = row[0].strip(), row[1].strip(), int(float(row[2])), row[3].strip(), row[4].strip(), float(row[5].replace(",", "."))
                cursor.execute("INSERT INTO dbo.AracModel (marka, model, yil, motor, vites, listeFiyati) VALUES (?, ?, ?, ?, ?, ?)", (marka, model, yil, motor, vites, fiyat))
                inserted += 1
        conn.commit()
        flash(f"{inserted} kayıt SQL Server veritabanına başarıyla eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"İçe aktarma hatası (işlem geri alındı): {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_ops.data_index"))


@admin_bp.route("/data/export/<table_key>/<fmt>")
@login_required
@permission_required("read")
def export_data(table_key, fmt):
    if table_key not in EXPORT_TABLES:
        flash("Geçersiz tablo seçimi.", "warning")
        return redirect(url_for("admin_ops.data_index"))

    sql, headers = EXPORT_TABLES[table_key]
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        rows = [list(r) for r in cursor.fetchall()]
    finally:
        conn.close()

    if fmt == "xlsx":
        return build_excel_response(headers, rows, f"{table_key}.xlsx", sheet_title=table_key)
    return build_csv_response(headers, rows, f"{table_key}.csv")


# ============================================================================
# 3. VERİTABANI YEDEKLEME VE GERİ YÜKLEME (/backup) - Sadece Admin
# ============================================================================

def _get_backup_dir(cursor):
    cursor.execute("SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS NVARCHAR(400))")
    path = cursor.fetchone()[0]
    return path.rstrip("\\/")


@admin_bp.route("/backup")
@login_required
@admin_required
def backup_index():
    conn = get_connection(database="master", autocommit=True)
    try:
        cursor = conn.cursor()
        backup_dir = _get_backup_dir(cursor)
        cursor.execute(
            """
            SELECT TOP 15
                bs.backup_finish_date AS tarih,
                bmf.physical_device_name AS dosyaYolu,
                CAST(bs.backup_size / 1024.0 / 1024.0 AS DECIMAL(10,2)) AS boyutMB
            FROM msdb.dbo.backupset bs
            INNER JOIN msdb.dbo.backupmediafamily bmf ON bmf.media_set_id = bs.media_set_id
            WHERE bs.database_name = N'AracSatisServisDB' AND bs.type = 'D'
            ORDER BY bs.backup_finish_date DESC
            """
        )
        backups = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template("backup.html", active_page="backup", backup_dir=backup_dir, backups=backups)


@admin_bp.route("/backup/create", methods=["POST"])
@login_required
@admin_required
def create_backup():
    conn = get_connection(database="master", autocommit=True)
    try:
        cursor = conn.cursor()
        backup_dir = _get_backup_dir(cursor)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        bak_path = os.path.join(backup_dir, f"AracSatisServisDB_{stamp}.bak")
        cursor.execute(
            "BACKUP DATABASE [AracSatisServisDB] TO DISK = ? WITH FORMAT, INIT, NAME = N'AracSatisServisDB Tam Yedek';",
            (bak_path,),
        )
        flash(f"Veritabanı yedeği alındı: {bak_path}", "success")
    except pyodbc.Error as exc:
        flash(f"Yedekleme hatası: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_ops.backup_index"))


@admin_bp.route("/backup/restore", methods=["POST"])
@login_required
@admin_required
def restore_backup():
    bak_path = request.form.get("bak_path", "").strip()
    if not bak_path.lower().endswith(".bak"):
        flash("Geçerli bir .bak yedek dosyası seçin.", "warning")
        return redirect(url_for("admin_ops.backup_index"))

    conn = get_connection(database="master", autocommit=True)
    try:
        cursor = conn.cursor()
        cursor.execute("ALTER DATABASE [AracSatisServisDB] SET SINGLE_USER WITH ROLLBACK IMMEDIATE;")
        try:
            cursor.execute("RESTORE DATABASE [AracSatisServisDB] FROM DISK = ? WITH REPLACE;", (bak_path,))
        finally:
            cursor.execute("ALTER DATABASE [AracSatisServisDB] SET MULTI_USER;")
        flash(f"Veritabanı şu yedekten başarıyla geri yüklendi: {bak_path}", "success")
    except pyodbc.Error as exc:
        flash(f"Geri yükleme hatası: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_ops.backup_index"))
