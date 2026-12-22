from datetime import date, datetime, timedelta
from calendar import monthrange
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from app.models import get_db_connection
import json
import os
import time
from urllib.request import urlopen

main = Blueprint("main", __name__)

CATALOG = [
    {
        "plan_code": "NETFLIX_STD",
        "name": "Netflix Standart",
        "price": 229.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Eğlence",
    },
    {
        "plan_code": "SPOTIFY_IND",
        "name": "Spotify Bireysel",
        "price": 59.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Müzik",
    },
    {
        "plan_code": "YOUTUBE_PREM",
        "name": "YouTube Premium",
        "price": 79.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Eğlence",
    },
    {
        "plan_code": "AMAZON_PRIME",
        "name": "Amazon Prime",
        "price": 49.90,
        "currency": "TRY",
        "period": "monthly",
        "category": "Alışveriş",
    },
    {
        "plan_code": "CHATGPT_PLUS",
        "name": "ChatGPT Plus",
        "price": 720.00,
        "currency": "TRY",
        "period": "monthly",
        "category": "Yapay Zeka",
    },
    {
        "plan_code": "ICLOUD_200",
        "name": "iCloud+ 200 GB",
        "price": 129.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Diğer",
    },
]

CURRENCY_RATES_TO_TRY = {
    "TRY": 1.0,
    "USD": 36.0,
    "EUR": 39.0,
}

_RATE_CACHE = {"rates": None, "fetched_at": 0.0}
_RATE_CACHE_TTL = 600  # 10 dakika önbellek


