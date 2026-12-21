from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pyodbc

from auth import login_required, permission_required
from db import get_connection, fetch_all_dicts, set_session_user

vehicles_bp = Blueprint("vehicles", __name__, url_prefix="/vehicles")


@vehicles_bp.route("/")
@login_required
@permission_required("read")
def index():
    q = request.args.get("q", "").strip()
    durum = request.args.get("durum", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                a.saseno, a.motorNo, a.plaka, a.renk, a.durum, a.modelId,
                m.marka, m.model, m.yil, m.motor, m.vites, m.listeFiyati
            FROM dbo.Arac a
            INNER JOIN dbo.AracModel m ON m.modelId = a.modelId
            WHERE (? = '' OR m.marka LIKE N'%' + ? + N'%' OR m.model LIKE N'%' + ? + N'%' OR a.saseno LIKE '%' + ? + '%' OR ISNULL(a.plaka, '') LIKE '%' + ? + '%')
              AND (? = '' OR a.durum = ?)
            ORDER BY m.marka, m.model, a.saseno
            """,
            (q, q, q, q, q, durum, durum),
        )
        vehicles = fetch_all_dicts(cursor)

        cursor.execute("SELECT modelId, marka, model, yil, motor, vites, listeFiyati FROM dbo.AracModel ORDER BY marka, model, yil DESC")
        models = fetch_all_dicts(cursor)

        cursor.execute(
            """
            SELECT TOP 20 sa.arsivId, sa.saseno, sa.motorNo, sa.plaka, sa.renk, sa.durum, sa.silinmeTarihi, sa.silenKullanici,
                   m.marka, m.model
            FROM dbo.SilinenArac sa
            LEFT JOIN dbo.AracModel m ON m.modelId = sa.modelId
            ORDER BY sa.silinmeTarihi DESC
            """
        )
        archived = fetch_all_dicts(cursor)
    finally:
        conn.close()

    return render_template(
        "vehicles.html",
        active_page="vehicles",
        vehicles=vehicles,
        models=models,
        archived=archived,
        q=q,
        durum=durum,
    )


@vehicles_bp.route("/model/add", methods=["POST"])
@login_required
@permission_required("create")
def add_model():
    marka = request.form.get("marka", "").strip()
    model = request.form.get("model", "").strip()
    yil = request.form.get("yil", "").strip()
    motor = request.form.get("motor", "").strip()
    vites = request.form.get("vites", "").strip()
    liste_fiyati = request.form.get("listeFiyati", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO dbo.AracModel (marka, model, yil, motor, vites, listeFiyati)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (marka, model, int(yil), motor, vites, float(liste_fiyati)),
        )
        conn.commit()
        flash("Yeni araç modeli eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Model eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("vehicles.index"))


@vehicles_bp.route("/add", methods=["POST"])
@login_required
@permission_required("create")
def add_vehicle():
    saseno = request.form.get("saseno", "").strip().upper()
    motor_no = request.form.get("motorNo", "").strip().upper()
    plaka = request.form.get("plaka", "").strip().upper() or None
    renk = request.form.get("renk", "").strip()
    durum = request.form.get("durum", "Stokta").strip()
    model_id = request.form.get("modelId", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO dbo.Arac (saseno, motorNo, plaka, renk, durum, modelId)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (saseno, motor_no, plaka, renk, durum, int(model_id)),
        )
        conn.commit()
        flash("Yeni araç envantere eklendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Araç eklenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("vehicles.index"))


@vehicles_bp.route("/update/<saseno>", methods=["POST"])
@login_required
@permission_required("update")
def update_vehicle(saseno):
    motor_no = request.form.get("motorNo", "").strip().upper()
    plaka = request.form.get("plaka", "").strip().upper() or None
    renk = request.form.get("renk", "").strip()
    durum = request.form.get("durum", "Stokta").strip()
    model_id = request.form.get("modelId", "").strip()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE dbo.Arac
            SET motorNo = ?, plaka = ?, renk = ?, durum = ?, modelId = ?
            WHERE saseno = ?
            """,
            (motor_no, plaka, renk, durum, int(model_id), saseno),
        )
        conn.commit()
        flash(f"{saseno} şasi numaralı araç güncellendi.", "success")
    except (pyodbc.Error, ValueError) as exc:
        conn.rollback()
        flash(f"Araç güncellenemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("vehicles.index"))


@vehicles_bp.route("/delete/<saseno>", methods=["POST"])
@login_required
@permission_required("delete")
def delete_vehicle(saseno):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        set_session_user(cursor, session.get("username"))
        cursor.execute("DELETE FROM dbo.Arac WHERE saseno = ?", (saseno,))
        conn.commit()
        flash(f"{saseno} şasi numaralı araç silindi ve SilinenArac tablosuna arşivlendi.", "success")
    except pyodbc.Error as exc:
        conn.rollback()
        flash(f"Araç silinemedi: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("vehicles.index"))
