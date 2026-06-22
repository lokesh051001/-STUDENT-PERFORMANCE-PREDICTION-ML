from __future__ import annotations

import logging
import os
from datetime import datetime

import pandas as pd
from flask import current_app, request
from werkzeug.utils import secure_filename

from controllers.auth_controller import decode_jwt_from_request
from models.database_models import ModelMetrics, Prediction, Student, db
from services.ml_service import load_dataset
from utils.helpers import error_response, success_response
from utils.validators import validate_prediction_payload, validate_upload_filename

logger = logging.getLogger(__name__)


def predict_student(ml_service):
    payload = request.get_json(silent=True) or {}
    is_valid, message = validate_prediction_payload(payload)
    if not is_valid:
        logger.warning(f"Invalid prediction payload: {message}")
        return error_response(message, 400)

    try:
        logger.info(f"Processing prediction request for: {payload['name']}")
        response = ml_service.predict(payload)

        student = Student.query.filter_by(name=payload["name"]).first()
        if not student:
            student = Student(
                name=payload["name"],
                email=(payload.get("email") or None),
                age=payload.get("age"),
                attendance=float(payload["attendance"]),
                study_hours=float(payload["study_hours"]),
                assignments=float(payload["assignments"]),
                previous_score=float(payload["previous_score"]),
            )
            db.session.add(student)
            db.session.flush()
            logger.info(f"New student created: {payload['name']}")
        else:
            student.attendance = float(payload["attendance"])
            student.study_hours = float(payload["study_hours"])
            student.assignments = float(payload["assignments"])
            student.previous_score = float(payload["previous_score"])
            student.email = payload.get("email") or student.email
            student.age = payload.get("age") if payload.get("age") is not None else student.age
            logger.info(f"Student record updated: {payload['name']}")

        prediction_record = Prediction(
            student_id=student.student_id,
            predicted_result=response["prediction"],
            confidence_score=response["confidence"],
        )
        db.session.add(prediction_record)
        db.session.commit()

        logger.info(f"Prediction saved for {payload['name']}: {response['prediction']}")
        return success_response(
            {
                "prediction": response["prediction"],
                "confidence_score": response["confidence"],
                "model": response["model"],
            },
            200,
        )
    except Exception as exc:
        logger.error(f"Prediction failed: {exc}")
        db.session.rollback()
        return error_response(f"Prediction failed: {exc}", 500)


def upload_dataset(ml_service):
    auth_payload = decode_jwt_from_request()
    if not auth_payload:
        logger.warning("Unauthorized upload attempt")
        return error_response("Unauthorized", 401)

    if "file" not in request.files:
        logger.warning("Upload attempt with no file")
        return error_response("No file provided", 400)

    upload_file = request.files["file"]
    if upload_file.filename == "":
        logger.warning("Upload attempt with empty filename")
        return error_response("Empty filename", 400)

    allowed_extensions = current_app.config["UPLOAD_EXTENSIONS"]
    if not validate_upload_filename(upload_file.filename, allowed_extensions):
        logger.warning(f"Upload attempt with invalid extension: {upload_file.filename}")
        return error_response("Only CSV/XLS/XLSX files are allowed", 400)

    filename = secure_filename(upload_file.filename)
    data_dir = current_app.config["DATA_DIR"]
    os.makedirs(data_dir, exist_ok=True)
    dataset_path = os.path.join(data_dir, filename)
    upload_file.save(dataset_path)
    logger.info(f"File uploaded: {filename}")

    try:
        logger.info("Parsing dataset...")
        data_frame = load_dataset(dataset_path)
        logger.info(f"Dataset loaded with {len(data_frame)} records")
    except Exception as exc:
        logger.error(f"Failed to parse dataset: {exc}")
        return error_response(f"Unable to parse dataset: {exc}", 400)

    required_columns = current_app.config["REQUIRED_DATASET_COLUMNS"]
    if not required_columns.issubset(set(data_frame.columns)):
        missing = sorted(required_columns - set(data_frame.columns))
        logger.error(f"Missing columns in dataset: {missing}")
        return error_response(f"Dataset schema invalid. Missing columns: {', '.join(missing)}", 400)

    try:
        logger.info("Starting model training from uploaded dataset...")
        train_response = ml_service.train(data_frame)

        metric = ModelMetrics.query.filter_by(model_name=train_response["selected_model"]).first()
        if not metric:
            metric = ModelMetrics(model_name=train_response["selected_model"], **train_response["metrics"])
            db.session.add(metric)
            logger.info(f"New model metrics recorded: {train_response['selected_model']}")
        else:
            metric.accuracy = train_response["metrics"]["accuracy"]
            metric.precision = train_response["metrics"]["precision"]
            metric.recall = train_response["metrics"]["recall"]
            metric.f1_score = train_response["metrics"]["f1_score"]
            logger.info(f"Updated model metrics: {train_response['selected_model']}")

        db.session.commit()
        logger.info(f"Training completed successfully. Model: {train_response['selected_model']}")
        return success_response(
            {
                "dataset_path": dataset_path,
                "trained_at": datetime.utcnow().isoformat() + "Z",
                "training": train_response,
            },
            200,
        )
    except Exception as exc:
        logger.error(f"Training failed: {exc}")
        db.session.rollback()
        return error_response(f"Training failed: {exc}", 500)


def list_predictions():
    auth_payload = decode_jwt_from_request()
    if not auth_payload:
        logger.warning("Unauthorized attempt to list predictions")
        return error_response("Unauthorized", 401)

    # Get pagination parameters from query string
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    # Validate pagination parameters
    if page < 1:
        page = 1
    if per_page < 1 or per_page > 100:
        per_page = 10

    logger.info(f"Fetching predictions - Page: {page}, Per page: {per_page}")

    # Query with pagination
    paginated_query = (
        db.session.query(Prediction, Student)
        .join(Student, Student.student_id == Prediction.student_id)
        .order_by(Prediction.prediction_date.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )

    result = []
    for prediction, student in paginated_query.items:
        result.append(
            {
                "prediction_id": prediction.prediction_id,
                "student_id": student.student_id,
                "name": student.name,
                "attendance": student.attendance,
                "study_hours": student.study_hours,
                "assignments": student.assignments,
                "previous_score": student.previous_score,
                "email": student.email,
                "age": student.age,
                "predicted_result": prediction.predicted_result,
                "confidence_score": prediction.confidence_score,
                "prediction_date": prediction.prediction_date.isoformat() + "Z",
            }
        )

    logger.info(f"Retrieved {len(result)} predictions for page {page}")

    return success_response({
        "predictions": result,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": paginated_query.total,
            "pages": paginated_query.pages,
            "has_next": paginated_query.has_next,
            "has_prev": paginated_query.has_prev,
        }
    }, 200)