def _get_live_currency_rates():
    now = time.time()
    if _RATE_CACHE["rates"] and (now - _RATE_CACHE["fetched_at"]) < _RATE_CACHE_TTL:
        return _RATE_CACHE["rates"]

    rates = dict(CURRENCY_RATES_TO_TRY)
    try:
        url = "https://api.frankfurter.app/latest?from=TRY&to=USD,EUR"
        with urlopen(url, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        api_rates = data.get("rates", {})
        if api_rates.get("USD"):
            rates["USD"] = round(1.0 / float(api_rates["USD"]), 4)
        if api_rates.get("EUR"):
            rates["EUR"] = round(1.0 / float(api_rates["EUR"]), 4)
        _RATE_CACHE["rates"] = rates
        _RATE_CACHE["fetched_at"] = now
    except Exception:
        pass
    return rates


def _fetch_external_catalog(json_url):
    if not json_url:
        return CATALOG, False
    try:
        with urlopen(json_url, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list) and all(
            isinstance(item, dict) and "plan_code" in item and "price" in item
            for item in data
        ):
            return data, True
    except Exception:
        pass
    return CATALOG, False


def _to_monthly_try(price, period, currency="TRY"):
    live_rates = _get_live_currency_rates()
    rate = live_rates.get((currency or "TRY").upper(), 1.0)
    amount_try = float(price) * rate
    if period == "yearly":
        return amount_try / 12.0
    if period == "weekly":
        return amount_try * 52.0 / 12.0
    return amount_try


def _next_renewal_date(start_date_str, period, today=None):
    today = today or date.today()
    try:
        current = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None

    while current < today:
        if period == "weekly":
            current += timedelta(days=7)
        elif period == "yearly":
            year = current.year + 1
            day = min(current.day, monthrange(year, current.month)[1])
            current = date(year, current.month, day)
        else:
            month = current.month + 1
            year = current.year
            if month > 12:
                month = 1
                year += 1
            day = min(current.day, monthrange(year, month)[1])
            current = date(year, month, day)
    return current


def _get_current_user_id(conn):
    user_id = session.get("user_id")
    if user_id:
        row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if row:
            return row["id"]

    # Oturum açılmamışsa varsayılan yerel kullanıcıyı kullan
    row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
    if row:
        return row["id"]

    cursor = conn.execute(
        """
        INSERT INTO users (name, email, password_hash, monthly_budget, email_notifications, notify_days_before)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("Misafir Kullanıcı", "misafir@yerel.local", generate_password_hash("misafir123"), 1500.0, 1, 7),
    )
    conn.commit()
    return cursor.lastrowid


@main.route("/")
def index():
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)
    subscriptions = conn.execute(
        "SELECT * FROM subscriptions WHERE user_id = ? AND is_active = 1 ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    conn.close()

    monthly_total = sum(
        _to_monthly_try(sub["price"], sub["period"], sub["currency"])
        for sub in subscriptions
    )
    yearly_total = monthly_total * 12.0
    active_count = len(subscriptions)

    return render_template(
        "index.html",
        subscriptions=subscriptions,
        monthly_total=monthly_total,
        yearly_total=yearly_total,
        active_count=active_count,
    )


@main.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            flash("Hoş geldiniz, giriş yapıldı.", "success")
            return redirect(url_for("main.index"))

        flash("E-posta veya şifre hatalı.", "danger")

    return render_template("login.html")


@main.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Lütfen tüm alanları doldurun.", "warning")
            return render_template("register.html")

        conn = get_db_connection()
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.close()
            flash("Bu e-posta adresi zaten kayıtlı.", "danger")
            return render_template("register.html")

        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()

        session["user_id"] = user_id
        session["user_name"] = name
        flash("Hesabınız oluşturuldu.", "success")
        return redirect(url_for("main.index"))

    return render_template("register.html")


@main.route("/logout")
def logout():
    session.clear()
    flash("Oturumunuz kapatıldı.", "info")
    return redirect(url_for("main.index"))


@main.route("/subscriptions")
def subscriptions():
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "all").strip()

    conn = get_db_connection()
    user_id = _get_current_user_id(conn)

    query = "SELECT * FROM subscriptions WHERE user_id = ?"
    params = [user_id]

    if category:
        query += " AND category = ?"
        params.append(category)

    if status == "active":
        query += " AND is_active = 1"
    elif status == "passive":
        query += " AND is_active = 0"

    query += " ORDER BY is_active DESC, id DESC"
    subs = conn.execute(query, params).fetchall()
    conn.close()

    return render_template(
        "subscriptions.html",
        subscriptions=subs,
        category=category,
        status=status,
    )


@main.route("/subscriptions/add", methods=["GET", "POST"])
def add_subscription():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        plan_code = request.form.get("plan_code", "").strip() or None
        currency = request.form.get("currency", "TRY").strip() or "TRY"
        period = request.form.get("period", "monthly").strip()
        category = request.form.get("category", "Diğer").strip() or "Diğer"
        start_date = request.form.get("start_date", "").strip()

        try:
            price = float(request.form.get("price", ""))
        except ValueError:
            flash("Geçerli bir tutar girin.", "danger")
            return render_template("add_subscription.html", catalog=CATALOG)

        if not name or not start_date or price < 0 or period not in ("weekly", "monthly", "yearly"):
            flash("Lütfen tüm alanları geçerli değerlerle doldurun.", "danger")
            return render_template("add_subscription.html", catalog=CATALOG)

        conn = get_db_connection()
        user_id = _get_current_user_id(conn)
        conn.execute(
            """
            INSERT INTO subscriptions (user_id, name, plan_code, price, currency, period, category, start_date, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (user_id, name, plan_code, price, currency, period, category, start_date),
        )
        conn.commit()
        conn.close()

        flash(f"{name} aboneliği eklendi.", "success")
        return redirect(url_for("main.subscriptions"))

    return render_template("add_subscription.html", catalog=CATALOG)


@main.route("/subscriptions/<int:sub_id>")
def subscription_detail(sub_id):
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)
    sub = conn.execute(
        "SELECT * FROM subscriptions WHERE id = ? AND user_id = ?",
        (sub_id, user_id),
    ).fetchone()
    conn.close()

    if not sub:
        abort(404)

    return render_template("subscription_detail.html", sub=sub)


@main.route("/subscriptions/<int:sub_id>/edit", methods=["GET", "POST"])
def edit_subscription(sub_id):
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)
    sub = conn.execute(
        "SELECT * FROM subscriptions WHERE id = ? AND user_id = ?",
        (sub_id, user_id),
    ).fetchone()

    if not sub:
        conn.close()
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        period = request.form.get("period", "monthly").strip()
        category = request.form.get("category", "Diğer").strip() or "Diğer"
        start_date = request.form.get("start_date", "").strip()

        try:
            price = float(request.form.get("price", ""))
        except ValueError:
            conn.close()
            flash("Geçerli bir tutar girin.", "danger")
            return render_template("edit_subscription.html", sub=sub)

        if not name or not start_date or price < 0 or period not in ("weekly", "monthly", "yearly"):
            conn.close()
            flash("Lütfen geçerli değerler girin.", "danger")
            return render_template("edit_subscription.html", sub=sub)

        conn.execute(
            """
            UPDATE subscriptions
            SET name = ?, price = ?, period = ?, category = ?, start_date = ?
            WHERE id = ? AND user_id = ?
            """,
            (name, price, period, category, start_date, sub_id, user_id),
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
    user_id = _get_current_user_id(conn)
    sub = conn.execute(
        "SELECT id, is_active FROM subscriptions WHERE id = ? AND user_id = ?",
        (sub_id, user_id),
    ).fetchone()

    if sub:
        new_state = 0 if sub["is_active"] else 1
        conn.execute(
            "UPDATE subscriptions SET is_active = ? WHERE id = ? AND user_id = ?",
            (new_state, sub_id, user_id),
        )
        conn.commit()
        flash("Abonelik durumu güncellendi.", "info")

    conn.close()
    return redirect(request.referrer or url_for("main.subscriptions"))


@main.route("/subscriptions/<int:sub_id>/delete", methods=["POST"])
def delete_subscription(sub_id):
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)
    conn.execute(
        "DELETE FROM subscriptions WHERE id = ? AND user_id = ?",
        (sub_id, user_id),
    )
    conn.commit()
    conn.close()
    flash("Abonelik silindi.", "info")
    return redirect(url_for("main.subscriptions"))


