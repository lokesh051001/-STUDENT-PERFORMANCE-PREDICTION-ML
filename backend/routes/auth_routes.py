from flask import Blueprint

from controllers.auth_controller import login_admin


auth_bp = Blueprint("auth_bp", __name__)


auth_bp.route("/login", methods=["POST"])(login_admin)
