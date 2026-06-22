# Student Performance Prediction Backend

Flask backend with ML prediction, JWT auth, upload-based retraining, and DB persistence.

## Overview

- Backend: Flask + SQLAlchemy
- ML: scikit-learn (Decision Tree, Random Forest, Logistic Regression)
- Auth: JWT + bcrypt
- Frontend integration: same server and same port
- Default API base: `/api`
- Optional student metadata in prediction payload: `email`, `age`

## Project Structure

```text
backend/
  app.py
  config.py
  requirements.txt
  controllers/
  routes/
  services/
  models/
  utils/
  data/
  instance/
```

## Important Paths

- Active local SQLite DB (default): `backend/instance/student_performance.db`
- If you see another top-level `instance/` folder in project root, it is not required for normal backend run.

## Run Locally

1. Open terminal in project root and go to backend:

```bash
cd backend
```

2. Create virtual environment:

```bash
python -m venv venv
```

3. Activate environment (Windows PowerShell):

```bash
.\venv\Scripts\Activate.ps1
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Ensure `.env` exists with required keys (minimum):

```env
SECRET_KEY=your-secret-key
JWT_SECRET_KEY=your-jwt-secret-key
```

6. Start server:

```bash
python app.py
```

App URL: `http://localhost:5000/`  
API URL: `http://localhost:5000/api/...`

## Single-Port Integration

Frontend and backend run on the same Flask server:

- Frontend: `http://localhost:5000/`
- Backend APIs: `http://localhost:5000/api/...`

## Default Admin Login

- Email: `admin@learntrack.local`
- Password: `ChangeMe@123`

## API Endpoints

- `POST /api/login`
- `POST /api/predict`
- `POST /api/upload` (admin token required)
- `GET /api/predictions` (admin token required)
- `GET /api/health`

## Sample Predict Payload

```json
{
  "name": "Aarav",
  "email": "aarav@example.com",
  "age": 18,
  "attendance": 90,
  "study_hours": 5,
  "previous_score": 84,
  "assignments": 88
}
```

## Dataset Upload Format

Upload CSV/XLS/XLSX with columns:

```csv
name,attendance,study_hours,previous_score,assignments,target
Aarav,90,5,84,88,Pass
Diya,62,2.5,58,60,Fail
Rohan,75,3.5,70,72,Pass
```

## Database

- Runtime: MySQL via `DATABASE_URL`

```bash
DATABASE_URL=mysql+pymysql://user:password@localhost:3306/student_performance
```

- Optional local fallback:

```bash
DATABASE_URL=sqlite:///student_performance.db
```

## Testing

Run tests from `backend/`:

```bash
.\venv\Scripts\python.exe -m unittest tests.test_api -q
```

If tests fail at startup, verify `SECRET_KEY` and `JWT_SECRET_KEY` are set in `.env`.

## Notes

- Do not open frontend HTML directly from disk; use `http://localhost:5000/`.
- Model is loaded once on startup and reused for predictions.
- Upload endpoint retrains model and updates metrics in DB.
- Keep generated cache/log files (`__pycache__`, `.pytest_cache`, `.pyc`, `app.log`) out of commits.
