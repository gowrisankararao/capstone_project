import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db.database import get_session
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import (
	create_access_token,
	verify_dummy_password,
	verify_password,
)


router = APIRouter(prefix="/auth", tags=["authentication"])
logger = structlog.get_logger(__name__)


@router.post("/login", response_model=TokenResponse)
def login(
	login_request: LoginRequest,
	session: Session = Depends(get_session, scope="function"),
) -> TokenResponse:
	user = session.scalar(
		select(UserRow).where(UserRow.username == login_request.username)
	)
	if user is None:
		verify_dummy_password(login_request.password)
		raise _invalid_login()
	if not verify_password(login_request.password, user.hashed_password) or not user.is_active:
		raise _invalid_login()

	return TokenResponse(access_token=create_access_token(user.username))


@router.get("/me", response_model=UserResponse)
def get_profile(
	current_user: UserRow = Depends(get_current_user),
) -> UserResponse:
	return UserResponse(
		id=current_user.id,
		username=current_user.username,
		role=current_user.role,
		is_active=current_user.is_active,
		created_at=current_user.created_at,
	)


def _invalid_login() -> HTTPException:
	logger.warning("login_rejected")
	return HTTPException(
		status_code=status.HTTP_401_UNAUTHORIZED,
		detail="Invalid username or password",
		headers={"WWW-Authenticate": "Bearer"},
	)
