from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_

from app.extensions import db
from app.models import Role, SystemSetting, User
from app.services.security import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/users")
@role_required("admin")
def list_users():
    q = (request.args.get("q") or "").strip()
    role_filter = (request.args.get("role") or "").strip().lower()
    query = db.session.query(User).join(Role)

    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                User.username.ilike(pattern),
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
            )
        )
    if role_filter:
        query = query.filter(Role.name == role_filter)

    users = query.order_by(User.id.asc()).all()
    roles = db.session.query(Role).order_by(Role.name).all()
    return render_template(
        "admin/users.html",
        users=users,
        roles=roles,
        q=q,
        role_filter=role_filter,
    )


@admin_bp.route("/users/new", methods=["GET", "POST"])
@role_required("admin")
def new_user():
    roles = db.session.query(Role).order_by(Role.name).all()

    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        email = (request.form.get("email") or "").strip().lower()
        full_name = (request.form.get("full_name") or "").strip()
        phone = (request.form.get("phone") or "").strip() or None
        role_id = request.form.get("role_id", type=int)
        password = request.form.get("password") or ""
        is_active = bool(request.form.get("is_active"))

        if not all([username, email, full_name, role_id]) or len(password) < 6:
            flash("All fields are required and password must be at least 6 characters.", "danger")
            return render_template("admin/user_form.html", user=None, roles=roles)

        if db.session.query(User).filter(
            (User.username == username) | (User.email == email)
        ).first():
            flash("A user with that username or email already exists.", "danger")
            return render_template("admin/user_form.html", user=None, roles=roles)

        user = User(
            role_id=role_id,
            username=username,
            email=email,
            full_name=full_name,
            phone=phone,
            is_active=is_active,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash(f"User {user.username} created successfully.", "success")
        return redirect(url_for("admin.list_users"))

    return render_template("admin/user_form.html", user=None, roles=roles)


@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_user(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "warning")
        return redirect(url_for("admin.list_users"))
    roles = db.session.query(Role).order_by(Role.name).all()

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        full_name = (request.form.get("full_name") or "").strip()
        phone = (request.form.get("phone") or "").strip() or None
        role_id = request.form.get("role_id", type=int)
        new_password = request.form.get("password") or ""
        is_active = bool(request.form.get("is_active"))

        if user.id == current_user.id and not is_active:
            flash("You cannot deactivate your own active admin account.", "warning")
            return render_template("admin/user_form.html", user=user, roles=roles)

        dup = db.session.query(User).filter(User.id != user_id, User.email == email).first()
        if dup:
            flash("Another user already uses that email.", "danger")
            return render_template("admin/user_form.html", user=user, roles=roles)

        user.email = email
        user.full_name = full_name
        user.phone = phone
        user.role_id = role_id
        user.is_active = is_active
        if new_password:
            if len(new_password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return render_template("admin/user_form.html", user=user, roles=roles)
            user.set_password(new_password)

        db.session.commit()
        flash(f"User {user.username} updated.", "success")
        return redirect(url_for("admin.list_users"))

    return render_template("admin/user_form.html", user=user, roles=roles)


@admin_bp.route("/settings", methods=["GET", "POST"])
@role_required("admin")
def system_settings():
    settings = db.session.query(SystemSetting).order_by(SystemSetting.setting_key).all()

    if request.method == "POST":
        for setting in settings:
            val = request.form.get(f"setting_{setting.setting_key}")
            if val is not None:
                setting.setting_value = val.strip()
                setting.updated_by = current_user.id
        db.session.commit()
        flash("System settings saved.", "success")
        return redirect(url_for("admin.system_settings"))

    return render_template("admin/settings.html", settings=settings)
