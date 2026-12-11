from app.extensions import db
from app.models import Bill, Customer, Payment, User


def test_password_hashing(app):
    with app.app_context():
        admin = db.session.query(User).filter_by(username="admin").first()
        assert admin is not None
        assert admin.password_hash != "Admin@123"
        assert admin.check_password("Admin@123")
        assert not admin.check_password("wrong-password")


def test_login_logout_flow(client):
    resp = client.post("/login", data={"username": "admin", "password": "wrong"}, follow_redirects=True)
    assert resp.status_code == 401
    assert b"Invalid username/email or password" in resp.data

    resp = client.post("/login", data={"username": "admin", "password": "Admin@123"}, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Administrator Dashboard" in resp.data

    resp = client.post("/logout", follow_redirects=True)
    assert resp.status_code == 200
    assert b"Sign In" in resp.data


def test_rbac_role_isolation(auth_client):
    staff_client = auth_client("staff", "Staff@123")
    assert staff_client.get("/dashboard").status_code == 200
    assert staff_client.get("/customers/").status_code == 200
    # Staff cannot access admin-only routes
    assert staff_client.get("/admin/users").status_code == 403
    assert staff_client.get("/admin/settings").status_code == 403
    assert staff_client.get("/tariffs/new").status_code == 403
    assert staff_client.get("/reports/?type=daily_revenue").status_code == 403

    cust_client = auth_client("customer1", "Customer@123")
    assert cust_client.get("/dashboard").status_code == 200
    assert cust_client.get("/customers/").status_code == 403
    assert cust_client.get("/readings/new").status_code == 403
    assert cust_client.get("/payments/record").status_code == 403
    assert cust_client.get("/reports/").status_code == 403


def test_customer_financial_isolation(app, auth_client):
    cust1_client = auth_client("customer1", "Customer@123")
    with app.app_context():
        c1 = db.session.query(Customer).filter_by(customer_number="CUST-0001").first()
        c2 = db.session.query(Customer).filter_by(customer_number="CUST-0002").first()
        c1_bill = db.session.query(Bill).filter_by(customer_id=c1.id).first()
        c2_bill = db.session.query(Bill).filter_by(customer_id=c2.id).first()
        c2_pay = db.session.query(Payment).filter_by(customer_id=c2.id).first()

    assert cust1_client.get(f"/bills/{c1_bill.id}").status_code == 200
    assert cust1_client.get(f"/bills/{c2_bill.id}").status_code == 403
    assert cust1_client.get(f"/bills/{c2_bill.id}/pdf").status_code == 403
    assert cust1_client.get(f"/customers/{c2.id}").status_code == 403
    assert cust1_client.get(f"/payments/{c2_pay.id}/receipt").status_code == 403
