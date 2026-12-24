import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


class Config:
    """Application configuration for OMR Auto-Grader."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-omr-auto-grader-secret")
    SQLALCHEMY_DATABASE_URI = _normalize_db_url(
        os.environ.get("DATABASE_URL", f"sqlite:///{STORAGE_DIR / 'app.db'}")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "connect_args": {"options": "-csearch_path=omr_grader,public"},
        }
        if SQLALCHEMY_DATABASE_URI.startswith("postgresql")
        else {}
    )

    STORAGE_DIR = STORAGE_DIR
    UPLOAD_FOLDER = STORAGE_DIR / "uploads"
    OVERLAY_FOLDER = STORAGE_DIR / "overlays"
    EXPORT_FOLDER = STORAGE_DIR / "exports"

    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB

    ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
    ALLOWED_CSV_EXTENSIONS = {".csv", ".xlsx", ".xls"}

    # OMR detection thresholds
    OMR_FILL_THRESHOLD_HIGH = 0.48
    OMR_FILL_THRESHOLD_LOW = 0.25
    OMR_CODE_THRESHOLD = 0.45
