import sqlite3

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.models import get_db_connection
from app.services import fetch_catalog_prices, sync_subscription_prices

main = Blueprint("main", __name__)


def _get_current_user_id():
    return session.get("user_id", 1)


def _calc_monthly(sub):
    if sub["period"] == "monthly":
        return sub["price"]
    if sub["period"] == "yearly":
        return sub["price"] / 12
    return sub["price"] * 4.33


# 1. Özet Paneli (Dashboard)
@main.route("/")
def index():
    conn = get_db_connection()
    user_id = _get_current_user_id()
    subscriptions = conn.execute(
        "SELECT * FROM abonelikler WHERE user_id = ? AND is_active = 1",
        (user_id,),
    ).fetchall()
    conn.close()

    monthly_total = sum(_calc_monthly(s) for s in subscriptions)
    return render_template(
        "index.html",
        subscriptions=subscriptions,
        monthly_total=monthly_total,
        yearly_total=monthly_total * 12,
        active_count=len(subscriptions),
    )


# 2. Giriş Yap
@main.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]
        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM kullanicilar WHERE email = ?",
            (email,),
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            flash("Başarıyla giriş yaptınız.", "success")
            return redirect(url_for("main.index"))
        flash("E-posta veya şifre hatalı.", "danger")
    return render_template("login.html")


