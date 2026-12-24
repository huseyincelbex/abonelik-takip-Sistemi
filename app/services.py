import os

import requests

from app.models import get_db_connection

CATALOG_API_URL = os.environ.get(
    "CATALOG_API_URL",
    "https://gist.githubusercontent.com/Burakcems/5942d390bcfd2e06a53926e199bdf5b7/raw/subtrack-prices.json",
)

FALLBACK_CATALOG = [
    {
        "plan_code": "netflix_standart",
        "name": "Netflix Standart",
        "price": 299.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Eğlence",
    },
    {
        "plan_code": "spotify_bireysel",
        "name": "Spotify Bireysel",
        "price": 59.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Müzik",
    },
    {
        "plan_code": "youtube_premium",
        "name": "YouTube Premium",
        "price": 79.99,
        "currency": "TRY",
        "period": "monthly",
        "category": "Eğlence",
    },
    {
        "plan_code": "amazon_prime",
        "name": "Amazon Prime",
        "price": 39.00,
        "currency": "TRY",
        "period": "monthly",
        "category": "Alışveriş",
    },
    {
        "plan_code": "chatgpt_plus",
        "name": "ChatGPT Plus",
        "price": 20.00,
        "currency": "USD",
        "period": "monthly",
        "category": "Yapay Zeka",
    },
]


def fetch_catalog_prices(api_url=None):
    """Harici Katalog API'sinden güncel abonelik fiyatlarını çeker."""
    url = api_url or CATALOG_API_URL
    if not url:
        return FALLBACK_CATALOG

    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            return data
    except requests.RequestException:
        pass

    return FALLBACK_CATALOG


def get_exchange_rate(from_currency, to_currency="TRY"):
    """Frankfurter API üzerinden canlı döviz kuru çeker."""
    if from_currency == to_currency:
        return 1.0

    try:
        url = (
            f"https://api.frankfurter.app/latest?from={from_currency}&to={to_currency}"
        )
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        return float(response.json()["rates"][to_currency])
    except (requests.RequestException, KeyError, ValueError):
        fallback_rates = {"USD": 36.0, "EUR": 38.5}
        return fallback_rates.get(from_currency, 1.0)


def sync_subscription_prices(user_id=None, api_url=None, db_path=None):
    """Veritabanındaki aktif abonelikleri harici katalogla karşılaştırır."""
    catalog = fetch_catalog_prices(api_url=api_url)
    catalog_by_code = {
        item["plan_code"]: item for item in catalog if item.get("plan_code")
    }
    catalog_by_name = {
        item["name"].strip().lower(): item for item in catalog if item.get("name")
    }

    conn = get_db_connection(db_path)
    if user_id is not None:
        subs = conn.execute(
            "SELECT * FROM abonelikler WHERE user_id = ? AND is_active = 1",
            (user_id,),
        ).fetchall()
    else:
        subs = conn.execute("SELECT * FROM abonelikler WHERE is_active = 1").fetchall()

    changes = []

    for sub in subs:
        plan_code = sub["plan_code"]
        sub_name = (sub["name"] or "").strip().lower()

        api_item = catalog_by_code.get(plan_code) or catalog_by_name.get(sub_name)
        if not api_item:
            continue

        old_price = float(sub["price"])
        new_price = float(api_item["price"])
        new_plan_code = api_item.get("plan_code", plan_code)

        if round(old_price, 2) != round(new_price, 2):
            diff_percent = (
                ((new_price - old_price) / old_price * 100) if old_price > 0 else 0.0
            )
            direction = "zamlandı" if new_price > old_price else "indirime girdi"

            message = (
                f"{sub['name']} paketinizin fiyatı {old_price:.2f} {sub['currency']} -> "
                f"{new_price:.2f} {sub['currency']} olarak güncellendi "
                f"(%{abs(diff_percent):.1f} {direction})."
            )

            conn.execute(
                "UPDATE abonelikler SET price = ?, plan_code = ? WHERE id = ?",
                (new_price, new_plan_code, sub["id"]),
            )
            conn.execute(
                "INSERT INTO bildirimler (user_id, message) VALUES (?, ?)",
                (sub["user_id"], message),
            )

            changes.append(
                {
                    "subscription_id": sub["id"],
                    "name": sub["name"],
                    "old_price": old_price,
                    "new_price": new_price,
                    "message": message,
                }
            )

    conn.commit()
    conn.close()

    return {
        "updated_count": len(changes),
        "changes": changes,
    }