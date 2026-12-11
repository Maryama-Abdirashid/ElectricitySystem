from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.extensions import db
from app.models import (
    Bill,
    Customer,
    Meter,
    MeterReading,
    Payment,
    PaymentMethod,
    Role,
    SystemSetting,
    TariffPlan,
    User,
)
from app.services.billing_service import compute_bill_amount


def seed_reference_data() -> None:
    """Seed core roles, payment methods, system settings, and default tariff plans idempotently."""
    roles_spec = [
        ("admin", "System administrator with full access"),
        ("staff", "Operations staff managing customers, readings, bills, and payments"),
        ("customer", "Utility customer with self-service portal access"),
    ]
    for name, desc in roles_spec:
        if not db.session.query(Role).filter_by(name=name).first():
            db.session.add(Role(name=name, description=desc))

    methods_spec = [
        ("Cash", "cash", "Over-the-counter cash payment", False),
        ("Mobile Money", "mobile_money", "Mobile wallet transfer (M-Pesa / Airtel / MTN)", True),
        ("Bank Transfer", "bank_transfer", "Direct bank wire or EFT", True),
    ]
    for name, code, desc, req_ref in methods_spec:
        if not db.session.query(PaymentMethod).filter_by(code=code).first():
            db.session.add(
                PaymentMethod(
                    name=name,
                    code=code,
                    description=desc,
                    requires_reference=req_ref,
                    is_active=True,
                )
            )

    settings_spec = [
        ("company_name", "VoltGrid Power Utility", "string", "Utility organization name on invoices & PDFs"),
        ("company_address", "100 Energy Plaza, Metro City", "string", "Utility headquarters address"),
        ("company_phone", "+1 (555) 234-5678", "string", "Billing support telephone"),
        ("company_email", "billing@voltgrid.local", "string", "Billing support email"),
        ("currency_symbol", "$", "string", "Currency symbol displayed across bills and reports"),
        ("default_due_days", "15", "integer", "Default number of days before bill due date"),
        ("invoice_prefix", "INV", "string", "Prefix for generated invoice numbers"),
        ("receipt_prefix", "RCP", "string", "Prefix for generated payment receipt numbers"),
    ]
    for key, val, stype, desc in settings_spec:
        if not db.session.query(SystemSetting).filter_by(setting_key=key).first():
            db.session.add(
                SystemSetting(
                    setting_key=key,
                    setting_value=val,
                    setting_type=stype,
                    description=desc,
                )
            )

    db.session.flush()

    tariffs_spec = [
        ("Residential Standard", "RES-STD", "residential", Decimal("0.1800"), True, "Standard household tariff"),
        ("Residential Lifeline", "RES-LIF", "residential", Decimal("0.1400"), False, "Low-consumption household rate"),
        ("Commercial Business", "COM-STD", "commercial", Decimal("0.2400"), True, "Retail & office tariff"),
        ("Industrial Power", "IND-STD", "industrial", Decimal("0.2100"), True, "Heavy industrial three-phase rate"),
        ("Institutional Public", "INS-STD", "institutional", Decimal("0.1600"), True, "Schools, clinics & public facilities"),
    ]
    for name, code, cat, rate, is_def, desc in tariffs_spec:
        if not db.session.query(TariffPlan).filter_by(code=code).first():
            db.session.add(
                TariffPlan(
                    name=name,
                    code=code,
                    customer_category=cat,
                    price_per_kwh=rate,
                    effective_from=date(2026, 1, 1),
                    is_active=True,
                    is_default=is_def,
                    description=desc,
                )
            )

    db.session.commit()


