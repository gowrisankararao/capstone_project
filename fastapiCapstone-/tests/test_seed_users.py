import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import UserRow
from app.security import verify_password
from scripts.seed_users import seed_users


@pytest.fixture
def session(tmp_path):
	engine = create_engine(f"sqlite:///{tmp_path / 'seed-users.db'}")
	Base.metadata.create_all(bind=engine)
	with Session(engine) as db_session:
		yield db_session
	engine.dispose()


def test_seed_users_inserts_once_and_does_not_overwrite_existing_accounts(
	session: Session,
) -> None:
	assert seed_users(session, "initial-admin-password", "initial-viewer-password") == (
		2,
		0,
	)
	session.commit()

	admin = session.scalar(select(UserRow).where(UserRow.username == "demo-admin"))
	viewer = session.scalar(select(UserRow).where(UserRow.username == "demo-viewer"))
	assert admin is not None
	assert viewer is not None
	assert admin.role == "admin" and admin.is_active is True
	assert viewer.role == "viewer" and viewer.is_active is True
	assert verify_password("initial-admin-password", admin.hashed_password)
	assert verify_password("initial-viewer-password", viewer.hashed_password)

	admin_hash = admin.hashed_password
	viewer_hash = viewer.hashed_password
	assert seed_users(session, "replacement-admin-password", "replacement-viewer-password") == (
		0,
		2,
	)
	session.commit()

	assert session.query(UserRow).count() == 2
	assert admin.hashed_password == admin_hash
	assert viewer.hashed_password == viewer_hash


@pytest.mark.parametrize(
	("admin_password", "viewer_password", "expected_env"),
	[
		("", "a-valid-viewer-password", "DEMO_ADMIN_PASSWORD"),
		("short", "a-valid-viewer-password", "DEMO_ADMIN_PASSWORD"),
		("a-valid-admin-password", None, "DEMO_VIEWER_PASSWORD"),
	],
)
def test_seed_users_rejects_missing_or_short_passwords_without_storing_users(
	session: Session,
	admin_password: str | None,
	viewer_password: str | None,
	expected_env: str,
) -> None:
	with pytest.raises(ValueError, match=expected_env):
		seed_users(session, admin_password, viewer_password)
	assert session.query(UserRow).count() == 0
