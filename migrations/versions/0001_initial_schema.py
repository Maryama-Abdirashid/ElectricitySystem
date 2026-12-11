"""Initial PostgreSQL schema for Electricity Billing Management System.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-11
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "payment_methods",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("requires_reference", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_payment_methods_code", "payment_methods", ["code"], unique=True)
    op.create_index("ix_payment_methods_is_active", "payment_methods", ["is_active"], unique=False)

    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=30), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_is_active", "users", ["is_active"], unique=False)
    op.create_index("ix_users_role_active", "users", ["role_id", "is_active"], unique=False)
    op.create_index("ix_users_role_id", "users", ["role_id"], unique=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("setting_key", sa.String(length=80), nullable=False),
        sa.Column("setting_value", sa.Text(), nullable=False),
        sa.Column("setting_type", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("setting_type IN ('string', 'integer', 'decimal', 'boolean')", name="ck_setting_type_valid"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_system_settings_setting_key", "system_settings", ["setting_key"], unique=True)

    op.create_table(
        "tariff_plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("customer_category", sa.String(length=30), nullable=False),
        sa.Column("price_per_kwh", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("customer_category IN ('residential', 'commercial', 'industrial', 'institutional')", name="ck_tariff_category_valid"),
        sa.CheckConstraint("price_per_kwh > 0", name="ck_tariff_price_positive"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_tariff_category_active", "tariff_plans", ["customer_category", "is_active"], unique=False)
    op.create_index("ix_tariff_plans_code", "tariff_plans", ["code"], unique=True)
    op.create_index("ix_tariff_plans_customer_category", "tariff_plans", ["customer_category"], unique=False)
    op.create_index("ix_tariff_plans_is_active", "tariff_plans", ["is_active"], unique=False)

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("customer_number", sa.String(length=30), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("customer_category", sa.String(length=30), nullable=False),
        sa.Column("tariff_plan_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("customer_category IN ('residential', 'commercial', 'industrial', 'institutional')", name="ck_customer_category_valid"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["tariff_plan_id"], ["tariff_plans.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_customers_active_category", "customers", ["is_active", "customer_category"], unique=False)
    op.create_index("ix_customers_customer_category", "customers", ["customer_category"], unique=False)
    op.create_index("ix_customers_customer_number", "customers", ["customer_number"], unique=True)
    op.create_index("ix_customers_email", "customers", ["email"], unique=True)
    op.create_index("ix_customers_full_name", "customers", ["full_name"], unique=False)
    op.create_index("ix_customers_is_active", "customers", ["is_active"], unique=False)
    op.create_index("ix_customers_phone", "customers", ["phone"], unique=False)
    op.create_index("ix_customers_tariff_plan_id", "customers", ["tariff_plan_id"], unique=False)

    op.create_table(
        "meters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("meter_number", sa.String(length=50), nullable=False),
        sa.Column("meter_type", sa.String(length=30), nullable=False),
        sa.Column("initial_reading", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("installation_date", sa.Date(), nullable=False),
        sa.Column("location_notes", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("initial_reading >= 0", name="ck_meter_initial_reading_non_neg"),
        sa.CheckConstraint("meter_type IN ('digital', 'smart', 'analog', 'three_phase')", name="ck_meter_type_valid"),
        sa.CheckConstraint("status IN ('active', 'inactive', 'faulty', 'disconnected')", name="ck_meter_status_valid"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meters_customer_id", "meters", ["customer_id"], unique=False)
    op.create_index("ix_meters_meter_number", "meters", ["meter_number"], unique=True)
    op.create_index("ix_meters_status", "meters", ["status"], unique=False)

    op.create_table(
        "meter_readings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("billing_year", sa.Integer(), nullable=False),
        sa.Column("billing_month", sa.Integer(), nullable=False),
        sa.Column("previous_reading", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("current_reading", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("units_consumed", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("reading_date", sa.Date(), nullable=False),
        sa.Column("recorded_by", sa.Integer(), nullable=True),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("billing_month BETWEEN 1 AND 12", name="ck_reading_month_valid"),
        sa.CheckConstraint("billing_year BETWEEN 2000 AND 2100", name="ck_reading_year_valid"),
        sa.CheckConstraint("current_reading >= previous_reading", name="ck_reading_curr_ge_prev"),
        sa.CheckConstraint("previous_reading >= 0", name="ck_reading_prev_non_neg"),
        sa.CheckConstraint("units_consumed = current_reading - previous_reading AND units_consumed >= 0", name="ck_reading_units_formula"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meter_id", "billing_year", "billing_month", name="uq_meter_reading_period"),
    )
    op.create_index("ix_meter_readings_customer_id", "meter_readings", ["customer_id"], unique=False)
    op.create_index("ix_meter_readings_meter_id", "meter_readings", ["meter_id"], unique=False)
    op.create_index("ix_meter_readings_reading_date", "meter_readings", ["reading_date"], unique=False)
    op.create_index("ix_readings_period", "meter_readings", ["billing_year", "billing_month"], unique=False)

    op.create_table(
        "bills",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("invoice_number", sa.String(length=40), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("meter_id", sa.Integer(), nullable=False),
        sa.Column("reading_id", sa.Integer(), nullable=False),
        sa.Column("tariff_plan_id", sa.Integer(), nullable=False),
        sa.Column("billing_year", sa.Integer(), nullable=False),
        sa.Column("billing_month", sa.Integer(), nullable=False),
        sa.Column("previous_reading", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("current_reading", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("units_consumed", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("price_per_kwh", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("billing_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("generated_by", sa.Integer(), nullable=True),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("amount_paid >= 0 AND amount_paid <= total_amount", name="ck_bill_paid_bounds"),
        sa.CheckConstraint("balance_due >= 0", name="ck_bill_balance_non_neg"),
        sa.CheckConstraint("billing_month BETWEEN 1 AND 12", name="ck_bill_month_valid"),
        sa.CheckConstraint("billing_year BETWEEN 2000 AND 2100", name="ck_bill_year_valid"),
        sa.CheckConstraint("price_per_kwh > 0", name="ck_bill_price_positive"),
        sa.CheckConstraint("status IN ('unpaid', 'partial', 'paid', 'overdue')", name="ck_bill_status_valid"),
        sa.CheckConstraint("total_amount >= 0", name="ck_bill_total_non_neg"),
        sa.CheckConstraint("units_consumed >= 0", name="ck_bill_units_non_neg"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["generated_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reading_id"], ["meter_readings.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tariff_plan_id"], ["tariff_plans.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meter_id", "billing_year", "billing_month", name="uq_bill_meter_period"),
        sa.UniqueConstraint("reading_id"),
    )
    op.create_index("ix_bills_billing_date", "bills", ["billing_date"], unique=False)
    op.create_index("ix_bills_customer_id", "bills", ["customer_id"], unique=False)
    op.create_index("ix_bills_customer_status", "bills", ["customer_id", "status"], unique=False)
    op.create_index("ix_bills_due_date", "bills", ["due_date"], unique=False)
    op.create_index("ix_bills_invoice_number", "bills", ["invoice_number"], unique=True)
    op.create_index("ix_bills_meter_id", "bills", ["meter_id"], unique=False)
    op.create_index("ix_bills_period", "bills", ["billing_year", "billing_month"], unique=False)
    op.create_index("ix_bills_status", "bills", ["status"], unique=False)

    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("receipt_number", sa.String(length=40), nullable=False),
        sa.Column("bill_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("payment_method_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("payment_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("transaction_reference", sa.String(length=100), nullable=True),
        sa.Column("payer_phone", sa.String(length=30), nullable=True),
        sa.Column("received_by", sa.Integer(), nullable=True),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_payment_amount_positive"),
        sa.ForeignKeyConstraint(["bill_id"], ["bills.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payment_method_id"], ["payment_methods.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["received_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_payments_bill_id", "payments", ["bill_id"], unique=False)
    op.create_index("ix_payments_customer_date", "payments", ["customer_id", "payment_date"], unique=False)
    op.create_index("ix_payments_customer_id", "payments", ["customer_id"], unique=False)
    op.create_index("ix_payments_payment_date", "payments", ["payment_date"], unique=False)
    op.create_index("ix_payments_payment_method_id", "payments", ["payment_method_id"], unique=False)
    op.create_index("ix_payments_receipt_number", "payments", ["receipt_number"], unique=True)


def downgrade():
    op.drop_table("payments")
    op.drop_table("bills")
    op.drop_table("meter_readings")
    op.drop_table("meters")
    op.drop_table("customers")
    op.drop_table("tariff_plans")
    op.drop_table("system_settings")
    op.drop_table("users")
    op.drop_table("roles")
    op.drop_table("payment_methods")
