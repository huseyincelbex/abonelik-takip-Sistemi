from flask import Flask, render_template
from app.models import init_db

def create_app():
    app = Flask(__name__)
    app.secret_key = "abonelik-takip-gizli-anahtar"
    init_db()

    @app.route("/")
    def index():
        return render_template("index.html")

    return app