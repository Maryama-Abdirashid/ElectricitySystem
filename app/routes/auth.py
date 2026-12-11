from datetime import datetime, timezone

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        user = (
            db.session.query(User)
            .filter((User.username == identifier) | (User.email == identifier))
            .first()
        )
        if not user or not user.check_password(password):
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/login.html"), 401

        if not user.is_active:
            flash("Your account has been deactivated. Contact an administrator.", "warning")
            return render_template("auth/login.html"), 403

        user.last_login_at = datetime.now(timezone.utc)
        db.session.commit()

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out securely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        current_pw = request.form.get("current_password") or ""
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""

        if not current_user.check_password(current_pw):
            flash("Current password is incorrect.", "danger")
            return render_template("auth/profile.html"), 400
        if len(new_pw) < 6:
            flash("New password must be at least 6 characters long.", "danger")
            return render_template("auth/profile.html"), 400
        if new_pw != confirm_pw:
            flash("New password and confirmation do not match.", "danger")
            return render_template("auth/profile.html"), 400

        current_user.set_password(new_pw)
        db.session.commit()
        flash("Password updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html")
