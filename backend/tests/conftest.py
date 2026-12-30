import os
import tempfile

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://cardmetric:cardmetric@localhost:5433/cardmetric_test"
)
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["LLM_BASE_URL"] = ""
os.environ["SMTP_HOST"] = ""
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="cardmetric-test-")

from collections.abc import Callable, Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.cli import seed
from app.core.config import get_settings
from app.core.db import get_db
from app.main import app
from app.models import AdminUser
from app.security.passwords import hash_password
from app.security.ratelimit import limiter

HEADERS = {"X-CardMetric-Request": "1"}
PASSWORD = "correct-horse-42"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    engine = create_engine(get_settings().database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    with Session(engine, expire_on_commit=False) as session:
        seed.seed_reference(session)
        seed.seed_demo_catalogue(session)
        seed.seed_demo_offers(session)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """Each test runs inside one transaction that is rolled back; commits become savepoints."""
    with engine.connect() as connection:
        outer = connection.begin()
        session = Session(connection, expire_on_commit=False, join_transaction_mode="create_savepoint")
        yield session
        session.close()
        outer.rollback()


@pytest.fixture
def new_client(db: Session) -> Iterator[Callable[[], TestClient]]:
    app.dependency_overrides[get_db] = lambda: db
    limiter.reset()
    yield lambda: TestClient(app, headers=HEADERS, raise_server_exceptions=True)
    app.dependency_overrides.clear()


@pytest.fixture
def client(new_client: Callable[[], TestClient]) -> TestClient:
    return new_client()


def sign_up(client: TestClient, email: str = "riya@example.com") -> TestClient:
    body = {
        "display_name": "Riya", "email": email, "password": PASSWORD,
        "age_confirmed": True, "privacy_accepted": True,
    }  # fmt: skip
    link = client.post("/api/v1/auth/register", json=body).json()["local_link"]
    assert (
        client.post("/api/v1/auth/verify-email", json={"token": link.split("token=")[1]}).status_code == 200
    )
    assert client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


@pytest.fixture
def user_client(client: TestClient) -> TestClient:
    return sign_up(client)


@pytest.fixture
def admin_client(db: Session, new_client: Callable[[], TestClient]) -> Callable[..., TestClient]:
    def build(role: str, email: str | None = None) -> TestClient:
        email = email or f"{role.lower()}@test.example.com"
        db.add(AdminUser(email=email, display_name=role, roles=[role], password_hash=hash_password(PASSWORD)))
        db.commit()
        client = new_client()
        response = client.post("/api/v1/admin/auth/login", json={"email": email, "password": PASSWORD})
        assert response.status_code == 200
        return client

    return build
