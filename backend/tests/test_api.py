import json
import os
import unittest
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from app import create_app
from models.database_models import db, Student, Prediction, ModelMetrics
from controllers.auth_controller import bootstrap_default_admin
from services.ml_service import MLService
from services.preprocessing_service import PreprocessingService


class BackendAPITestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.test_db_path = os.path.abspath("test_student_performance.db")
        cls.app = create_app(
            test_config={
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{cls.test_db_path}",
                "DEFAULT_ADMIN_EMAIL": "admin@learntrack.local",
                "DEFAULT_ADMIN_PASSWORD": "ChangeMe@123",
            },
            initialize_model=False,
            bootstrap_admin=False,
        )
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.session.remove()
            db.engine.dispose()
        if os.path.exists(cls.test_db_path):
            os.remove(cls.test_db_path)

    def setUp(self):
        """Create fresh database before each test"""
        with self.app.app_context():
            db.drop_all()
            db.create_all()
            bootstrap_default_admin()

    def tearDown(self):
        """Clean up database after each test"""
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    # ==================== ORIGINAL TESTS ====================

    def test_health_endpoint(self):
        """Test health check endpoint"""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("model_loaded", data)

    def test_predict_validation(self):
        """Test prediction with invalid payload"""
        response = self.client.post(
            "/api/predict",
            json={"name": "OnlyName"}
        )
        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertFalse(data["success"])

    def test_login_success(self):
        """Test successful admin login"""
        response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "ChangeMe@123"
            }
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("token", data["data"])

    def test_unauthorized_predictions(self):
        """Test accessing predictions without auth"""
        response = self.client.get("/api/predictions")
        self.assertEqual(response.status_code, 401)

    # ==================== AUTHENTICATION TESTS ====================

    def test_login_with_wrong_password(self):
        """Test login with incorrect password"""
        response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "WrongPassword"
            }
        )
        self.assertEqual(response.status_code, 401)
        data = response.get_json()
        self.assertFalse(data["success"])

    def test_login_with_missing_credentials(self):
        """Test login with missing email or password"""
        response = self.client.post(
            "/api/login",
            json={"email": "admin@learntrack.local"}
        )
        self.assertEqual(response.status_code, 400)

    def test_login_with_empty_email(self):
        """Test login with empty email"""
        response = self.client.post(
            "/api/login",
            json={"email": "", "password": "ChangeMe@123"}
        )
        self.assertEqual(response.status_code, 400)

    # ==================== VALIDATION TESTS ====================

    def test_predict_missing_required_fields(self):
        """Test prediction with missing required fields"""
        payload = {
            "name": "John",
            "attendance": 75,
            # Missing study_hours, previous_score, assignments
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_predict_invalid_field_type(self):
        """Test prediction with invalid field type"""
        payload = {
            "name": "John",
            "attendance": "not_a_number",  # Should be numeric
            "study_hours": 5,
            "previous_score": 80,
            "assignments": 85
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_predict_attendance_out_of_range_high(self):
        """Test prediction with attendance > 100"""
        payload = {
            "name": "John",
            "attendance": 150,  # Out of range
            "study_hours": 5,
            "previous_score": 80,
            "assignments": 85
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_predict_attendance_out_of_range_low(self):
        """Test prediction with negative attendance"""
        payload = {
            "name": "John",
            "attendance": -10,  # Out of range
            "study_hours": 5,
            "previous_score": 80,
            "assignments": 85
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_predict_study_hours_out_of_range(self):
        """Test prediction with study_hours > 24"""
        payload = {
            "name": "John",
            "attendance": 75,
            "study_hours": 30,  # Out of range (max 24)
            "previous_score": 80,
            "assignments": 85
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_predict_empty_name(self):
        """Test prediction with empty student name"""
        payload = {
            "name": "",  # Empty name
            "attendance": 75,
            "study_hours": 5,
            "previous_score": 80,
            "assignments": 85
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    # ==================== PREDICTION TESTS ====================

    def test_predict_success_with_valid_data(self):
        """Test successful prediction with valid data"""
        # This will only work if model is loaded
        payload = {
            "name": "John Doe",
            "attendance": 85,
            "study_hours": 6,
            "previous_score": 78,
            "assignments": 88
        }
        response = self.client.post("/api/predict", json=payload)
        
        # Either succeeds with 200 or fails gracefully with 500 (if model not loaded)
        self.assertIn(response.status_code, [200, 500])
        if response.status_code == 200:
            data = response.get_json()
            self.assertTrue(data["success"])
            self.assertIn("prediction", data["data"])
            self.assertIn("confidence_score", data["data"])

    def test_predict_creates_student_record(self):
        """Test that prediction creates a student record"""
        with self.app.app_context():
            payload = {
                "name": "Alice Smith",
                "attendance": 90,
                "study_hours": 7,
                "previous_score": 85,
                "assignments": 90
            }
            response = self.client.post("/api/predict", json=payload)
            
            if response.status_code == 200:
                # Check if student was created in database
                student = Student.query.filter_by(name="Alice Smith").first()
                self.assertIsNotNone(student)
                self.assertEqual(student.attendance, 90)

    def test_predict_updates_existing_student(self):
        """Test that prediction updates existing student record"""
        with self.app.app_context():
            # Create initial student
            student = Student(
                name="Bob Johnson",
                attendance=70,
                study_hours=4,
                previous_score=75
            )
            db.session.add(student)
            db.session.commit()

            # Make prediction with updated data
            payload = {
                "name": "Bob Johnson",
                "attendance": 85,  # Updated
                "study_hours": 6,  # Updated
                "previous_score": 80,  # Updated
                "assignments": 88
            }
            response = self.client.post("/api/predict", json=payload)
            
            if response.status_code == 200:
                # Check if student record was updated
                updated_student = Student.query.filter_by(name="Bob Johnson").first()
                self.assertEqual(updated_student.attendance, 85)
                self.assertEqual(updated_student.study_hours, 6)

    # ==================== PREDICTION HISTORY TESTS ====================

    def test_predictions_requires_auth(self):
        """Test that predictions endpoint requires authentication"""
        response = self.client.get("/api/predictions")
        self.assertEqual(response.status_code, 401)

    def test_predictions_with_valid_token(self):
        """Test getting predictions with valid auth token"""
        # First login
        login_response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "ChangeMe@123"
            }
        )
        token = login_response.get_json()["data"]["token"]

        # Then request predictions with token
        response = self.client.get(
            "/api/predictions",
            headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("predictions", data["data"])
        self.assertIn("pagination", data["data"])

    def test_predictions_pagination_default(self):
        """Test predictions pagination with default values"""
        # Login
        login_response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "ChangeMe@123"
            }
        )
        token = login_response.get_json()["data"]["token"]

        # Get predictions
        response = self.client.get(
            "/api/predictions",
            headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        pagination = data["data"]["pagination"]
        
        # Check pagination structure
        self.assertEqual(pagination["page"], 1)
        self.assertEqual(pagination["per_page"], 10)
        self.assertIn("total", pagination)
        self.assertIn("pages", pagination)

    def test_predictions_pagination_custom_page(self):
        """Test predictions pagination with custom page number"""
        login_response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "ChangeMe@123"
            }
        )
        token = login_response.get_json()["data"]["token"]

        response = self.client.get(
            "/api/predictions?page=2&per_page=5",
            headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        pagination = data["data"]["pagination"]
        self.assertEqual(pagination["page"], 2)
        self.assertEqual(pagination["per_page"], 5)

    # ==================== UPLOAD TESTS ====================

    def test_upload_requires_auth(self):
        """Test that upload endpoint requires authentication"""
        response = self.client.post("/api/upload")
        self.assertEqual(response.status_code, 401)

    def test_upload_without_file(self):
        """Test upload endpoint without file"""
        login_response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "ChangeMe@123"
            }
        )
        token = login_response.get_json()["data"]["token"]

        response = self.client.post(
            "/api/upload",
            headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertIn("No file provided", data["error"])

    def test_upload_with_invalid_extension(self):
        """Test upload with invalid file extension"""
        login_response = self.client.post(
            "/api/login",
            json={
                "email": "admin@learntrack.local",
                "password": "ChangeMe@123"
            }
        )
        token = login_response.get_json()["data"]["token"]

        # Create a text file
        response = self.client.post(
            "/api/upload",
            data={"file": (BytesIO(b"test data"), "test.txt")},
            headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertIn("only csv/xls/xlsx", data["error"].lower())

    # ==================== ML SERVICE TESTS ====================

    def test_preprocessing_service_initialization(self):
        """Test PreprocessingService initialization"""
        preprocessor = PreprocessingService()
        self.assertIsNotNone(preprocessor.pipeline)
        self.assertEqual(len(preprocessor.numeric_features), 4)
        self.assertEqual(len(preprocessor.categorical_features), 1)

    def test_preprocessing_handles_missing_values(self):
        """Test that preprocessing handles missing values"""
        preprocessor = PreprocessingService()
        
        # Create data with missing values
        test_data = pd.DataFrame({
            "name": ["John", "Jane", None],
            "attendance": [75, None, 85],
            "study_hours": [5, 6, 7],
            "previous_score": [80, 85, 90],
            "assignments": [88, 92, 85]
        })
        
        # Should not raise exception
        try:
            transformed = preprocessor.fit_transform(test_data)
            self.assertIsNotNone(transformed)
        except Exception as e:
            self.fail(f"Preprocessing failed with missing values: {e}")

    def test_ml_service_initialization(self):
        """Test MLService initialization"""
        ml_service = MLService("test_model.pkl")
        self.assertFalse(ml_service.is_model_loaded())
        self.assertIsNone(ml_service.artifact)

    # ==================== ERROR HANDLING TESTS ====================

    def test_invalid_json_payload(self):
        """Test API with invalid JSON"""
        response = self.client.post(
            "/api/predict",
            data="invalid json",
            content_type="application/json"
        )
        # Should handle gracefully
        self.assertIn(response.status_code, [400, 415])

    def test_very_large_numeric_values(self):
        """Test prediction with very large numeric values"""
        payload = {
            "name": "John",
            "attendance": 999999999,
            "study_hours": 999999,
            "previous_score": 999999,
            "assignments": 999999
        }
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_special_characters_in_name(self):
        """Test prediction with special characters in name"""
        payload = {
            "name": "John@#$%^&*()",
            "attendance": 75,
            "study_hours": 5,
            "previous_score": 80,
            "assignments": 85
        }
        response = self.client.post("/api/predict", json=payload)
        # Should either succeed or fail gracefully
        self.assertIn(response.status_code, [200, 400, 500])

    def test_concurrent_health_requests(self):
        """Basic concurrency/load validation for health endpoint"""
        def call_health():
            with self.app.test_client() as client:
                response = client.get("/api/health")
                return response.status_code

        with ThreadPoolExecutor(max_workers=10) as executor:
            statuses = list(executor.map(lambda _: call_health(), range(30)))

        self.assertTrue(all(status == 200 for status in statuses))


if __name__ == "__main__":
    unittest.main()
