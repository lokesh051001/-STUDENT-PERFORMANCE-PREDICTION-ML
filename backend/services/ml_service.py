from __future__ import annotations

import logging
import os
import pickle
from dataclasses import dataclass
from typing import Any

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from services.preprocessing_service import PreprocessingService

logger = logging.getLogger(__name__)


@dataclass
class TrainingArtifact:
    model_name: str
    model: Any
    preprocessor: PreprocessingService
    metrics: dict


class MLService:
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.artifact: TrainingArtifact | None = None

    def is_model_loaded(self) -> bool:
        return self.artifact is not None

    def load_model(self) -> None:
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"Model file not found at {self.model_path}")

        logger.info(f"Loading model from {self.model_path}")
        with open(self.model_path, "rb") as model_file:
            self.artifact = pickle.load(model_file)
        logger.info(f"Model loaded successfully! Model: {self.artifact.model_name}")

    def save_model(self) -> None:
        if self.artifact is None:
            raise RuntimeError("No model artifact available to save")

        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        logger.info(f"Saving model to {self.model_path}")
        with open(self.model_path, "wb") as model_file:
            pickle.dump(self.artifact, model_file)
        logger.info("Model saved successfully!")

    def train(self, data_frame: pd.DataFrame) -> dict:
        logger.info(f"Starting model training with {len(data_frame)} records")
        required_columns = [
            "name",
            "attendance",
            "study_hours",
            "previous_score",
            "assignments",
            "target",
        ]
        missing = [column for column in required_columns if column not in data_frame.columns]
        if missing:
            logger.error(f"Dataset missing required columns: {', '.join(missing)}")
            raise ValueError(f"Dataset missing required columns: {', '.join(missing)}")

        x_data = data_frame[["name", "attendance", "study_hours", "previous_score", "assignments"]]
        y_data = data_frame["target"].astype(str)
        preprocessor = PreprocessingService()
        logger.info("Preprocessing service initialized")

        models = {
            "DecisionTree": DecisionTreeClassifier(random_state=42),
            "RandomForest": RandomForestClassifier(random_state=42, n_estimators=200),
            "LogisticRegression": LogisticRegression(max_iter=1000),
        }

        best_model_name = ""
        best_model = None
        best_metrics = None
        best_f1 = -1.0

        unique_classes = y_data.nunique()
        class_counts = y_data.value_counts()
        can_stratify = len(y_data) >= 6 and unique_classes > 1 and class_counts.min() >= 2

        logger.info(f"Data split strategy: {'stratified' if can_stratify else 'simple'}")

        if can_stratify:
            x_train, x_test, y_train, y_test = train_test_split(
                x_data,
                y_data,
                test_size=0.2,
                random_state=42,
                stratify=y_data,
            )
            x_train_transformed = preprocessor.fit_transform(x_train)
            x_test_transformed = preprocessor.transform(x_test)
            evaluation_data = (x_test_transformed, y_test)
        else:
            x_train = x_data
            y_train = y_data
            x_train_transformed = preprocessor.fit_transform(x_train)
            evaluation_data = (x_train_transformed, y_train)

        for model_name, model in models.items():
            try:
                logger.info(f"Training {model_name}...")
                model.fit(x_train_transformed, y_train)
                eval_features, eval_labels = evaluation_data
                predictions = model.predict(eval_features)

                metrics = {
                    "accuracy": float(accuracy_score(eval_labels, predictions)),
                    "precision": float(precision_score(eval_labels, predictions, average="weighted", zero_division=0)),
                    "recall": float(recall_score(eval_labels, predictions, average="weighted", zero_division=0)),
                    "f1_score": float(f1_score(eval_labels, predictions, average="weighted", zero_division=0)),
                }

                logger.info(f"{model_name} - Accuracy: {metrics['accuracy']:.4f}, F1: {metrics['f1_score']:.4f}")

                if metrics["f1_score"] > best_f1:
                    best_f1 = metrics["f1_score"]
                    best_model_name = model_name
                    best_model = model
                    best_metrics = metrics
            except Exception as exc:
                logger.warning(f"Failed to train {model_name}: {exc}")
                continue

        if best_model is None or best_metrics is None:
            logger.error("Unable to train any model on the uploaded dataset")
            raise ValueError("Unable to train any model on the uploaded dataset. Please provide more balanced data.")

        logger.info(f"Best model selected: {best_model_name} with F1-score: {best_f1:.4f}")

        self.artifact = TrainingArtifact(
            model_name=best_model_name,
            model=best_model,
            preprocessor=preprocessor,
            metrics=best_metrics,
        )

        self.save_model()
        return {
            "selected_model": best_model_name,
            "metrics": best_metrics,
        }

    def predict(self, payload: dict) -> dict:
        if self.artifact is None:
            logger.error("Model is not loaded")
            raise RuntimeError("Model is not loaded")

        logger.info(f"Making prediction for student: {payload['name']}")
        row = pd.DataFrame(
            [
                {
                    "name": payload["name"],
                    "attendance": payload["attendance"],
                    "study_hours": payload["study_hours"],
                    "previous_score": payload["previous_score"],
                    "assignments": payload["assignments"],
                }
            ]
        )

        transformed = self.artifact.preprocessor.transform(row)
        predicted_class = self.artifact.model.predict(transformed)[0]

        confidence = 0.0
        if hasattr(self.artifact.model, "predict_proba"):
            probabilities = self.artifact.model.predict_proba(transformed)[0]
            confidence = float(max(probabilities))

        logger.info(f"Prediction for {payload['name']}: {predicted_class} (confidence: {confidence:.4f})")

        return {
            "prediction": str(predicted_class),
            "confidence": round(confidence, 4),
            "model": self.artifact.model_name,
        }


def load_dataset(dataset_path: str) -> pd.DataFrame:
    _, ext = os.path.splitext(dataset_path.lower())
    if ext == ".csv":
        return pd.read_csv(dataset_path)
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(dataset_path)
    raise ValueError("Unsupported dataset format")
