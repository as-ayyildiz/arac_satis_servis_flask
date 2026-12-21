import os
import pyodbc


def _pick_driver():
    """Sistemde kurulu uygun SQL Server ODBC sürücüsünü seçer."""
    preferred = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server",
    ]
    installed = set(pyodbc.drivers())
    for driver in preferred:
        if driver in installed:
            return driver
    return preferred[0]


def get_connection(database=None, autocommit=False):
    """SQL Server veritabanına yeni bir bağlantı (connection) döndürür."""
    server = os.environ.get("SQL_SERVER", "localhost")
    db_name = database or os.environ.get("SQL_DATABASE", "AracSatisServisDB")
    driver = os.environ.get("SQL_DRIVER") or _pick_driver()

    conn_str = (
        f"Driver={{{driver}}};"
        f"Server={server};"
        f"Database={db_name};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str, autocommit=autocommit)


def set_session_user(cursor, username):
    """SQL Server SESSION_CONTEXT içine aktif kullanıcı adını yazar (arşiv triggerları için)."""
    if username:
        cursor.execute("EXEC sp_set_session_context @key = N'kullaniciadi', @value = ?;", (username,))


def fetch_all_dicts(cursor):
    """Cursor sonucundaki tüm satırları sözlük (dict) listesine çevirir."""
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def fetch_one_dict(cursor):
    """Cursor sonucundaki tek satırı sözlük (dict) olarak döndürür."""
    row = cursor.fetchone()
    if row is None:
        return None
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))
