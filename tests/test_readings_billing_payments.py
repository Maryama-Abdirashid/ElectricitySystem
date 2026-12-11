from decimal import Decimal

import pytest

from app.extensions import db
from app.models import Customer, PaymentMethod, TariffPlan
from app.services.billing_service import generate_bill_from_reading
from app.services.customer_service import create_customer
from app.services.exceptions import DuplicatePeriodError, ValidationError
from app.services.payment_service import record_payment
from app.services.pdf_service import generate_invoice_pdf, generate_receipt_pdf
from app.services.reading_service import record_meter_reading


def test_reading_billing_payment_end_to_end(app):
    with app.app_context():
        tariff = db.session.query(TariffPlan).filter_by(code="RES-STD").first()
        cust = create_customer(
            full_name="Test Metering Customer",
            email="metering.test@example.com",
            phone="+1-555-3333",
            address="12 Grid Lane",
            customer_category="residential",
            tariff_plan_id=tariff.id,
            meter_number="MTR-TEST-01",
            initial_reading="500.00",
        )
        meter = cust.primary_meter

        # Negative / regression reading validation
        with pytest.raises(ValidationError):
            record_meter_reading(
                meter_id=meter.id,
                billing_year=2027,
                billing_month=1,
                current_reading="450.00",
            )

        # Valid reading
        reading = record_meter_reading(
            meter_id=meter.id,
            billing_year=2027,
            billing_month=1,
            current_reading="750.00",
        )
        assert reading.previous_reading == Decimal("500.00")
        assert reading.units_consumed == Decimal("250.00")

        # Duplicate period rejected
        with pytest.raises(DuplicatePeriodError):
            record_meter_reading(
                meter_id=meter.id,
                billing_year=2027,
                billing_month=1,
                current_reading="800.00",
            )

        # Generate bill: 250 * 0.18 = 45.00
        bill = generate_bill_from_reading(reading.id)
        assert bill.total_amount == Decimal("45.00")
        assert bill.balance_due == Decimal("45.00")
        assert bill.status == "unpaid"

        # Duplicate bill rejected
        with pytest.raises(DuplicatePeriodError):
            generate_bill_from_reading(reading.id)

        cash = db.session.query(PaymentMethod).filter_by(code="cash").first()
        momo = db.session.query(PaymentMethod).filter_by(code="mobile_money").first()

        # Mobile money without reference rejected
        with pytest.raises(ValidationError):
            record_payment(
                bill_id=bill.id,
                payment_method_id=momo.id,
                amount="20.00",
                payer_phone="+1-555-3333",
            )

        # Partial payment with cash
        p1 = record_payment(bill_id=bill.id, payment_method_id=cash.id, amount="20.00")
        db.session.refresh(bill)
        assert bill.status == "partial"
        assert bill.amount_paid == Decimal("20.00")
        assert bill.balance_due == Decimal("25.00")

        # Overpayment rejected
        with pytest.raises(ValidationError):
            record_payment(bill_id=bill.id, payment_method_id=cash.id, amount="30.00")

        # Finalize with Mobile Money
        p2 = record_payment(
            bill_id=bill.id,
            payment_method_id=momo.id,
            amount="25.00",
            transaction_reference="MOMO-TEST-991",
            payer_phone="+1-555-3333",
        )
        db.session.refresh(bill)
        assert bill.status == "paid"
        assert bill.balance_due == Decimal("0.00")

        # Verify PDF generation outputs valid PDF header
        inv_pdf = generate_invoice_pdf(bill).read()
        rcp_pdf = generate_receipt_pdf(p2).read()
        assert inv_pdf.startswith(b"%PDF-")
        assert rcp_pdf.startswith(b"%PDF-")
