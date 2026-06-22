from datetime import datetime
from functools import wraps
import logging

import bcrypt
import jwt
from flask import current_app, request

from models.database_models import AdminUser, db
from utils.helpers import error_response, success_response

logger = logging.getLogger(__name__)


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def bootstrap_default_admin() -> None:
    from flask import current_app
    
    admin_email = current_app.config["DEFAULT_ADMIN_EMAIL"]
    admin_password = current_app.config["DEFAULT_ADMIN_PASSWORD"]

    existing = AdminUser.query.filter_by(email=admin_email).first()
    if existing:
        logger.info("Default admin already exists")
        return

    logger.info(f"Creating default admin user: {admin_email}")
    hashed = hash_password(admin_password)
    db.session.add(AdminUser(email=admin_email, password_hash=hashed))
    db.session.commit()
    logger.info("Default admin created successfully")


def generate_token(admin_user: AdminUser) -> str:
    payload = {
        "sub": str(admin_user.id),
        "email": admin_user.email,
        "role": "admin",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + current_app.config["JWT_EXPIRATION"],
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm=current_app.config["JWT_ALGORITHM"])


def login_admin():
    payload = request.get_json(silent=True) or {}
    email = payload.get("email", "").strip().lower()
    password = payload.get("password", "")

    if not email or not password:
        logger.warning("Login attempt with missing credentials")
        return error_response("email and password are required", 400)

    admin = AdminUser.query.filter_by(email=email).first()
    if not admin or not verify_password(password, admin.password_hash):
        logger.warning(f"Failed login attempt for email: {email}")
        return error_response("Invalid credentials", 401)

    token = generate_token(admin)
    logger.info(f"Admin logged in successfully: {email}")
    return success_response({"token": token, "token_type": "Bearer"}, 200)


def decode_jwt_from_request():
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None

    token = authorization.split(" ", 1)[1]
    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=[current_app.config["JWT_ALGORITHM"]],
        )
    except jwt.InvalidTokenError:
        return None


def require_admin(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        payload = decode_jwt_from_request()
        if not payload:
            return error_response("Unauthorized", 401)

        if payload.get("role") != "admin":
            return error_response("Admin access required", 403)

        return view_func(*args, **kwargs)

    return wrapper