def seed_sample_data() -> None:
    """Seed sample users, customers, meters, historical readings, bills, and payments."""
    seed_reference_data()

    admin_role = db.session.query(Role).filter_by(name="admin").first()
    staff_role = db.session.query(Role).filter_by(name="staff").first()
    customer_role = db.session.query(Role).filter_by(name="customer").first()

    if not db.session.query(User).filter_by(username="admin").first():
        admin_user = User(
            role_id=admin_role.id,
            username="admin",
            email="admin@voltgrid.local",
            full_name="System Administrator",
            phone="+1-555-0100",
            is_active=True,
        )
        admin_user.set_password("Admin@123")
        db.session.add(admin_user)

    if not db.session.query(User).filter_by(username="staff").first():
        staff_user = User(
            role_id=staff_role.id,
            username="staff",
            email="staff@voltgrid.local",
            full_name="Grace Billing Officer",
            phone="+1-555-0101",
            is_active=True,
        )
        staff_user.set_password("Staff@123")
        db.session.add(staff_user)

    db.session.flush()

    if db.session.query(Customer).count() > 0:
        db.session.commit()
        return

    admin_user = db.session.query(User).filter_by(username="admin").first()
    staff_user = db.session.query(User).filter_by(username="staff").first()
    res_tariff = db.session.query(TariffPlan).filter_by(code="RES-STD").first()
    com_tariff = db.session.query(TariffPlan).filter_by(code="COM-STD").first()
    ind_tariff = db.session.query(TariffPlan).filter_by(code="IND-STD").first()
    ins_tariff = db.session.query(TariffPlan).filter_by(code="INS-STD").first()

    cash_method = db.session.query(PaymentMethod).filter_by(code="cash").first()
    momo_method = db.session.query(PaymentMethod).filter_by(code="mobile_money").first()

    customers_spec = [
        ("CUST-0001", "Alice Johnson", "alice.johnson@example.com", "+1-555-1001", "42 Oakwood Avenue, North District", "residential", res_tariff, "MTR-10001", "smart", "customer1"),
        ("CUST-0002", "Brian Carter", "brian.carter@example.com", "+1-555-1002", "18 Maple Street, Eastgate", "residential", res_tariff, "MTR-10002", "digital", "customer2"),
        ("CUST-0003", "Horizon Bakery Ltd", "accounts@horizonbakery.example.com", "+1-555-1003", "210 Market Square, Downtown", "commercial", com_tariff, "MTR-20001", "three_phase", None),
        ("CUST-0004", "Apex Steelworks", "power@apexsteel.example.com", "+1-555-1004", "88 Industrial Park Rd", "industrial", ind_tariff, "MTR-30001", "three_phase", None),
        ("CUST-0005", "Metro Community Clinic", "finance@metroclinic.example.com", "+1-555-1005", "15 Civic Center Blvd", "institutional", ins_tariff, "MTR-40001", "smart", None),
    ]

    created_meters = []
    for cust_no, name, email, phone, addr, cat, tariff, meter_no, mtype, portal_uname in customers_spec:
        portal_uid = None
        if portal_uname:
            u = User(
                role_id=customer_role.id,
                username=portal_uname,
                email=email,
                full_name=name,
                phone=phone,
                is_active=True,
            )
            u.set_password("Customer@123")
            db.session.add(u)
            db.session.flush()
            portal_uid = u.id

        cust = Customer(
            user_id=portal_uid,
            customer_number=cust_no,
            full_name=name,
            email=email,
            phone=phone,
            address=addr,
            customer_category=cat,
            tariff_plan_id=tariff.id,
            is_active=True,
            created_by=admin_user.id if admin_user else None,
        )
        db.session.add(cust)
        db.session.flush()

        meter = Meter(
            customer_id=cust.id,
            meter_number=meter_no,
            meter_type=mtype,
            initial_reading=Decimal("1000.00"),
            installation_date=date(2026, 1, 1),
            location_notes="Main service entrance",
            status="active",
        )
        db.session.add(meter)
        db.session.flush()
        created_meters.append((cust, meter, tariff))

    # Generate 6 months of readings, bills, and payments for realistic dashboard & reports
    today = date.today()
    base_year = today.year
    periods = []
    for offset in range(5, -1, -1):
        m = today.month - offset
        y = base_year
        while m <= 0:
            m += 12
            y -= 1
        periods.append((y, m))

    monthly_usages = {
        "residential": [Decimal("240.00"), Decimal("265.00"), Decimal("290.00"), Decimal("255.00"), Decimal("310.00"), Decimal("285.00")],
        "commercial": [Decimal("1150.00"), Decimal("1280.00"), Decimal("1340.00"), Decimal("1210.00"), Decimal("1420.00"), Decimal("1390.00")],
        "industrial": [Decimal("4200.00"), Decimal("4450.00"), Decimal("4600.00"), Decimal("4100.00"), Decimal("4800.00"), Decimal("4720.00")],
        "institutional": [Decimal("860.00"), Decimal("910.00"), Decimal("940.00"), Decimal("880.00"), Decimal("970.00"), Decimal("920.00")],
    }

    inv_seq = 1
    rcp_seq = 1
    for cust, meter, tariff in created_meters:
        prev = Decimal(meter.initial_reading)
        usages = monthly_usages[cust.customer_category]
        for idx, (yr, mo) in enumerate(periods):
            units = usages[idx]
            curr = prev + units
            r_date = date(yr, mo, 25 if mo != 2 else 24)
            reading = MeterReading(
                meter_id=meter.id,
                customer_id=cust.id,
                billing_year=yr,
                billing_month=mo,
                previous_reading=prev,
                current_reading=curr,
                units_consumed=units,
                reading_date=r_date,
                recorded_by=staff_user.id if staff_user else None,
            )
            db.session.add(reading)
            db.session.flush()
            prev = curr

            total_amt = compute_bill_amount(units, tariff.price_per_kwh)
            b_date = date(yr, mo, 26 if mo != 2 else 25)
            d_date = b_date + timedelta(days=15)

            # Make earlier months paid, month 4 partial for some, latest month unpaid/partial
            if idx < 4:
                paid_amt = total_amt
                status = "paid"
            elif idx == 4 and cust.customer_number in ("CUST-0001", "CUST-0003"):
                paid_amt = (total_amt / Decimal("2")).quantize(Decimal("0.01"))
                status = "partial"
            elif idx == 4:
                paid_amt = total_amt
                status = "paid"
            else:
                paid_amt = Decimal("0.00")
                status = "overdue" if d_date < today else "unpaid"

            bill = Bill(
                invoice_number=f"INV-{yr:04d}{mo:02d}-{inv_seq:04d}",
                customer_id=cust.id,
                meter_id=meter.id,
                reading_id=reading.id,
                tariff_plan_id=tariff.id,
                billing_year=yr,
                billing_month=mo,
                previous_reading=reading.previous_reading,
                current_reading=reading.current_reading,
                units_consumed=units,
                price_per_kwh=tariff.price_per_kwh,
                total_amount=total_amt,
                amount_paid=paid_amt,
                balance_due=(total_amt - paid_amt).quantize(Decimal("0.01")),
                billing_date=b_date,
                due_date=d_date,
                status=status,
                generated_by=staff_user.id if staff_user else None,
            )
            inv_seq += 1
            db.session.add(bill)
            db.session.flush()

            if paid_amt > Decimal("0.00"):
                use_momo = (idx % 2 == 1)
                method = momo_method if use_momo else cash_method
                pay_dt = datetime(yr, mo, min(b_date.day + 2, 28), 10, 30, tzinfo=timezone.utc)
                payment = Payment(
                    receipt_number=f"RCP-{yr:04d}{mo:02d}-{rcp_seq:04d}",
                    bill_id=bill.id,
                    customer_id=cust.id,
                    payment_method_id=method.id,
                    amount=paid_amt,
                    payment_date=pay_dt,
                    transaction_reference=f"MOMO-{yr}{mo:02d}-{rcp_seq:04d}" if use_momo else None,
                    payer_phone=cust.phone if use_momo else None,
                    received_by=staff_user.id if staff_user else None,
                    notes="Seeded historical payment",
                )
                rcp_seq += 1
                db.session.add(payment)

    db.session.commit()
