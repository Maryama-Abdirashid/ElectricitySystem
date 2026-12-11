from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Bill, Customer, Payment, PaymentMethod
from app.services.exceptions import DomainError
from app.services.payment_service import record_payment
from app.services.pdf_service import generate_receipt_pdf
from app.services.security import ensure_customer_access, role_required

payments_bp = Blueprint("payments", __name__, url_prefix="/payments")


@payments_bp.route("/")
@login_required
def list_payments():
    q = (request.args.get("q") or "").strip()
    method_id = request.args.get("method_id", type=int)
    page = request.args.get("page", 1, type=int)

    query = db.session.query(Payment).join(Customer).join(Bill).join(PaymentMethod)

    if current_user.is_customer:
        if not current_user.customer_profile:
            return render_template("payments/list.html", payments=[], pagination=None, methods=[], q=q, method_id=method_id)
        query = query.filter(Payment.customer_id == current_user.customer_profile.id)
    elif q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                Payment.receipt_number.ilike(pattern),
                Bill.invoice_number.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.customer_number.ilike(pattern),
                Payment.transaction_reference.ilike(pattern),
            )
        )

    if method_id:
        query = query.filter(Payment.payment_method_id == method_id)

    pagination = query.order_by(Payment.payment_date.desc(), Payment.id.desc()).paginate(
        page=page, per_page=15, error_out=False
    )
    methods = db.session.query(PaymentMethod).filter_by(is_active=True).order_by(PaymentMethod.name).all()

    return render_template(
        "payments/list.html",
        payments=pagination.items,
        pagination=pagination,
        methods=methods,
        q=q,
        method_id=method_id,
    )


@payments_bp.route("/record", methods=["GET", "POST"])
@payments_bp.route("/record/<int:bill_id>", methods=["GET", "POST"])
@role_required("admin", "staff")
def record_payment_view(bill_id: int | None = None):
    open_bills = (
        db.session.query(Bill)
        .join(Customer)
        .filter(Bill.balance_due > 0)
        .order_by(Bill.due_date.asc(), Bill.id.desc())
        .all()
    )
    methods = db.session.query(PaymentMethod).filter_by(is_active=True).order_by(PaymentMethod.id).all()
    selected_bill = db.session.get(Bill, bill_id) if bill_id else None

    if request.method == "POST":
        target_bill_id = request.form.get("bill_id", type=int) or bill_id
        try:
            payment = record_payment(
                bill_id=target_bill_id,
                payment_method_id=request.form.get("payment_method_id", type=int),
                amount=request.form.get("amount"),
                transaction_reference=request.form.get("transaction_reference"),
                payer_phone=request.form.get("payer_phone"),
                received_by=current_user.id,
                notes=request.form.get("notes"),
            )
            flash(
                f"Payment recorded! Receipt {payment.receipt_number} issued.",
                "success",
            )
            return redirect(url_for("payments.receipt_view", payment_id=payment.id))
        except DomainError as exc:
            flash(str(exc), "danger")
            if target_bill_id:
                selected_bill = db.session.get(Bill, target_bill_id)

    return render_template(
        "payments/form.html",
        open_bills=open_bills,
        methods=methods,
        selected_bill=selected_bill,
    )


@payments_bp.route("/<int:payment_id>/receipt")
@login_required
def receipt_view(payment_id: int):
    payment = db.session.get(Payment, payment_id)
    if not payment:
        flash("Payment receipt not found.", "warning")
        return redirect(url_for("payments.list_payments"))
    ensure_customer_access(payment.customer_id)
    return render_template("payments/receipt.html", payment=payment)


@payments_bp.route("/<int:payment_id>/receipt/pdf")
@login_required
def download_receipt_pdf(payment_id: int):
    payment = db.session.get(Payment, payment_id)
    if not payment:
        flash("Payment receipt not found.", "warning")
        return redirect(url_for("payments.list_payments"))
    ensure_customer_access(payment.customer_id)
    pdf_buf = generate_receipt_pdf(payment)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{payment.receipt_number}.pdf",
    )
