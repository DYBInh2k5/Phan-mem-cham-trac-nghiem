from pathlib import Path

from flask import Flask

from app.config import Config
from app.extensions import db
from app.routes.api_routes import api_bp
from app.routes.auth_routes import auth_bp, load_current_user
from app.routes.main_routes import main_bp


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    for folder_key in ("STORAGE_DIR", "UPLOAD_FOLDER", "OVERLAY_FOLDER", "EXPORT_FOLDER"):
        Path(app.config[folder_key]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    app.before_request(load_current_user)

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)

    with app.app_context():
        db.create_all()
        db.engine.dispose()

    return app
