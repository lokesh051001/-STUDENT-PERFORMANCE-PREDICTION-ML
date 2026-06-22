import logging
import os
from typing import Any

from dotenv import load_dotenv
load_dotenv()

from flask import Flask
from flask_cors import CORS

from config import Config
from controllers.auth_controller import bootstrap_default_admin
from models.database_models import db
from routes.auth_routes import auth_bp
from routes.prediction_routes import prediction_bp
from services.ml_service import MLService, load_dataset

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("app.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def create_app(
    test_config: dict[str, Any] | None = None,
    initialize_model: bool = True,
    bootstrap_admin: bool = True,
) -> Flask:
    logger.info("Creating Flask application...")
    frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "student"))
    app = Flask(__name__, static_folder=frontend_dir, static_url_path="")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    app.config["JWT_EXPIRATION"] = Config.jwt_expiration_delta()

    logger.info("Initializing CORS...")
    cors_origins = app.config["CORS_ORIGINS"]
    if isinstance(cors_origins, str):
        cors_origins = [origin.strip() for origin in cors_origins.split(",") if origin.strip()]
    CORS(app, origins=cors_origins)
    db.init_app(app)

    logger.info("Initializing ML Service...")
    ml_service = MLService(app.config["MODEL_PATH"])
    app.extensions["ml_service"] = ml_service

    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(prediction_bp, url_prefix="/api")

    with app.app_context():
        logger.info("Creating database tables...")
        db.create_all()
        _ensure_student_schema_columns()
        if bootstrap_admin:
            logger.info("Bootstrapping default admin...")
            bootstrap_default_admin()
        if initialize_model:
            logger.info("Loading or training ML model...")
            _load_or_train_model(app, ml_service)

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health_check():
        return {
            "status": "ok",
            "model_loaded": ml_service.is_model_loaded(),
        }, 200

    logger.info("Flask application created successfully!")
    return app


def _ensure_student_schema_columns() -> None:
    """Lightweight schema evolution for existing SQLite installs."""
    inspector = db.inspect(db.engine)
    if "students" not in inspector.get_table_names():
        return

    existing = {column["name"] for column in inspector.get_columns("students")}
    alter_statements = []

    if "email" not in existing:
        alter_statements.append("ALTER TABLE students ADD COLUMN email VARCHAR(120)")
    if "age" not in existing:
        alter_statements.append("ALTER TABLE students ADD COLUMN age INTEGER")
    if "assignments" not in existing:
        alter_statements.append("ALTER TABLE students ADD COLUMN assignments FLOAT DEFAULT 0")

    for statement in alter_statements:
        logger.info(f"Applying schema patch: {statement}")
        db.session.execute(db.text(statement))
    if alter_statements:
        db.session.commit()


def _load_or_train_model(app: Flask, ml_service: MLService) -> None:
    dataset_path = app.config["DATASET_PATH"]

    if os.path.exists(app.config["MODEL_PATH"]):
        try:
            logger.info(f"Loading existing model from {app.config['MODEL_PATH']}")
            ml_service.load_model()
            logger.info("Model loaded successfully!")
            return
        except Exception as exc:
            logger.warning(f"Failed to load model: {exc}")
            if not os.path.exists(dataset_path):
                raise

    if not os.path.exists(dataset_path):
        logger.error("No trained model or dataset found.")
        raise FileNotFoundError(
            "No trained model or dataset found. Add data/dataset.csv or upload a dataset via /api/upload."
        )

    logger.info(f"Training new model from dataset: {dataset_path}")
    data_frame = load_dataset(dataset_path)
    ml_service.train(data_frame)
    logger.info("Model training completed successfully!")


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True, host="0.0.0.0", port=5000)
