import os

import pytest
from sqlalchemy.engine import make_url

from app import create_app
from app.config import normalize_database_url
from app.extensions import db


@pytest.fixture()
def app():
    test_database_url = normalize_database_url(os.getenv("TEST_DATABASE_URL", "sqlite://"))
    if not test_database_url.startswith("sqlite"):
        test_database = make_url(test_database_url)
        if not test_database.database or not test_database.database.endswith("_test"):
            raise RuntimeError("TEST_DATABASE_URL must use a dedicated database ending in _test")
        application_database_url = os.getenv("DATABASE_URL")
        if application_database_url and test_database.database == make_url(
            normalize_database_url(application_database_url)
        ).database:
            raise RuntimeError("TEST_DATABASE_URL must not point to the application database")

    test_redis_url = os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15")
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": test_database_url,
        "CELERY": {
            "broker_url": "memory://", "result_backend": "cache+memory://",
            "task_always_eager": True, "task_eager_propagates": True,
        },
        "REDIS_URL": test_redis_url,
    })
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
