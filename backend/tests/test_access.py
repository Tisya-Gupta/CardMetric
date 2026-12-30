"""Walks every route of the API, so that a new one cannot be added without protection."""

import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

PUBLIC = {
    "/api/v1/health", "/api/v1/auth/register", "/api/v1/auth/verify-email", "/api/v1/auth/resend-verification",
    "/api/v1/auth/forgot-password", "/api/v1/auth/reset-password", "/api/v1/auth/login", "/api/v1/auth/logout",
    "/api/v1/auth/session",
    "/api/v1/admin/auth/login", "/api/v1/admin/auth/logout",
}  # fmt: skip
ROUTES = [(method.upper(), path) for path, item in app.openapi()["paths"].items() for method in item]
PRIVATE = [route for route in ROUTES if route[1] not in PUBLIC]
ADMIN = [route for route in PRIVATE if route[1].startswith("/api/v1/admin/")]
PERSONAL = [route for route in PRIVATE if route not in ADMIN]

# What only a reviewer may do. Every other change belongs to editors.
REVIEWER_ONLY = re.compile(r"/(approve|reject|publish|withdraw|verifications|compatibility)$|/audit-logs")


def call(client: TestClient, method: str, path: str) -> int:
    path = re.sub(r"\{[^}]+\}", str(uuid4()), path)
    return client.request(method, path, json=None if method in ("GET", "DELETE") else {}).status_code


def test_every_private_route_needs_a_session(client: TestClient):
    assert len(PRIVATE) > 80
    assert {route: call(client, *route) for route in PRIVATE} == dict.fromkeys(PRIVATE, 401)


def test_user_and_admin_sessions_do_not_mix(user_client: TestClient, admin_client):
    assert {route: call(user_client, *route) for route in ADMIN} == dict.fromkeys(ADMIN, 401)
    admin = admin_client("SUPERADMIN")
    assert {route: call(admin, *route) for route in PERSONAL} == dict.fromkeys(PERSONAL, 401)


@pytest.mark.parametrize("role", ["EDITOR", "REVIEWER"])
def test_admin_roles_are_separate(admin_client, role: str):
    admin = admin_client(role)
    for method, path in ADMIN:
        for_reviewers = bool(REVIEWER_ONLY.search(path)) and "/candidates/" not in path
        if method == "GET" and not for_reviewers:
            assert call(admin, method, path) != 403, path
        else:
            allowed = for_reviewers == (role == "REVIEWER")
            assert (call(admin, method, path) != 403) == allowed, (method, path)
