import os
from typing import Dict, Tuple


def validate_prediction_payload(payload: Dict) -> Tuple[bool, str]:
    required_fields = {
        "name": str,
        "attendance": (int, float),
        "study_hours": (int, float),
        "previous_score": (int, float),
        "assignments": (int, float),
    }

    for field, expected_type in required_fields.items():
        if field not in payload:
            return False, f"Missing required field: {field}"
        if not isinstance(payload[field], expected_type):
            return False, f"Invalid type for {field}"

    numeric_ranges = {
        "attendance": (0, 100),
        "study_hours": (0, 24),
        "previous_score": (0, 100),
        "assignments": (0, 100),
    }

    for field, (minimum, maximum) in numeric_ranges.items():
        value = float(payload[field])
        if value < minimum or value > maximum:
            return False, f"{field} must be between {minimum} and {maximum}"

    if not str(payload["name"]).strip():
        return False, "name cannot be empty"

    return True, "ok"


def validate_upload_filename(filename: str, allowed_extensions: set[str]) -> bool:
    _, ext = os.path.splitext(filename.lower())
    return ext in allowed_extensions
