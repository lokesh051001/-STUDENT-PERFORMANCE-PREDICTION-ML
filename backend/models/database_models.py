from datetime import datetime

from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


class Student(db.Model):
    __tablename__ = "students"

    student_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    age = db.Column(db.Integer, nullable=True)
    attendance = db.Column(db.Float, nullable=False)
    study_hours = db.Column(db.Float, nullable=False)
    assignments = db.Column(db.Float, nullable=False, default=0.0)
    previous_score = db.Column(db.Float, nullable=False)

    predictions = db.relationship("Prediction", backref="student", lazy=True)


class Prediction(db.Model):
    __tablename__ = "predictions"

    prediction_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.student_id"), nullable=False)
    predicted_result = db.Column(db.String(20), nullable=False)
    confidence_score = db.Column(db.Float, nullable=False)
    prediction_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class ModelMetrics(db.Model):
    __tablename__ = "model_metrics"

    model_id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(60), nullable=False, unique=True)
    accuracy = db.Column(db.Float, nullable=False)
    precision = db.Column(db.Float, nullable=False)
    recall = db.Column(db.Float, nullable=False)
    f1_score = db.Column(db.Float, nullable=False)


class AdminUser(db.Model):
    __tablename__ = "admin_users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
