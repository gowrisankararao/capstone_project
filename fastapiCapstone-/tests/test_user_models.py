from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.db.models
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow, UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse


@pytest.fixture
def session(tmp_path):
	engine = create_engine(f"sqlite:///{tmp_path / 'users.db'}")
	Base.metadata.create_all(bind=engine)
	with Session(engine) as db_session:
		yield db_session
	engine.dispose()


def test_username_is_unique_and_indexed(session: Session) -> None:
	indexes = inspect(session.get_bind()).get_indexes("users")
	assert any(
		index["column_names"] == ["username"] and index["unique"]
		for index in indexes
	)

	session.add(
		UserRow(
			username="netpulse-admin",
			hashed_password="test-hash",
			role="admin",
		)
	)
	session.commit()
	session.add(
		UserRow(
			username="netpulse-admin",
			hashed_password="another-test-hash",
			role="viewer",
		)
	)

	with pytest.raises(IntegrityError):
		session.commit()
	session.rollback()


def test_create_all_adds_users_without_replacing_existing_records(tmp_path) -> None:
	engine = create_engine(f"sqlite:///{tmp_path / 'existing-data.db'}")
	DeviceRow.__table__.create(bind=engine)
	AlertRow.__table__.create(bind=engine)
	with Session(engine) as session:
		session.add(
			DeviceRow(
				device_id="preexisting-device",
				name="Existing router",
				device_type="router",
				ip_address="192.0.2.20",
				status="online",
			)
		)
		session.add(
			AlertRow(
				device_id="preexisting-device",
				message="Existing alert",
				timestamp=datetime(2026, 12, 4, tzinfo=timezone.utc),
			)
		)
		session.commit()

	Base.metadata.create_all(bind=engine)
	with Session(engine) as session:
		assert session.get(DeviceRow, "preexisting-device") is not None
		assert session.query(AlertRow).filter_by(device_id="preexisting-device").count() == 1
		assert session.query(UserRow).count() == 0
		assert "users" in inspect(engine).get_table_names()
	engine.dispose()


def test_user_role_is_constrained_to_supported_values(session: Session) -> None:
	session.add(
		UserRow(
			username="invalid-role",
			hashed_password="test-hash",
			role="owner",
		)
	)

	with pytest.raises(IntegrityError):
		session.commit()
	session.rollback()


def test_authentication_schemas_do_not_accept_or_expose_password_hashes() -> None:
	login = LoginRequest(username="viewer", password="do-not-store-this")
	assert login.username == "viewer"
	with pytest.raises(ValidationError):
		LoginRequest(
			username="viewer",
			password="do-not-store-this",
			hashed_password="not-a-password",
		)

	user = UserResponse(
		id=1,
		username="viewer",
		role="viewer",
		is_active=True,
		created_at=datetime(2026, 12, 4, tzinfo=timezone.utc),
	)
	assert "hashed_password" not in user.model_dump()
	assert "hashed_password" not in UserResponse.model_json_schema()["properties"]
	with pytest.raises(ValidationError):
		UserResponse(
			**user.model_dump(),
			hashed_password="not-a-password",
		)

	token = TokenResponse(access_token="placeholder-token")
	assert token.model_dump() == {
		"access_token": "placeholder-token",
		"token_type": "bearer",
	}
