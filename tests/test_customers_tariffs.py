import pytest

from app.extensions import db
from app.models import Customer, TariffPlan
from app.services.customer_service import (
    create_customer,
    delete_or_deactivate_customer,
    update_customer,
)
from app.services.exceptions import ValidationError
from app.services.tariff_service import create_tariff, update_tariff


def test_create_update_deactivate_customer(app):
    with app.app_context():
        res_tariff = db.session.query(TariffPlan).filter_by(code="RES-STD").first()
        cust = create_customer(
            full_name="Diana Prince",
            email="diana.prince@example.com",
            phone="+1-555-7777",
            address="77 Amazon Way",
            customer_category="residential",
            tariff_plan_id=res_tariff.id,
            meter_number="MTR-99001",
            meter_type="smart",
            initial_reading="150.00",
            create_portal_account=True,
            portal_username="diana_p",
            portal_password="Password123",
        )
        assert cust.customer_number.startswith("CUST-")
        assert cust.primary_meter.meter_number == "MTR-99001"
        assert cust.user is not None
        assert cust.user.is_customer

        updated = update_customer(
            cust.id,
            full_name="Diana Prince-Updated",
            email="diana.prince@example.com",
            phone="+1-555-8888",
            address="78 Amazon Way",
            customer_category="residential",
            tariff_plan_id=res_tariff.id,
            is_active=True,
        )
        assert updated.full_name == "Diana Prince-Updated"

        # Deactivate & delete (since no readings/bills exist yet)
        assert delete_or_deactivate_customer(cust.id, hard_delete=False) == "deactivated"
        assert not db.session.get(Customer, cust.id).is_active
        assert delete_or_deactivate_customer(cust.id, hard_delete=True) == "deleted"
        assert db.session.get(Customer, cust.id) is None


def test_cannot_delete_customer_with_financial_history(app):
    with app.app_context():
        cust1 = db.session.query(Customer).filter_by(customer_number="CUST-0001").first()
        with pytest.raises(ValidationError):
            delete_or_deactivate_customer(cust1.id, hard_delete=True)


def test_tariff_creation_and_update(app):
    with app.app_context():
        t = create_tariff(
            name="Residential Peak",
            code="RES-PK",
            customer_category="residential",
            price_per_kwh="0.2250",
            is_active=True,
            is_default=False,
        )
        assert str(t.price_per_kwh) == "0.2250"

        t2 = update_tariff(
            t.id,
            name="Residential Peak Plus",
            code="RES-PK",
            customer_category="residential",
            price_per_kwh="0.2350",
            is_active=True,
            is_default=False,
        )
        assert t2.name == "Residential Peak Plus"
        assert str(t2.price_per_kwh) == "0.2350"
