-- PostgreSQL Schema for Electricity Billing Management System

CREATE TABLE payment_methods (
	id SERIAL NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	code VARCHAR(30) NOT NULL, 
	description VARCHAR(255), 
	requires_reference BOOLEAN NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);
CREATE UNIQUE INDEX ix_payment_methods_code ON payment_methods (code);
CREATE INDEX ix_payment_methods_is_active ON payment_methods (is_active);

CREATE TABLE roles (
	id SERIAL NOT NULL, 
	name VARCHAR(30) NOT NULL, 
	description VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_roles_name ON roles (name);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	role_id INTEGER NOT NULL, 
	username VARCHAR(64) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	phone VARCHAR(30), 
	password_hash VARCHAR(255) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE RESTRICT
);
CREATE INDEX ix_users_is_active ON users (is_active);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE INDEX ix_users_role_id ON users (role_id);
CREATE UNIQUE INDEX ix_users_username ON users (username);
CREATE INDEX ix_users_role_active ON users (role_id, is_active);

CREATE TABLE system_settings (
	id SERIAL NOT NULL, 
	setting_key VARCHAR(80) NOT NULL, 
	setting_value TEXT NOT NULL, 
	setting_type VARCHAR(20) NOT NULL, 
	description VARCHAR(255), 
	updated_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_setting_type_valid CHECK (setting_type IN ('string', 'integer', 'decimal', 'boolean')), 
	FOREIGN KEY(updated_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX ix_system_settings_setting_key ON system_settings (setting_key);

CREATE TABLE tariff_plans (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	code VARCHAR(30) NOT NULL, 
	customer_category VARCHAR(30) NOT NULL, 
	price_per_kwh NUMERIC(10, 4) NOT NULL, 
	description TEXT, 
	effective_from DATE NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	is_default BOOLEAN NOT NULL, 
	created_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_tariff_price_positive CHECK (price_per_kwh > 0), 
	CONSTRAINT ck_tariff_category_valid CHECK (customer_category IN ('residential', 'commercial', 'industrial', 'institutional')), 
	UNIQUE (name), 
	FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_tariff_plans_customer_category ON tariff_plans (customer_category);
CREATE UNIQUE INDEX ix_tariff_plans_code ON tariff_plans (code);
CREATE INDEX ix_tariff_category_active ON tariff_plans (customer_category, is_active);
CREATE INDEX ix_tariff_plans_is_active ON tariff_plans (is_active);

CREATE TABLE customers (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	customer_number VARCHAR(30) NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	phone VARCHAR(30) NOT NULL, 
	address TEXT NOT NULL, 
	customer_category VARCHAR(30) NOT NULL, 
	tariff_plan_id INTEGER NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_customer_category_valid CHECK (customer_category IN ('residential', 'commercial', 'industrial', 'institutional')), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	FOREIGN KEY(tariff_plan_id) REFERENCES tariff_plans (id) ON DELETE RESTRICT, 
	FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX ix_customers_customer_number ON customers (customer_number);
CREATE INDEX ix_customers_is_active ON customers (is_active);
CREATE INDEX ix_customers_customer_category ON customers (customer_category);
CREATE INDEX ix_customers_tariff_plan_id ON customers (tariff_plan_id);
CREATE INDEX ix_customers_phone ON customers (phone);
CREATE INDEX ix_customers_active_category ON customers (is_active, customer_category);
CREATE INDEX ix_customers_full_name ON customers (full_name);
CREATE UNIQUE INDEX ix_customers_email ON customers (email);

CREATE TABLE meters (
	id SERIAL NOT NULL, 
	customer_id INTEGER NOT NULL, 
	meter_number VARCHAR(50) NOT NULL, 
	meter_type VARCHAR(30) NOT NULL, 
	initial_reading NUMERIC(12, 2) NOT NULL, 
	installation_date DATE NOT NULL, 
	location_notes VARCHAR(255), 
	status VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_meter_initial_reading_non_neg CHECK (initial_reading >= 0), 
	CONSTRAINT ck_meter_type_valid CHECK (meter_type IN ('digital', 'smart', 'analog', 'three_phase')), 
	CONSTRAINT ck_meter_status_valid CHECK (status IN ('active', 'inactive', 'faulty', 'disconnected')), 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT
);
CREATE INDEX ix_meters_status ON meters (status);
CREATE UNIQUE INDEX ix_meters_meter_number ON meters (meter_number);
CREATE INDEX ix_meters_customer_id ON meters (customer_id);

CREATE TABLE meter_readings (
	id SERIAL NOT NULL, 
	meter_id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	billing_year INTEGER NOT NULL, 
	billing_month INTEGER NOT NULL, 
	previous_reading NUMERIC(12, 2) NOT NULL, 
	current_reading NUMERIC(12, 2) NOT NULL, 
	units_consumed NUMERIC(12, 2) NOT NULL, 
	reading_date DATE NOT NULL, 
	recorded_by INTEGER, 
	notes VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_meter_reading_period UNIQUE (meter_id, billing_year, billing_month), 
	CONSTRAINT ck_reading_year_valid CHECK (billing_year BETWEEN 2000 AND 2100), 
	CONSTRAINT ck_reading_month_valid CHECK (billing_month BETWEEN 1 AND 12), 
	CONSTRAINT ck_reading_prev_non_neg CHECK (previous_reading >= 0), 
	CONSTRAINT ck_reading_curr_ge_prev CHECK (current_reading >= previous_reading), 
	CONSTRAINT ck_reading_units_formula CHECK (units_consumed = current_reading - previous_reading AND units_consumed >= 0), 
	FOREIGN KEY(meter_id) REFERENCES meters (id) ON DELETE RESTRICT, 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(recorded_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_meter_readings_customer_id ON meter_readings (customer_id);
CREATE INDEX ix_meter_readings_reading_date ON meter_readings (reading_date);
CREATE INDEX ix_readings_period ON meter_readings (billing_year, billing_month);
CREATE INDEX ix_meter_readings_meter_id ON meter_readings (meter_id);

CREATE TABLE bills (
	id SERIAL NOT NULL, 
	invoice_number VARCHAR(40) NOT NULL, 
	customer_id INTEGER NOT NULL, 
	meter_id INTEGER NOT NULL, 
	reading_id INTEGER NOT NULL, 
	tariff_plan_id INTEGER NOT NULL, 
	billing_year INTEGER NOT NULL, 
	billing_month INTEGER NOT NULL, 
	previous_reading NUMERIC(12, 2) NOT NULL, 
	current_reading NUMERIC(12, 2) NOT NULL, 
	units_consumed NUMERIC(12, 2) NOT NULL, 
	price_per_kwh NUMERIC(10, 4) NOT NULL, 
	total_amount NUMERIC(12, 2) NOT NULL, 
	amount_paid NUMERIC(12, 2) NOT NULL, 
	balance_due NUMERIC(12, 2) NOT NULL, 
	billing_date DATE NOT NULL, 
	due_date DATE NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	generated_by INTEGER, 
	notes VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_bill_meter_period UNIQUE (meter_id, billing_year, billing_month), 
	CONSTRAINT ck_bill_year_valid CHECK (billing_year BETWEEN 2000 AND 2100), 
	CONSTRAINT ck_bill_month_valid CHECK (billing_month BETWEEN 1 AND 12), 
	CONSTRAINT ck_bill_units_non_neg CHECK (units_consumed >= 0), 
	CONSTRAINT ck_bill_price_positive CHECK (price_per_kwh > 0), 
	CONSTRAINT ck_bill_total_non_neg CHECK (total_amount >= 0), 
	CONSTRAINT ck_bill_paid_bounds CHECK (amount_paid >= 0 AND amount_paid <= total_amount), 
	CONSTRAINT ck_bill_balance_non_neg CHECK (balance_due >= 0), 
	CONSTRAINT ck_bill_status_valid CHECK (status IN ('unpaid', 'partial', 'paid', 'overdue')), 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(meter_id) REFERENCES meters (id) ON DELETE RESTRICT, 
	UNIQUE (reading_id), 
	FOREIGN KEY(reading_id) REFERENCES meter_readings (id) ON DELETE RESTRICT, 
	FOREIGN KEY(tariff_plan_id) REFERENCES tariff_plans (id) ON DELETE RESTRICT, 
	FOREIGN KEY(generated_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_bills_customer_id ON bills (customer_id);
CREATE INDEX ix_bills_billing_date ON bills (billing_date);
CREATE INDEX ix_bills_due_date ON bills (due_date);
CREATE INDEX ix_bills_customer_status ON bills (customer_id, status);
CREATE INDEX ix_bills_status ON bills (status);
CREATE INDEX ix_bills_period ON bills (billing_year, billing_month);
CREATE UNIQUE INDEX ix_bills_invoice_number ON bills (invoice_number);
CREATE INDEX ix_bills_meter_id ON bills (meter_id);

CREATE TABLE payments (
	id SERIAL NOT NULL, 
	receipt_number VARCHAR(40) NOT NULL, 
	bill_id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	payment_method_id INTEGER NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	payment_date TIMESTAMP WITH TIME ZONE NOT NULL, 
	transaction_reference VARCHAR(100), 
	payer_phone VARCHAR(30), 
	received_by INTEGER, 
	notes VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_payment_amount_positive CHECK (amount > 0), 
	FOREIGN KEY(bill_id) REFERENCES bills (id) ON DELETE RESTRICT, 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(payment_method_id) REFERENCES payment_methods (id) ON DELETE RESTRICT, 
	FOREIGN KEY(received_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_payments_payment_date ON payments (payment_date);
CREATE INDEX ix_payments_bill_id ON payments (bill_id);
CREATE INDEX ix_payments_customer_id ON payments (customer_id);
CREATE UNIQUE INDEX ix_payments_receipt_number ON payments (receipt_number);
CREATE INDEX ix_payments_payment_method_id ON payments (payment_method_id);
CREATE INDEX ix_payments_customer_date ON payments (customer_id, payment_date);

