
import os
import json
import hmac
import hashlib
import sqlite3
import time

from urllib.parse import parse_qsl
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)


CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "https://krutochikov-uz.github.io"
            ]
        }
    },
    allow_headers=["Content-Type"],
    methods=["POST", "OPTIONS"]
)
TOKEN = os.environ.get("BOT_TOKEN")
DB = "car_rush.db"


def connect_db():
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            name TEXT,
            coins INTEGER DEFAULT 0,
            keys INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    return conn


def verify_telegram_data(init_data):
    if not TOKEN or not init_data:
        return None

    try:
        data = dict(parse_qsl(init_data))
        received_hash = data.pop("hash", None)

        if not received_hash:
            return None

        check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(data.items())
        )

        secret = hmac.new(
            b"WebAppData",
            TOKEN.encode(),
            hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret,
            check_string.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            calculated_hash, received_hash
        ):
            return None

        auth_date = int(data.get("auth_date", 0))

        if time.time() - auth_date > 86400:
            return None

        return json.loads(data["user"])

    except (ValueError, KeyError, TypeError):
        return None


@app.route("/health")
def health():
    return jsonify({"status": "CAR RUSH online"})


@app.route("/api/profile", methods=["POST"])
def profile():
    body = request.get_json(silent=True) or {}
    init_data = body.get("initData", "")

    user = verify_telegram_data(init_data)

    if not user:
        return jsonify({
            "error": "Telegram tekshiruvi amalga oshmadi"
        }), 401

    user_id = user["id"]
    name = user.get("first_name", "Racer")

    conn = connect_db()

    conn.execute("""
        INSERT OR IGNORE INTO players
        (user_id, name, coins, keys)
        VALUES (?, ?, 0, 0)
    """, (user_id, name))

    conn.execute("""
        UPDATE players SET name=? WHERE user_id=?
    """, (name, user_id))

    conn.commit()

    player = conn.execute("""
        SELECT user_id, name, coins, keys
        FROM players WHERE user_id=?
    """, (user_id,)).fetchone()

    conn.close()

    return jsonify({
        "id": player[0],
        "name": player[1],
        "coins": player[2],
        "keys": player[3]
    })


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )
