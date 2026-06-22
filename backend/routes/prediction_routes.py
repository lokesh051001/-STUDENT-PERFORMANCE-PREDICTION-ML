from flask import Blueprint, current_app

from controllers.auth_controller import require_admin
from controllers.prediction_controller import list_predictions, predict_student, upload_dataset


prediction_bp = Blueprint("prediction_bp", __name__)


@prediction_bp.route("/predict", methods=["POST"])
def predict_route():
    return predict_student(current_app.extensions["ml_service"])


@prediction_bp.route("/upload", methods=["POST"])
@require_admin
def upload_route():
    return upload_dataset(current_app.extensions["ml_service"])


@prediction_bp.route("/predictions", methods=["GET"])
@require_admin
def prediction_history_route():
    return list_predictions()
