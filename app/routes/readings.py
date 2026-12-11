from datetime import date

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Customer, Meter, MeterReading
from app.services.billing_service import generate_bill_from_reading
from app.services.exceptions import DomainError
from app.services.reading_service import get_suggested_previous_reading, record_meter_reading
from app.services.security import role_required

readings_bp = Blueprint("readings", __name__, url_prefix="/readings")


@readings_bp.route("/")
@login_required
def list_readings():
    q = (request.args.get("q") or "").strip()
    year = request.args.get("year", type=int)
    month = request.args.get("month", type=int)
    page = request.args.get("page", 1, type=int)

    query = db.session.query(MeterReading).join(Customer).join(Meter)

    if current_user.is_customer:
        if not current_user.customer_profile:
            return render_template("readings/list.html", readings=[], pagination=None, q=q, year=year, month=month)
        query = query.filter(MeterReading.customer_id == current_user.customer_profile.id)

    if q and not current_user.is_customer:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                Customer.full_name.ilike(pattern),
                Customer.customer_number.ilike(pattern),
                Meter.meter_number.ilike(pattern),
            )
        )
    if year:
        query = query.filter(MeterReading.billing_year == year)
    if month:
        query = query.filter(MeterReading.billing_month == month)

    pagination = query.order_by(
        MeterReading.billing_year.desc(),
        MeterReading.billing_month.desc(),
        MeterReading.id.desc(),
    ).paginate(page=page, per_page=15, error_out=False)

    return render_template(
        "readings/list.html",
        readings=pagination.items,
        pagination=pagination,
        q=q,
        year=year,
        month=month,
    )


@readings_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "staff")
def new_reading():
    meters = (
        db.session.query(Meter)
        .join(Customer)
        .filter(Meter.status == "active", Customer.is_active.is_(True))
        .order_by(Customer.full_name, Meter.meter_number)
        .all()
    )
    today = date.today()

    if request.method == "POST":
        try:
            meter_id = request.form.get("meter_id", type=int)
            billing_year = request.form.get("billing_year", type=int)
            billing_month = request.form.get("billing_month", type=int)
            prev_raw = request.form.get("previous_reading")
            curr_raw = request.form.get("current_reading")
            r_date_raw = request.form.get("reading_date")
            r_date = date.fromisoformat(r_date_raw) if r_date_raw else today
            auto_bill = bool(request.form.get("auto_generate_bill"))

            reading = record_meter_reading(
                meter_id=meter_id,
                billing_year=billing_year,
                billing_month=billing_month,
                previous_reading=prev_raw,
                current_reading=curr_raw,
                reading_date=r_date,
                recorded_by=current_user.id,
                notes=request.form.get("notes"),
            )

            if auto_bill:
                bill = generate_bill_from_reading(reading.id, generated_by=current_user.id)
                flash(
                    f"Reading recorded ({reading.units_consumed} kWh) and invoice {bill.invoice_number} generated.",
                    "success",
                )
                return redirect(url_for("bills.detail_bill", bill_id=bill.id))

            flash(
                f"Meter reading recorded: {reading.units_consumed} kWh consumed for {reading.period_label}.",
                "success",
            )
            return redirect(url_for("readings.list_readings"))
        except DomainError as exc:
            flash(str(exc), "danger")

    return render_template(
        "readings/form.html",
        meters=meters,
        default_year=today.year,
        default_month=today.month,
        today=today.isoformat(),
    )


@readings_bp.route("/api/meter/<int:meter_id>/previous")
@role_required("admin", "staff")
def api_previous_reading(meter_id: int):
    meter = db.session.get(Meter, meter_id)
    if not meter:
        return jsonify({"error": "Meter not found"}), 404
    prev = get_suggested_previous_reading(meter_id)
    tariff = meter.customer.tariff_plan
    return jsonify({
        "meter_id": meter.id,
        "meter_number": meter.meter_number,
        "customer_name": meter.customer.full_name,
        "previous_reading": f"{prev:.2f}",
        "price_per_kwh": f"{tariff.price_per_kwh:.4f}" if tariff else "0.0000",
        "tariff_name": tariff.name if tariff else "",
    })
