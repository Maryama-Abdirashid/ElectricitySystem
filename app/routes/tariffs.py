from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import CUSTOMER_CATEGORIES, TariffPlan
from app.services.exceptions import DomainError
from app.services.security import role_required
from app.services.tariff_service import create_tariff, update_tariff

tariffs_bp = Blueprint("tariffs", __name__, url_prefix="/tariffs")


@tariffs_bp.route("/")
@role_required("admin", "staff")
def list_tariffs():
    category = (request.args.get("category") or "").strip().lower()
    query = db.session.query(TariffPlan)
    if category in CUSTOMER_CATEGORIES:
        query = query.filter_by(customer_category=category)
    plans = query.order_by(TariffPlan.customer_category, TariffPlan.name).all()
    return render_template(
        "tariffs/list.html",
        tariffs=plans,
        categories=CUSTOMER_CATEGORIES,
        selected_category=category,
    )


@tariffs_bp.route("/new", methods=["GET", "POST"])
@role_required("admin")
def new_tariff():
    if request.method == "POST":
        try:
            eff_raw = request.form.get("effective_from")
            eff_date = date.fromisoformat(eff_raw) if eff_raw else date.today()
            tariff = create_tariff(
                name=request.form.get("name", ""),
                code=request.form.get("code", ""),
                customer_category=request.form.get("customer_category", "residential"),
                price_per_kwh=request.form.get("price_per_kwh"),
                description=request.form.get("description"),
                effective_from=eff_date,
                is_active=bool(request.form.get("is_active")),
                is_default=bool(request.form.get("is_default")),
                created_by=current_user.id,
            )
            flash(f"Tariff plan {tariff.name} ({tariff.code}) created.", "success")
            return redirect(url_for("tariffs.list_tariffs"))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template(
        "tariffs/form.html",
        tariff=None,
        categories=CUSTOMER_CATEGORIES,
        today=date.today().isoformat(),
    )


@tariffs_bp.route("/<int:tariff_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_tariff(tariff_id: int):
    tariff = db.session.get(TariffPlan, tariff_id)
    if not tariff:
        flash("Tariff plan not found.", "warning")
        return redirect(url_for("tariffs.list_tariffs"))

    if request.method == "POST":
        try:
            eff_raw = request.form.get("effective_from")
            eff_date = date.fromisoformat(eff_raw) if eff_raw else tariff.effective_from
            update_tariff(
                tariff_id,
                name=request.form.get("name", ""),
                code=request.form.get("code", ""),
                customer_category=request.form.get("customer_category", "residential"),
                price_per_kwh=request.form.get("price_per_kwh"),
                description=request.form.get("description"),
                effective_from=eff_date,
                is_active=bool(request.form.get("is_active")),
                is_default=bool(request.form.get("is_default")),
            )
            flash("Tariff plan updated successfully.", "success")
            return redirect(url_for("tariffs.list_tariffs"))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template(
        "tariffs/form.html",
        tariff=tariff,
        categories=CUSTOMER_CATEGORIES,
        today=date.today().isoformat(),
    )


@tariffs_bp.route("/<int:tariff_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_tariff(tariff_id: int):
    tariff = db.session.get(TariffPlan, tariff_id)
    if not tariff:
        flash("Tariff plan not found.", "warning")
        return redirect(url_for("tariffs.list_tariffs"))
    tariff.is_active = not tariff.is_active
    db.session.commit()
    state = "activated" if tariff.is_active else "deactivated"
    flash(f"Tariff plan {tariff.name} {state}.", "info")
    return redirect(url_for("tariffs.list_tariffs"))
