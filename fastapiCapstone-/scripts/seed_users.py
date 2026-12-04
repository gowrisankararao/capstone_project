import os
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

if __package__ in (None, ""):
	sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import Base, SessionLocal, engine
from app.db.models import UserRow
from app.security import hash_password


MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 1024
DEMO_USERS = (
	("demo-admin", "admin", "DEMO_ADMIN_PASSWORD"),
	("demo-viewer", "viewer", "DEMO_VIEWER_PASSWORD"),
)


def _validate_password(username: str, env_name: str, password: str | None) -> str:
	if password is None or password == "":
		raise ValueError(f"{env_name} is required to create {username}.")
	if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
		raise ValueError(
			f"{env_name} must be between {MIN_PASSWORD_LENGTH} and "
			f"{MAX_PASSWORD_LENGTH} characters."
		)
	return password


def seed_users(
	session: Session,
	admin_password: str | None,
	viewer_password: str | None,
) -> tuple[int, int]:
	passwords = {
		"DEMO_ADMIN_PASSWORD": admin_password,
		"DEMO_VIEWER_PASSWORD": viewer_password,
	}
	usernames = [username for username, _, _ in DEMO_USERS]
	existing_usernames = set(
		session.scalars(select(UserRow.username).where(UserRow.username.in_(usernames)))
	)
	users_to_create = [
		(username, role, _validate_password(username, env_name, passwords[env_name]))
		for username, role, env_name in DEMO_USERS
		if username not in existing_usernames
	]
	for username, role, password in users_to_create:
		session.add(
			UserRow(
				username=username,
				hashed_password=hash_password(password),
				role=role,
				is_active=True,
			)
		)
	session.flush()
	return len(users_to_create), len(DEMO_USERS) - len(users_to_create)


def main() -> None:
	Base.metadata.create_all(bind=engine)
	with SessionLocal.begin() as session:
		inserted, skipped = seed_users(
			session,
			os.getenv("DEMO_ADMIN_PASSWORD"),
			os.getenv("DEMO_VIEWER_PASSWORD"),
		)
	print(f"Inserted {inserted} demo users; skipped {skipped} existing users.")


if __name__ == "__main__":
	main()
