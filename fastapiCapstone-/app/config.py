import os
import secrets

from dotenv import load_dotenv


load_dotenv()

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

_configured_jwt_secret = os.getenv("JWT_SECRET_KEY")
if _configured_jwt_secret is not None and len(_configured_jwt_secret.encode()) < 32:
	raise RuntimeError("JWT_SECRET_KEY must be at least 32 bytes")
JWT_SECRET_KEY = _configured_jwt_secret or secrets.token_urlsafe(64)
JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 30
CORS_ORIGINS = [
	origin.strip().rstrip("/")
	for origin in os.getenv(
		"CORS_ORIGINS",
		"http://localhost:5173,http://127.0.0.1:5173",
	).split(",")
	if origin.strip()
]
if "*" in CORS_ORIGINS:
	raise RuntimeError("CORS_ORIGINS must not contain a wildcard origin")
