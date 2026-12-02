from functools import wraps
import re

import pymysql
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from . import models


bp = Blueprint("main", __name__)
USER_ROLES = ("Admin", "User")
USER_STATUSES = ("Active", "Inactive")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if str(session.get("role", "")).lower() != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


def validate_user_form(require_password=False):
    data = {
        "name": request.form.get("name", "").strip(),
        "email": request.form.get("email", "").strip().lower(),
        "phone": request.form.get("phone", "").strip(),
        "role": request.form.get("role", "User"),
        "status": request.form.get("status", "Active"),
        "password": request.form.get("password", ""),
    }
    errors = []

    if not data["name"]:
        errors.append("Name is required.")
    elif len(data["name"]) > 255:
        errors.append("Name must be 255 characters or fewer.")

    if not EMAIL_PATTERN.fullmatch(data["email"]):
        errors.append("Enter a valid email address.")
    elif len(data["email"]) > 255:
        errors.append("Email must be 255 characters or fewer.")

    if len(data["phone"]) > 20:
        errors.append("Phone must be 20 characters or fewer.")
    if data["role"] not in USER_ROLES:
        errors.append("Select a valid role.")
    if data["status"] not in USER_STATUSES:
        errors.append("Select a valid status.")

    if require_password and not data["password"]:
        errors.append("Password is required for a new user.")
    if data["password"]:
        password_length = len(data["password"].encode("utf-8"))
        if password_length < 8:
            errors.append("Password must be at least 8 bytes long.")
        elif password_length > 72:
            errors.append("Password must be no more than 72 bytes long.")

    return data, errors


def render_users_page(
    *,
    form_mode=None,
    form_data=None,
    form_errors=None,
    form_action=None,
    response_status=200,
    database_error=None,
):
    try:
        user_records = models.list_users()
    except pymysql.MySQLError:
        current_app.logger.exception("Database operation failed while loading users")
        user_records = []
        database_error = "User data is temporarily unavailable."
        response_status = 503

    return render_template(
        "user.html",
        active_page="users",
        users=user_records,
        form_mode=form_mode,
        form_data=form_data or {},
        form_errors=form_errors or [],
        form_action=form_action or url_for("main.create_user"),
        database_error=database_error,
    ), response_status


def is_duplicate_email_error(error):
    return bool(error.args and error.args[0] == 1062)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id") is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            user = models.authenticate_user(email, password)
        except pymysql.MySQLError:
            current_app.logger.exception("Database operation failed during login")
            return render_template(
                "login.html",
                error="Login is temporarily unavailable. Please try again later.",
                email=email,
            ), 503

        if user is None:
            return render_template(
                "login.html",
                error="The email or password is incorrect.",
                email=email,
            ), 401

        session.clear()
        session["user_id"] = user["id"]
        session["email"] = user["email"]
        session["role"] = user.get("role") or "User"
        session.permanent = request.form.get("remember") == "on"
        return redirect(url_for("main.dashboard"))

    return render_template("login.html", error=None, email="")


@bp.route("/")
@bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", active_page="dashboard")


@bp.route("/log")
@login_required
def activity_log():
    return render_template("log.html", active_page="log")


@bp.route("/users")
@login_required
@admin_required
def users():
    return render_users_page()


@bp.route("/users/create", methods=["POST"])
@login_required
@admin_required
def create_user():
    data, errors = validate_user_form(require_password=True)
    if errors:
        return render_users_page(
            form_mode="create",
            form_data=data,
            form_errors=errors,
            form_action=url_for("main.create_user"),
            response_status=400,
        )

    try:
        models.create_user(data)
    except pymysql.err.IntegrityError as error:
        if is_duplicate_email_error(error):
            return render_users_page(
                form_mode="create",
                form_data=data,
                form_errors=["A user with that email address already exists."],
                form_action=url_for("main.create_user"),
                response_status=409,
            )
        current_app.logger.exception("Database operation failed while creating a user")
        return render_users_page(
            form_mode="create",
            form_data=data,
            form_errors=["The user could not be saved. Please try again."],
            form_action=url_for("main.create_user"),
            response_status=503,
        )
    except pymysql.MySQLError:
        current_app.logger.exception("Database operation failed while creating a user")
        return render_users_page(
            form_mode="create",
            form_data=data,
            form_errors=["The user could not be saved. Please try again."],
            form_action=url_for("main.create_user"),
            response_status=503,
        )

    flash("User created successfully.", "success")
    return redirect(url_for("main.users"))


@bp.route("/users/<int:user_id>/update", methods=["POST"])
@login_required
@admin_required
def update_user(user_id):
    existing_user = models.get_active_user(user_id)
    if existing_user is None:
        abort(404)

    data, errors = validate_user_form()
    if errors:
        return render_users_page(
            form_mode="edit",
            form_data=data,
            form_errors=errors,
            form_action=url_for("main.update_user", user_id=user_id),
            response_status=400,
        )

    try:
        models.update_user(user_id, data)
    except pymysql.err.IntegrityError as error:
        if is_duplicate_email_error(error):
            return render_users_page(
                form_mode="edit",
                form_data=data,
                form_errors=["A user with that email address already exists."],
                form_action=url_for("main.update_user", user_id=user_id),
                response_status=409,
            )
        current_app.logger.exception("Database operation failed while updating user %s", user_id)
        return render_users_page(
            form_mode="edit",
            form_data=data,
            form_errors=["The user could not be updated. Please try again."],
            form_action=url_for("main.update_user", user_id=user_id),
            response_status=503,
        )
    except pymysql.MySQLError:
        current_app.logger.exception("Database operation failed while updating user %s", user_id)
        return render_users_page(
            form_mode="edit",
            form_data=data,
            form_errors=["The user could not be updated. Please try again."],
            form_action=url_for("main.update_user", user_id=user_id),
            response_status=503,
        )

    flash("User updated successfully.", "success")
    return redirect(url_for("main.users"))


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    if user_id == session.get("user_id"):
        flash("You cannot delete your own account while signed in.", "danger")
        return redirect(url_for("main.users"))

    try:
        deleted = models.soft_delete_user(user_id)
    except pymysql.MySQLError:
        current_app.logger.exception("Database operation failed while deleting user %s", user_id)
        return render_users_page(
            database_error="The user could not be deleted. Please try again.",
            response_status=503,
        )

    if not deleted:
        abort(404)

    flash("User deleted successfully.", "success")
    return redirect(url_for("main.users"))


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.login"))
