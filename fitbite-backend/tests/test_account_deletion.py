from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import admin_users, auth


class DeleteCursor:
    def __init__(self):
        self.query = ""
        self.parameters = None

    def execute(self, query, parameters):
        self.query = query
        self.parameters = parameters

    def fetchone(self):
        return ("member@example.com",)

    def close(self):
        pass


class DeleteConnection:
    def __init__(self):
        self.cursor_instance = DeleteCursor()
        self.committed = False
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def rollback(self):
        pass

    def close(self):
        self.closed = True


def _client():
    app = FastAPI()
    app.include_router(auth.router)
    return TestClient(app)


def test_delete_account_removes_authenticated_user_from_database(monkeypatch):
    connection = DeleteConnection()
    monkeypatch.setattr(auth, "get_pg_connection", lambda: connection)
    token = auth.create_access_token(
        {"id_user": "user-123", "email": "member@example.com", "nama": "Member", "role": "user"}
    )

    response = _client().delete(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert "DELETE FROM users" in connection.cursor_instance.query
    assert connection.cursor_instance.parameters == ("user-123",)
    assert connection.committed is True
    assert connection.closed is True


def test_delete_account_removes_fallback_user_when_database_is_unavailable(monkeypatch):
    email = "fallback-delete@example.com"
    user = {
        "id_user": "fallback-user-123",
        "nama": "Fallback User",
        "email": email,
        "role": "user",
        "status_akun": "active",
        "password": "password",
    }
    monkeypatch.setitem(auth.FALLBACK_USERS, email, user)
    monkeypatch.setattr(auth, "get_pg_connection", lambda: None)
    token = auth.create_access_token(user)

    response = _client().delete(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert email not in auth.FALLBACK_USERS


def test_admin_account_deletion_is_rejected_before_database_access(monkeypatch):
    monkeypatch.setattr(
        auth,
        "get_pg_connection",
        lambda: (_ for _ in ()).throw(AssertionError("database must not be accessed")),
    )
    token = auth.create_access_token(
        {"id_user": "admin-123", "email": "admin@example.com", "nama": "Admin", "role": "admin"}
    )

    response = _client().delete(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_admin_user_list_does_not_restore_fallback_users_after_empty_database_read():
    class EmptyResult:
        def first(self):
            return None

        def mappings(self):
            return self

        def all(self):
            return []

    class EmptyDatabase:
        def execute(self, _query):
            return EmptyResult()

    assert admin_users._fetch_all_safe_users(EmptyDatabase()) == []
