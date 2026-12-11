from datetime import date

from flask import Blueprint, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.services.billing_service import sync_overdue_statuses
from app.services.report_service import (
    get_admin_staff_dashboard_data,
    get_customer_dashboard_data,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("auth.login"))


@dashboard_bp.route("/dashboard")
@login_required
def index():
    sync_overdue_statuses()

    if current_user.is_customer:
        if not current_user.customer_profile:
            return render_template("dashboard/customer_unlinked.html")
        data = get_customer_dashboard_data(current_user.customer_profile.id)
        return render_template("dashboard/customer.html", data=data)

    year_param = request.args.get("year", type=int) or date.today().year
    data = get_admin_staff_dashboard_data(year=year_param)
    template = "dashboard/admin.html" if current_user.is_admin else "dashboard/staff.html"
    return render_template(template, data=data)


@dashboard_bp.route("/api/dashboard/chart-data")
@login_required
def chart_data():
    if current_user.is_customer:
        if not current_user.customer_profile:
            return jsonify({"labels": [], "units": []})
        data = get_customer_dashboard_data(current_user.customer_profile.id)
        return jsonify({
            "labels": data["chart_labels"],
            "units": data["chart_units"],
        })

    year = request.args.get("year", type=int) or date.today().year
    data = get_admin_staff_dashboard_data(year=year)
    return jsonify({
        "year": data["target_year"],
        "months": data["chart_months"],
        "revenue": data["chart_monthly_revenue"],
        "billed": data["chart_monthly_billed"],
        "status_counts": data["status_counts"],
    })
