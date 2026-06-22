import os
from datetime import timedelta


class Config:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "data")

    # Secret Keys - MUST be set in production
    SECRET_KEY = os.getenv("SECRET_KEY")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    
    if not SECRET_KEY:
        raise ValueError("SECRET_KEY environment variable must be set. See .env.example")
    if not JWT_SECRET_KEY:
        raise ValueError("JWT_SECRET_KEY environment variable must be set. See .env.example")

    JWT_ALGORITHM = "HS256"
    JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "12"))

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///student_performance.db",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MODEL_PATH = os.getenv("MODEL_PATH", os.path.join(DATA_DIR, "trained_model.pkl"))
    DATASET_PATH = os.getenv("DATASET_PATH", os.path.join(DATA_DIR, "dataset.csv"))

    # CORS Configuration - Restrict in production
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5000")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    UPLOAD_EXTENSIONS = {".csv", ".xlsx", ".xls"}
    REQUIRED_DATASET_COLUMNS = {
        "name",
        "attendance",
        "study_hours",
        "previous_score",
        "assignments",
        "target",
    }

    # Admin Credentials - Load from environment
    DEFAULT_ADMIN_EMAIL = os.getenv("DEFAULT_ADMIN_EMAIL", "admin@learntrack.local")
    DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "ChangeMe@123")

    @staticmethod
    def jwt_expiration_delta() -> timedelta:
        return timedelta(hours=Config.JWT_EXPIRATION_HOURS)
