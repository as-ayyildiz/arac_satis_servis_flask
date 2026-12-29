from functools import wraps
from flask import session, redirect, url_for, flash


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def permission_required(perm_key):
    """Backend tarafında okuma/ekleme/güncelleme/silme yetkisi denetler."""
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if not session.get("logged_in"):
                return redirect(url_for("login"))
            if session.get("is_admin"):
                return view(*args, **kwargs)
            perms = session.get("perms", {})
            if not perms.get(perm_key):
                flash("Bu işlem için yetkiniz bulunmamaktadır.", "danger")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped_view
    return decorator


def role_required(*allowed_roles):
    """Belirli modüllere yalnızca ilgili rollerin (ve Admin'in) erişmesini sağlar."""
    normalized = {r.strip().lower() for r in allowed_roles}

    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if not session.get("logged_in"):
                return redirect(url_for("login"))
            if session.get("is_admin"):
                return view(*args, **kwargs)
            current_role = (session.get("role") or "").strip().lower()
            if current_role not in normalized:
                flash("Bu modül sizin görev rolünüze açık değildir.", "danger")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped_view
    return decorator


def admin_required(view):
    """Sadece Admin rolünün erişebileceği kritik işlemler içindir."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        if not session.get("is_admin"):
            flash("Bu sayfaya yalnızca Admin yetkisine sahip kullanıcılar erişebilir.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped_view
