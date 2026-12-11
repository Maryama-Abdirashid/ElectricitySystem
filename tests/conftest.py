import os

import pytest

from app import create_app
from app.extensions import db
from app.services.seed_service import seed_sample_data


@pytest.fixture(scope="session")
def app():
    """Create application configured for PostgreSQL test database."""
    test_db_url = os.environ.get("TEST_DATABASE_URL")
    if test_db_url:
        os.environ["TEST_DATABASE_URL"] = test_db_url

    flask_app = create_app("testing")
    with flask_app.app_context():
        db.drop_all()
        db.create_all()
        seed_sample_data()

    # Do not keep an application context open while tests run. Flask-Login caches
    # current_user on ``g``, so a session-scoped context would leak one user's
    # identity across otherwise independent test-client requests.
    yield flask_app

    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(app):
    """Factory fixture returning an authenticated test client for a given username/password."""

    def _login(username: str, password: str):
        c = app.test_client()
        resp = c.post(
            "/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        return c

    return _login
