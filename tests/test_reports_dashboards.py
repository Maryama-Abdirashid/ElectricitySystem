def test_dashboards_and_reports_routes(auth_client):
    admin = auth_client("admin", "Admin@123")

    assert admin.get("/dashboard").status_code == 200
    assert admin.get("/api/dashboard/chart-data").status_code == 200

    report_types = [
        "daily_revenue",
        "monthly_revenue",
        "annual_revenue",
        "customer_billing",
        "unpaid_bills",
        "consumption",
        "payment_transactions",
    ]
    for rtype in report_types:
        resp = admin.get(f"/reports/?type={rtype}")
        assert resp.status_code == 200
        pdf_resp = admin.get(f"/reports/export/{rtype}/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.data.startswith(b"%PDF-")
