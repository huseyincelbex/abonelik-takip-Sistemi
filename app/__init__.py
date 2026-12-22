from flask import Flask

from app.models import init_db
from app.routes import main


def create_app():
    app = Flask(__name__)
    app.secret_key = "abonelik-takip-gizli-anahtar"
    init_db()
    app.register_blueprint(main)
    return app
