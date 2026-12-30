import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings, get_settings
from app.models import AuditLog, User
from app.security.sensitive import contains_card_number
from app.services import audit
from tests.conftest import PASSWORD, sign_up

BODY = {
    "display_name": "Riya", "email": "riya@example.com", "password": PASSWORD,
    "age_confirmed": True, "privacy_accepted": True,
}  # fmt: skip


def test_registration_requires_verification_before_login(client):
    link = client.post("/api/v1/auth/register", json=BODY).json()["local_link"]
    login = {"email": BODY["email"], "password": PASSWORD}
    blocked = client.post("/api/v1/auth/login", json=login)
    assert (blocked.status_code, blocked.json()["code"]) == (403, "EMAIL_NOT_VERIFIED")

    token = {"token": link.split("token=")[1]}
    assert client.post("/api/v1/auth/verify-email", json=token).status_code == 200
    assert client.post("/api/v1/auth/verify-email", json=token).json()["code"] == "INVALID_LINK"
    response = client.post("/api/v1/auth/login", json=login)
    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    me = client.get("/api/v1/users/me").json()
    assert me["email"] == BODY["email"]
    assert me["consents"] == {"CORE_SERVICE": True, "REWARD_REMINDERS": False, "AI_NARRATION": False}


def test_existing_email_is_not_disclosed(client):
    first = client.post("/api/v1/auth/register", json=BODY)
    second = client.post("/api/v1/auth/register", json={**BODY, "email": "RIYA@example.com"})
    assert first.status_code == second.status_code == 202
    assert first.json()["message"] == second.json()["message"]


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"password": "short"}, "password"),
        ({"password": "password123"}, "password"),
        ({"email": "nope"}, "email"),
        ({"age_confirmed": False}, "age_confirmed"),
        ({"privacy_accepted": False}, "privacy_accepted"),
        ({"display_name": "4111 1111 1111 1111"}, "display_name"),
        ({"surprise": 1}, "surprise"),
    ],
)
def test_registration_validation(client, change, field):
    response = client.post("/api/v1/auth/register", json={**BODY, **change})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == field
    assert "password123" not in response.text


def test_wrong_password_and_unknown_user_look_the_same(user_client, new_client):
    other = new_client()
    wrong = other.post("/api/v1/auth/login", json={"email": BODY["email"], "password": "wrong-password"})
    unknown = other.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "wrong-password"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]


def test_logout_ends_the_session(user_client):
    token = user_client.cookies["cm_session"]
    user_client.post("/api/v1/auth/logout")
    user_client.cookies.set("cm_session", token)
    assert user_client.get("/api/v1/users/me").status_code == 401
    assert user_client.get("/api/v1/auth/session").json() == {"user": None}


def test_visitors_have_no_session(user_client, new_client):
    assert user_client.get("/api/v1/auth/session").json()["user"]["email"] == BODY["email"]
    response = new_client().get("/api/v1/auth/session")
    assert response.status_code == 200 and response.json() == {"user": None}


def test_password_reset_ends_other_sessions(user_client, new_client):
    other = new_client()
    link = other.post("/api/v1/auth/forgot-password", json={"email": BODY["email"]}).json()["local_link"]
    body = {"token": link.split("token=")[1], "password": "another-horse-77"}
    assert other.post("/api/v1/auth/reset-password", json=body).status_code == 200
    assert user_client.get("/api/v1/users/me").status_code == 401
    login = {"email": BODY["email"], "password": "another-horse-77"}
    assert other.post("/api/v1/auth/login", json=login).status_code == 200


def test_change_password(user_client):
    bad = user_client.post(
        "/api/v1/users/me/password", json={"current_password": "nope", "new_password": "another-horse-77"}
    )
    assert bad.json()["errors"][0]["field"] == "current_password"
    good = {"current_password": PASSWORD, "new_password": "another-horse-77"}
    assert user_client.post("/api/v1/users/me/password", json=good).status_code == 200
    assert user_client.get("/api/v1/users/me").status_code == 200


def test_preferences_facts_and_consents(user_client):
    missing = user_client.put("/api/v1/users/me/preferences", json={"valuation_profile": "CUSTOM"})
    assert missing.status_code == 422
    body = {"valuation_profile": "CUSTOM", "custom_inr_per_point": "0.4"}
    assert user_client.put("/api/v1/users/me/preferences", json=body).json()["custom_inr_per_point"] == "0.4"
    user_client.put("/api/v1/users/me/facts", json={"facts": {"STORE_PLUS": True}})
    assert user_client.get("/api/v1/users/me").json()["facts"] == {"STORE_PLUS": True}
    user_client.put("/api/v1/users/me/facts", json={"facts": {"STORE_PLUS": None}})
    assert user_client.get("/api/v1/users/me").json()["facts"] == {}
    me = user_client.put("/api/v1/users/me/consents", json={"REWARD_REMINDERS": True}).json()
    assert me["consents"]["REWARD_REMINDERS"] is True


def test_account_deletion_removes_the_user(user_client, db):
    assert user_client.post("/api/v1/users/me/deletion", json={"password": "wrong"}).status_code == 422
    assert user_client.post("/api/v1/users/me/deletion", json={"password": PASSWORD}).status_code == 200
    assert db.scalar(select(User)) is None
    assert user_client.get("/api/v1/users/me").status_code == 401


def test_state_changes_need_the_request_header_and_a_known_origin(new_client):
    client = new_client()
    foreign = client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert foreign.json()["code"] == "CROSS_SITE_REQUEST"
    del client.headers["X-CardMetric-Request"]
    assert client.post("/api/v1/auth/logout").status_code == 403


def test_user_and_admin_sessions_are_separate(user_client, admin_client):
    assert user_client.get("/api/v1/admin/auth/me").status_code == 401
    admin = admin_client("EDITOR")
    assert admin.get("/api/v1/users/me").status_code == 401
    admin.cookies.set("cm_session", admin.cookies["cm_admin_session"])
    assert admin.get("/api/v1/users/me").status_code == 401


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    body = {"email": "a@example.com", "password": "x"}
    codes = [client.post("/api/v1/auth/login", json=body).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[-1] == 429


def test_audit_log_is_chained_and_append_only(client, db):
    sign_up(client)
    audit.record(db, action="TEST.ONE", entity_type="test", details={"a": 1})
    assert audit.verify_chain(db) == (audit.count_entries(db), None)
    with pytest.raises(DBAPIError, match="cannot be changed"), db.begin_nested():
        db.execute(text("UPDATE audit_logs SET action = 'X'"))
    with pytest.raises(DBAPIError, match="cannot be changed"), db.begin_nested():
        db.execute(text("DELETE FROM audit_logs"))
    assert db.scalar(select(AuditLog.action).order_by(AuditLog.id.desc())) == "TEST.ONE"


def test_card_number_detection():
    assert contains_card_number("card 4111-1111-1111-1111 thanks")
    assert not contains_card_number("order 1234567890123")
    assert not contains_card_number("0000000000000000")


def test_production_refuses_unsafe_settings():
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(app_env="production")


def test_health_and_error_format(client):
    response = client.get("/api/v1/health")
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    missing = client.get("/api/v1/nothing")
    assert missing.headers["content-type"] == "application/problem+json"
    assert missing.json()["code"] == "NOT_FOUND"