# 3. Kayıt Ol
@main.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        conn = get_db_connection()
        try:
            conn.execute(
                "INSERT INTO kullanicilar (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            conn.commit()
            flash("Kayıt başarılı! Şimdi giriş yapabilirsiniz.", "success")
            return redirect(url_for("main.login"))
        except sqlite3.IntegrityError:
            flash("Bu e-posta adresi zaten kayıtlı.", "danger")
        finally:
            conn.close()
    return render_template("register.html")


@main.route("/logout")
def logout():
    session.clear()
    flash("Oturum kapatıldı.", "info")
    return redirect(url_for("main.index"))


# 4. Tüm Abonelikler
@main.route("/subscriptions")
def subscriptions():
    category = request.args.get("category", "")
    status = request.args.get("status", "all")
    conn = get_db_connection()
    query = "SELECT * FROM abonelikler WHERE user_id = ?"
    params = [_get_current_user_id()]
    if category:
        query += " AND category = ?"
        params.append(category)
    if status == "active":
        query += " AND is_active = 1"
    elif status == "passive":
        query += " AND is_active = 0"
    subs = conn.execute(query, params).fetchall()
    conn.close()
    return render_template(
        "subscriptions.html",
        subscriptions=subs,
        category=category,
        status=status,
    )


# 5. Yeni Abonelik Ekle
@main.route("/subscriptions/new", methods=["GET", "POST"])
@main.route("/subscriptions/add", methods=["GET", "POST"])
def add_subscription():
    if request.method == "POST":
        name = request.form["name"].strip()
        conn = get_db_connection()
        conn.execute(
            """
            INSERT INTO abonelikler
                (user_id, name, plan_code, price, currency, period, category, start_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _get_current_user_id(),
                name,
                request.form.get("plan_code", "").strip() or None,
                float(request.form["price"]),
                request.form.get("currency", "TRY"),
                request.form["period"],
                request.form["category"],
                request.form["start_date"],
            ),
        )
        conn.commit()
        conn.close()
        flash(f"{name} aboneliği eklendi.", "success")
        return redirect(url_for("main.subscriptions"))

    catalog = fetch_catalog_prices()
    return render_template("add_subscription.html", catalog=catalog)


# 6. Abonelik Detayı
@main.route("/subscriptions/<int:sub_id>")
def subscription_detail(sub_id):
    conn = get_db_connection()
    sub = conn.execute(
        "SELECT * FROM abonelikler WHERE id = ?",
        (sub_id,),
    ).fetchone()
    conn.close()
    if not sub:
        return "Abonelik bulunamadı", 404
    return render_template("subscription_detail.html", sub=sub)


# 7. Abonelik Düzenle
@main.route("/subscriptions/<int:sub_id>/edit", methods=["GET", "POST"])
def edit_subscription(sub_id):
    conn = get_db_connection()
    sub = conn.execute(
        "SELECT * FROM abonelikler WHERE id = ?",
        (sub_id,),
    ).fetchone()
    if not sub:
        conn.close()
        return "Abonelik bulunamadı", 404
    if request.method == "POST":
        conn.execute(
            """
            UPDATE abonelikler
            SET name = ?, price = ?, period = ?, category = ?, start_date = ?
            WHERE id = ?
            """,
            (
                request.form["name"].strip(),
                float(request.form["price"]),
                request.form["period"],
                request.form["category"],
                request.form["start_date"],
                sub_id,
            ),
        )
        conn.commit()
        conn.close()
        flash("Abonelik güncellendi.", "success")
        return redirect(url_for("main.subscription_detail", sub_id=sub_id))
    conn.close()
    return render_template("edit_subscription.html", sub=sub)


@main.route("/subscriptions/<int:sub_id>/toggle", methods=["POST"])
def toggle_subscription(sub_id):
    conn = get_db_connection()
    conn.execute(
        """
        UPDATE abonelikler
        SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END
        WHERE id = ?
        """,
        (sub_id,),
    )
    conn.commit()
    conn.close()
    flash("Abonelik durumu değiştirildi.", "info")
    return redirect(url_for("main.subscriptions"))


@main.route("/subscriptions/<int:sub_id>/delete", methods=["POST"])
def delete_subscription(sub_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM abonelikler WHERE id = ?", (sub_id,))
    conn.commit()
    conn.close()
    flash("Abonelik silindi.", "warning")
    return redirect(url_for("main.subscriptions"))


# 8. Yaklaşan Yenilemeler
@main.route("/upcoming")
def upcoming():
    conn = get_db_connection()
    subs = conn.execute(
        "SELECT * FROM abonelikler WHERE user_id = ? AND is_active = 1",
        (_get_current_user_id(),),
    ).fetchall()
    conn.close()
    return render_template("upcoming.html", subscriptions=subs)


# 9. Bütçe & Kategori Analizi
@main.route("/analytics", methods=["GET", "POST"])
def analytics():
    conn = get_db_connection()
    user_id = _get_current_user_id()
    if request.method == "POST":
        budget = float(request.form["monthly_budget"])
        conn.execute(
            "UPDATE kullanicilar SET monthly_budget = ? WHERE id = ?",
            (budget, user_id),
        )
        conn.commit()
        flash("Aylık bütçe limiti güncellendi.", "success")

    user = conn.execute(
        "SELECT * FROM kullanicilar WHERE id = ?",
        (user_id,),
    ).fetchone()
    subs = conn.execute(
        "SELECT * FROM abonelikler WHERE user_id = ? AND is_active = 1",
        (user_id,),
    ).fetchall()
    conn.close()

    category_totals = {}
    monthly_total = 0.0
    for s in subs:
        m = _calc_monthly(s)
        monthly_total += m
        category_totals[s["category"]] = category_totals.get(s["category"], 0.0) + m

    budget = user["monthly_budget"] if user else 0.0
    return render_template(
        "analytics.html",
        category_totals=category_totals,
        monthly_total=monthly_total,
        budget=budget,
    )


# 10. Profil & Bildirim Ayarları
@main.route("/profile", methods=["GET", "POST"])
def profile():
    conn = get_db_connection()
    user_id = _get_current_user_id()
    if request.method == "POST":
        email_notif = 1 if request.form.get("email_notifications") else 0
        days = int(request.form.get("notify_days_before", 7))
        conn.execute(
            """
            UPDATE kullanicilar
            SET email_notifications = ?, notify_days_before = ?
            WHERE id = ?
            """,
            (email_notif, days, user_id),
        )
        conn.commit()
        flash("Bildirim ayarları kaydedildi.", "success")

    user = conn.execute(
        "SELECT * FROM kullanicilar WHERE id = ?",
        (user_id,),
    ).fetchone()
    notifications = conn.execute(
        "SELECT * FROM bildirimler WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,),
    ).fetchall()
    conn.close()
    return render_template("profile.html", user=user, notifications=notifications)


# Fiyatları Kontrol Et (Zam Yakalama Servisi)
@main.route("/sync-prices", methods=["POST"])
def sync_prices():
    result = sync_subscription_prices(user_id=_get_current_user_id())
    if result["updated_count"] > 0:
        flash(
            f"{result['updated_count']} aboneliğinizde fiyat değişikliği yakalandı ve güncellendi! "
            "Detaylar için Profil & Bildirimler sayfasına bakın.",
            "warning",
        )
    else:
        flash("Katalog fiyatları kontrol edildi. Tüm abonelikleriniz güncel!", "info")
    return redirect(url_for("main.index"))
