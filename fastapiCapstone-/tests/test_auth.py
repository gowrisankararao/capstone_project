import asyncio
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import jwt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_session
from app.db.models import DeviceRow, UserRow
from app.main import app
from app.security import JWT_ALGORITHM, JWT_SECRET_KEY, hash_password


class Response:
	def __init__(self, status_code: int, headers: dict[str, str], body: bytes):
		self.status_code = status_code
		self.headers = headers
		self._body = body

	def json(self):
		return json.loads(self._body)


class AuthTestClient:
	def request(
		self,
		method: str,
		path: str,
		*,
		headers: dict[str, str] | None = None,
		json_body: dict[str, object] | None = None,
	) -> Response:
		parsed_path = urlsplit(path)
		body = json.dumps(json_body).encode() if json_body is not None else b""
		request_headers = dict(headers or {})
		if json_body is not None:
			request_headers["Content-Type"] = "application/json"
		messages: list[dict] = []

		async def send_request() -> None:
			body_sent = False

			async def receive() -> dict:
				nonlocal body_sent
				if not body_sent:
					body_sent = True
					return {"type": "http.request", "body": body, "more_body": False}
				return {"type": "http.disconnect"}

			async def send(message: dict) -> None:
				messages.append(message)

			scope = {
				"type": "http",
				"asgi": {"version": "3.0", "spec_version": "2.3"},
				"http_version": "1.1",
				"method": method.upper(),
				"scheme": "http",
				"path": parsed_path.path,
				"raw_path": parsed_path.path.encode(),
				"query_string": parsed_path.query.encode(),
				"headers": [
					(name.lower().encode(), value.encode())
					for name, value in request_headers.items()
				],
				"client": ("testclient", 50000),
				"server": ("testserver", 80),
				"root_path": "",
			}
			await app(scope, receive, send)

		asyncio.run(send_request())
		response_start = next(
			message for message in messages if message["type"] == "http.response.start"
		)
		response_body = b"".join(
			message.get("body", b"")
			for message in messages
			if message["type"] == "http.response.body"
		)
		return Response(
			response_start["status"],
			{
				key.decode().lower(): value.decode()
				for key, value in response_start["headers"]
			},
			response_body,
		)

	def get(self, path: str, *, headers: dict[str, str] | None = None) -> Response:
		return self.request("GET", path, headers=headers)

	def post(
		self,
		path: str,
		*,
		headers: dict[str, str] | None = None,
		json: dict[str, object] | None = None,
	) -> Response:
		return self.request("POST", path, headers=headers, json_body=json)

	def patch(
		self,
		path: str,
		*,
		headers: dict[str, str] | None = None,
		json: dict[str, object] | None = None,
	) -> Response:
		return self.request("PATCH", path, headers=headers, json_body=json)

	def options(self, path: str, *, headers: dict[str, str] | None = None) -> Response:
		return self.request("OPTIONS", path, headers=headers)


@pytest.fixture
def auth_client(tmp_path, monkeypatch):
	from app import main

	engine = create_engine(
		f"sqlite:///{tmp_path / 'auth.db'}",
		connect_args={"check_same_thread": False},
	)
	Base.metadata.create_all(bind=engine)
	session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

	def get_test_session():
		session = session_factory()
		try:
			yield session
			session.commit()
		except Exception:
			session.rollback()
			raise
		finally:
			session.close()

	monkeypatch.setattr(main, "engine", engine)
	monkeypatch.setitem(app.dependency_overrides, get_session, get_test_session)
	with session_factory.begin() as session:
		session.add_all(
			[
				UserRow(
					username="admin",
					hashed_password=hash_password("admin-test-password"),
					role="admin",
				),
				UserRow(
					username="viewer",
					hashed_password=hash_password("viewer-test-password"),
					role="viewer",
				),
				UserRow(
					username="inactive",
					hashed_password=hash_password("inactive-test-password"),
					role="viewer",
					is_active=False,
				),
			]
		)
		session.add(
			DeviceRow(
				device_id="auth-test-device",
				name="Auth test device",
				device_type="router",
				ip_address="192.0.2.10",
				status="online",
			)
		)

	yield AuthTestClient(), session_factory
	engine.dispose()


