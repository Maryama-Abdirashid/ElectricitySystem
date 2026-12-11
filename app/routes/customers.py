from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import CUSTOMER_CATEGORIES, Customer, Meter, TariffPlan
from app.services.customer_service import (
    add_meter_to_customer,
    create_customer,
    delete_or_deactivate_customer,
    generate_customer_number,
    update_customer,
)
from app.services.exceptions import DomainError
from app.services.security import ensure_customer_access, role_required

customers_bp = Blueprint("customers", __name__, url_prefix="/customers")


@customers_bp.route("/")
@role_required("admin", "staff")
def list_customers():
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip().lower()
    status = (request.args.get("status") or "").strip().lower()
    page = request.args.get("page", 1, type=int)

    query = db.session.query(Customer)
    if q:
        pattern = f"%{q}%"
        query = query.outerjoin(Meter).filter(
            or_(
                Customer.customer_number.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.phone.ilike(pattern),
                Meter.meter_number.ilike(pattern),
            )
        ).distinct()
    if category in CUSTOMER_CATEGORIES:
        query = query.filter(Customer.customer_category == category)
    if status == "active":
        query = query.filter(Customer.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(Customer.is_active.is_(False))

    pagination = query.order_by(Customer.id.desc()).paginate(page=page, per_page=15, error_out=False)
    return render_template(
        "customers/list.html",
        customers=pagination.items,
        pagination=pagination,
        q=q,
        category=category,
        status=status,
        categories=CUSTOMER_CATEGORIES,
    )


@customers_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "staff")
def new_customer():
    tariffs = db.session.query(TariffPlan).filter_by(is_active=True).order_by(TariffPlan.name).all()
    suggested_number = generate_customer_number()

    if request.method == "POST":
        try:
            inst_date_raw = request.form.get("installation_date")
            inst_date = date.fromisoformat(inst_date_raw) if inst_date_raw else date.today()
            customer = create_customer(
                customer_number=request.form.get("customer_number") or suggested_number,
                full_name=request.form.get("full_name", ""),
                email=request.form.get("email", ""),
                phone=request.form.get("phone", ""),
                address=request.form.get("address", ""),
                customer_category=request.form.get("customer_category", "residential"),
                tariff_plan_id=request.form.get("tariff_plan_id", type=int),
                meter_number=request.form.get("meter_number", ""),
                meter_type=request.form.get("meter_type", "digital"),
                initial_reading=request.form.get("initial_reading", "0"),
                installation_date=inst_date,
                location_notes=request.form.get("location_notes"),
                create_portal_account=bool(request.form.get("create_portal_account")),
                portal_username=request.form.get("portal_username"),
                portal_password=request.form.get("portal_password"),
                created_by=current_user.id,
            )
            flash(f"Customer {customer.customer_number} ({customer.full_name}) registered successfully.", "success")
            return redirect(url_for("customers.detail_customer", customer_id=customer.id))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template(
        "customers/form.html",
        customer=None,
        tariffs=tariffs,
        categories=CUSTOMER_CATEGORIES,
        suggested_number=suggested_number,
        today=date.today().isoformat(),
    )


@customers_bp.route("/<int:customer_id>")
@login_required
def detail_customer(customer_id: int):
    ensure_customer_access(customer_id)
    customer = db.session.get(Customer, customer_id)
    if not customer:
        flash("Customer not found.", "warning")
        return redirect(url_for("customers.list_customers" if current_user.has_role("admin", "staff") else "dashboard.index"))

    bills = sorted(customer.bills, key=lambda b: (b.billing_year, b.billing_month, b.id), reverse=True)
    readings = sorted(customer.readings, key=lambda r: (r.billing_year, r.billing_month, r.id), reverse=True)
    payments = sorted(customer.payments, key=lambda p: (p.payment_date, p.id), reverse=True)

    return render_template(
        "customers/detail.html",
        customer=customer,
        bills=bills,
        readings=readings,
        payments=payments,
        today=date.today().isoformat(),
    )


@customers_bp.route("/<int:customer_id>/edit", methods=["GET", "POST"])
@role_required("admin", "staff")
def edit_customer(customer_id: int):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        flash("Customer not found.", "warning")
        return redirect(url_for("customers.list_customers"))

    tariffs = db.session.query(TariffPlan).order_by(TariffPlan.name).all()

    if request.method == "POST":
        try:
            update_customer(
                customer_id,
                full_name=request.form.get("full_name", ""),
                email=request.form.get("email", ""),
                phone=request.form.get("phone", ""),
                address=request.form.get("address", ""),
                customer_category=request.form.get("customer_category", "residential"),
                tariff_plan_id=request.form.get("tariff_plan_id", type=int),
                is_active=bool(request.form.get("is_active")),
            )
            flash("Customer information updated.", "success")
            return redirect(url_for("customers.detail_customer", customer_id=customer_id))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template(
        "customers/form.html",
        customer=customer,
        tariffs=tariffs,
        categories=CUSTOMER_CATEGORIES,
        suggested_number=customer.customer_number,
        today=date.today().isoformat(),
    )


@customers_bp.route("/<int:customer_id>/toggle-status", methods=["POST"])
@role_required("admin", "staff")
def toggle_customer_status(customer_id: int):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        flash("Customer not found.", "warning")
        return redirect(url_for("customers.list_customers"))

    if customer.is_active:
        delete_or_deactivate_customer(customer_id, hard_delete=False)
        flash(f"Customer {customer.customer_number} deactivated.", "info")
    else:
        customer.is_active = True
        if customer.user:
            customer.user.is_active = True
        db.session.commit()
        flash(f"Customer {customer.customer_number} reactivated.", "success")
    return redirect(url_for("customers.detail_customer", customer_id=customer_id))


@customers_bp.route("/<int:customer_id>/delete", methods=["POST"])
@role_required("admin")
def delete_customer(customer_id: int):
    try:
        delete_or_deactivate_customer(customer_id, hard_delete=True)
        flash("Customer deleted permanently.", "success")
        return redirect(url_for("customers.list_customers"))
    except DomainError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("customers.detail_customer", customer_id=customer_id))


@customers_bp.route("/<int:customer_id>/meters/add", methods=["POST"])
@role_required("admin", "staff")
def add_meter(customer_id: int):
    try:
        inst_raw = request.form.get("installation_date")
        inst_date = date.fromisoformat(inst_raw) if inst_raw else date.today()
        meter = add_meter_to_customer(
            customer_id,
            meter_number=request.form.get("meter_number", ""),
            meter_type=request.form.get("meter_type", "digital"),
            initial_reading=request.form.get("initial_reading", "0"),
            installation_date=inst_date,
            location_notes=request.form.get("location_notes"),
        )
        flash(f"Meter {meter.meter_number} added successfully.", "success")
    except DomainError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("customers.detail_customer", customer_id=customer_id))


@customers_bp.route("/meters/<int:meter_id>/status", methods=["POST"])
@role_required("admin", "staff")
def update_meter_status(meter_id: int):
    meter = db.session.get(Meter, meter_id)
    if not meter:
        flash("Meter not found.", "warning")
        return redirect(url_for("customers.list_customers"))
    new_status = (request.form.get("status") or "").strip().lower()
    if new_status in ("active", "inactive", "faulty", "disconnected"):
        meter.status = new_status
        db.session.commit()
        flash(f"Meter {meter.meter_number} status updated to {new_status}.", "success")
    else:
        flash("Invalid meter status.", "danger")
    return redirect(url_for("customers.detail_customer", customer_id=meter.customer_id))
