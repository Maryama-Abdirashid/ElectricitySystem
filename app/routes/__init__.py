from app.routes.admin import admin_bp
from app.routes.auth import auth_bp
from app.routes.bills import bills_bp
from app.routes.customers import customers_bp
from app.routes.dashboard import dashboard_bp
from app.routes.payments import payments_bp
from app.routes.readings import readings_bp
from app.routes.reports import reports_bp
from app.routes.tariffs import tariffs_bp

ALL_BLUEPRINTS = [
    auth_bp,
    dashboard_bp,
    customers_bp,
    tariffs_bp,
    readings_bp,
    bills_bp,
    payments_bp,
    reports_bp,
    admin_bp,
]