def login(client: AuthTestClient, username: str, password: str) -> str:
	response = client.post(
		"/auth/login",
		json={"username": username, "password": password},
	)
	assert response.status_code == 200
	return response.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
	return {"Authorization": f"Bearer {token}"}


def forged_token(claims: dict[str, object]) -> str:
	return jwt.encode(claims, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def test_health_login_docs_and_safe_authenticated_profile(auth_client) -> None:
	client, _ = auth_client

	assert client.get("/health").status_code == 200
	assert client.get("/docs").status_code == 200
	assert client.get("/openapi.json").status_code == 200

	token = login(client, "viewer", "viewer-test-password")
	claims = jwt.decode(
		token,
		JWT_SECRET_KEY,
		algorithms=[JWT_ALGORITHM],
		options={"require": ["sub", "iat", "exp"]},
	)
	assert claims["sub"] == "viewer"
	assert claims["exp"] - claims["iat"] == 30 * 60
	response = client.get("/auth/me", headers=bearer(token))
	assert response.status_code == 200
	assert response.json()["username"] == "viewer"
	assert response.json()["role"] == "viewer"
	assert "password" not in response.json()
	assert "hashed_password" not in response.json()


def test_invalid_credentials_are_generic_and_include_bearer_challenge(auth_client) -> None:
	client, _ = auth_client
	unknown = client.post(
		"/auth/login",
		json={"username": "not-a-user", "password": "wrong-password"},
	)
	wrong_password = client.post(
		"/auth/login",
		json={"username": "viewer", "password": "wrong-password"},
	)
	inactive = client.post(
		"/auth/login",
		json={"username": "inactive", "password": "inactive-test-password"},
	)

	assert {unknown.status_code, wrong_password.status_code, inactive.status_code} == {401}
	assert unknown.json() == wrong_password.json() == inactive.json()
	assert unknown.headers["www-authenticate"] == "Bearer"


def test_malformed_stored_password_hash_fails_safely(auth_client) -> None:
	client, session_factory = auth_client
	with session_factory.begin() as session:
		user = session.query(UserRow).filter_by(username="viewer").one()
		user.hashed_password = "not-an-argon2-hash"

	response = client.post(
		"/auth/login",
		json={"username": "viewer", "password": "viewer-test-password"},
	)
	assert response.status_code == 401
	assert response.json()["detail"] == "Invalid username or password"


@pytest.mark.parametrize(
	"token",
	[
		"",
		"not-a-token",
		forged_token(
			{
				"sub": "viewer",
				"iat": datetime.now(timezone.utc) - timedelta(hours=2),
				"exp": datetime.now(timezone.utc) - timedelta(hours=1),
			}
		),
		forged_token({"sub": "viewer", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}),
		forged_token(
			{
				"iat": datetime.now(timezone.utc),
				"exp": datetime.now(timezone.utc) + timedelta(minutes=5),
			}
		),
		jwt.encode(
			{
				"sub": "viewer",
				"iat": datetime.now(timezone.utc),
				"exp": datetime.now(timezone.utc) + timedelta(minutes=5),
			},
			JWT_SECRET_KEY,
			algorithm="HS384",
		),
	],
)
def test_missing_malformed_expired_or_incomplete_token_is_401(auth_client, token) -> None:
	client, _ = auth_client
	headers = bearer(token) if token else {}

	response = client.get("/devices", headers=headers)

	assert response.status_code == 401
	assert response.headers["www-authenticate"] == "Bearer"


def test_all_data_routes_reject_missing_bearer_token(auth_client) -> None:
	client, _ = auth_client
	unauthenticated_requests = [
		("GET", "/devices", None),
		("GET", "/devices/summary", None),
		("GET", "/devices/auth-test-device", None),
		("GET", "/devices/auth-test-device/probe", None),
		("GET", "/alerts", None),
		("GET", "/analytics/devices", None),
		(
			"POST",
			"/devices",
			{
				"device_id": "unauthorized-device",
				"name": "Unauthorized device",
				"device_type": "router",
				"ip_address": "192.0.2.12",
			},
		),
		(
			"PATCH",
			"/devices/auth-test-device/status",
			{"status": "offline"},
		),
	]
	for method, path, body in unauthenticated_requests:
		response = client.request(method, path, json_body=body)
		assert response.status_code == 401, f"{method} {path} was not protected"
		assert response.headers["www-authenticate"] == "Bearer"


def test_tampered_token_is_unauthorized(auth_client) -> None:
	client, _ = auth_client
	token = login(client, "viewer", "viewer-test-password")
	tampered = token[:-1] + ("a" if token[-1] != "a" else "b")

	response = client.get("/devices", headers=bearer(tampered))

	assert response.status_code == 401
	assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("inactive", [True, False], ids=["deactivated", "deleted"])
def test_inactive_or_deleted_user_token_is_revoked(auth_client, inactive) -> None:
	client, session_factory = auth_client
	token = login(client, "viewer", "viewer-test-password")
	with session_factory.begin() as session:
		user = session.query(UserRow).filter_by(username="viewer").one()
		if inactive:
			user.is_active = False
		else:
			session.delete(user)

	response = client.get("/auth/me", headers=bearer(token))
	assert response.status_code == 401
	assert response.headers["www-authenticate"] == "Bearer"


def test_current_database_role_controls_authorization(auth_client) -> None:
	client, session_factory = auth_client
	viewer_token = login(client, "viewer", "viewer-test-password")
	write_body = {
		"device_id": "role-change-device",
		"name": "Role change device",
		"device_type": "switch",
		"ip_address": "192.0.2.13",
	}
	assert (
		client.post("/devices", headers=bearer(viewer_token), json=write_body).status_code
		== 403
	)

	with session_factory.begin() as session:
		user = session.query(UserRow).filter_by(username="viewer").one()
		user.role = "admin"

	assert (
		client.post("/devices", headers=bearer(viewer_token), json=write_body).status_code
		== 201
	)


def test_viewer_reads_and_cannot_write_while_admin_can_write(auth_client) -> None:
	client, _ = auth_client
	viewer_headers = bearer(login(client, "viewer", "viewer-test-password"))
	admin_headers = bearer(login(client, "admin", "admin-test-password"))
	read_paths = [
		"/devices",
		"/devices/summary",
		"/devices/auth-test-device",
		"/alerts",
		"/analytics/devices",
	]
	write_body = {
		"device_id": "new-auth-device",
		"name": "New device",
		"device_type": "switch",
		"ip_address": "192.0.2.11",
	}

	for path in read_paths:
		assert client.get(path, headers=viewer_headers).status_code == 200
	assert client.post("/devices", headers=viewer_headers, json=write_body).status_code == 403
	assert (
		client.patch(
			"/devices/auth-test-device/status",
			headers=viewer_headers,
			json={"status": "offline"},
		).status_code
		== 403
	)

	assert client.post("/devices", headers=admin_headers, json=write_body).status_code == 201
	assert (
		client.patch(
			"/devices/auth-test-device/status",
			headers=admin_headers,
			json={"status": "offline"},
		).status_code
		== 200
	)


def test_auth_headers_cors_and_input_validation(auth_client) -> None:
	client, _ = auth_client
	response = client.get("/health")
	assert response.headers["x-content-type-options"] == "nosniff"
	assert response.headers["x-frame-options"] == "DENY"
	assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"

	preflight = client.options(
		"/devices",
		headers={
			"Origin": "http://localhost:5173",
			"Access-Control-Request-Method": "GET",
			"Access-Control-Request-Headers": "authorization",
		},
	)
	assert preflight.status_code == 200
	assert preflight.headers["access-control-allow-origin"] == "http://localhost:5173"
	assert "authorization" in preflight.headers["access-control-allow-headers"].casefold()

	rejected_origin = client.options(
		"/devices",
		headers={
			"Origin": "https://untrusted.example",
			"Access-Control-Request-Method": "GET",
		},
	)
	assert rejected_origin.status_code == 400
	assert "access-control-allow-origin" not in rejected_origin.headers

	assert client.post(
		"/auth/login",
		json={"username": "viewer", "password": "x", "extra": "must reject"},
	).status_code == 422
	assert client.post(
		"/auth/login",
		json={"username": "v" * 51, "password": "password"},
	).status_code == 422
	assert client.get(
		"/devices?search=" + "x" * 101,
		headers=bearer(login(client, "viewer", "viewer-test-password")),
	).status_code == 422