@main.route("/upcoming")
def upcoming():
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)
    user = conn.execute("SELECT notify_days_before FROM users WHERE id = ?", (user_id,)).fetchone()
    days_window = user["notify_days_before"] if user and user["notify_days_before"] else 7

    subs = conn.execute(
        "SELECT * FROM subscriptions WHERE user_id = ? AND is_active = 1",
        (user_id,),
    ).fetchall()
    conn.close()

    today = date.today()
    upcoming_subs = []
    for sub in subs:
        next_date = _next_renewal_date(sub["start_date"], sub["period"], today)
        if next_date and 0 <= (next_date - today).days <= days_window:
            upcoming_subs.append(sub)

    return render_template("upcoming.html", subscriptions=upcoming_subs)


@main.route("/analytics", methods=["GET", "POST"])
def analytics():
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)

    if request.method == "POST":
        try:
            new_budget = float(request.form.get("monthly_budget", "0"))
            if new_budget < 0:
                raise ValueError
        except ValueError:
            flash("Bütçe limiti 0 veya pozitif bir sayı olmalıdır.", "danger")
        else:
            conn.execute(
                "UPDATE users SET monthly_budget = ? WHERE id = ?",
                (new_budget, user_id),
            )
            conn.commit()
            flash("Aylık bütçe limiti güncellendi.", "success")
        conn.close()
        return redirect(url_for("main.analytics"))

    user = conn.execute("SELECT monthly_budget FROM users WHERE id = ?", (user_id,)).fetchone()
    subs = conn.execute(
        "SELECT * FROM subscriptions WHERE user_id = ? AND is_active = 1",
        (user_id,),
    ).fetchall()
    conn.close()

    category_totals = {}
    monthly_total = 0.0
    for sub in subs:
        m = _to_monthly_try(sub["price"], sub["period"], sub["currency"])
        monthly_total += m
        cat = sub["category"]
        category_totals[cat] = category_totals.get(cat, 0.0) + m

    budget = float(user["monthly_budget"]) if user and user["monthly_budget"] else 0.0

    return render_template(
        "analytics.html",
        monthly_total=monthly_total,
        budget=budget,
        category_totals=category_totals,
    )


@main.route("/profile", methods=["GET", "POST"])
def profile():
    conn = get_db_connection()
    user_id = _get_current_user_id(conn)

    if request.method == "POST":
        email_notifications = 1 if request.form.get("email_notifications") else 0
        try:
            notify_days = int(request.form.get("notify_days_before", 7))
            notify_days = max(1, min(30, notify_days))
        except ValueError:
            notify_days = 7

        conn.execute(
            "UPDATE users SET email_notifications = ?, notify_days_before = ? WHERE id = ?",
            (email_notifications, notify_days, user_id),
        )
        conn.commit()
        conn.close()
        flash("Bildirim ayarlarınız kaydedildi.", "success")
        return redirect(url_for("main.profile"))

    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    notifications = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 20",
        (user_id,),
    ).fetchall()
    conn.close()

    return render_template("profile.html", user=user, notifications=notifications)


@main.route("/sync-prices", methods=["POST"])
def sync_prices():
    external_url = (
        request.form.get("catalog_url", "").strip()
        or os.environ.get("CATALOG_JSON_URL", "").strip()
    )
    active_catalog, used_external = _fetch_external_catalog(external_url)
    catalog_map = {item["plan_code"]: item for item in active_catalog}

    conn = get_db_connection()
    user_id = _get_current_user_id(conn)
    subs = conn.execute(
        "SELECT * FROM subscriptions WHERE user_id = ? AND is_active = 1 AND plan_code IS NOT NULL",
        (user_id,),
    ).fetchall()

    updated = 0
    for sub in subs:
        ref = catalog_map.get(sub["plan_code"])
        if ref and abs(float(sub["price"]) - float(ref["price"])) > 0.009:
            old_price = float(sub["price"])
            new_price = float(ref["price"])
            new_currency = ref.get("currency", sub["currency"])
            conn.execute(
                "UPDATE subscriptions SET price = ?, currency = ? WHERE id = ?",
                (new_price, new_currency, sub["id"]),
            )
            conn.execute(
                "INSERT INTO notifications (user_id, message) VALUES (?, ?)",
                (
                    user_id,
                    f"{sub['name']} fiyatı {old_price:.2f} {sub['currency']} -> {new_price:.2f} {new_currency} olarak güncellendi.",
                ),
            )
            updated += 1

    conn.commit()
    conn.close()

    source_label = "harici JSON kaynağından" if used_external else "yerel katalogdan"
    if updated:
        flash(f"{updated} aboneliğin fiyatı {source_label} güncellendi.", "warning")
    else:
        flash(f"Tüm katalog aboneliklerinizin fiyatları güncel ({source_label}).", "success")

    return redirect(url_for("main.index"))