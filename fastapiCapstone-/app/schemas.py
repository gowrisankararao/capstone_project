from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


UserRole = Literal["admin", "viewer"]


class LoginRequest(BaseModel):
	model_config = ConfigDict(extra="forbid")

	username: str = Field(min_length=1, max_length=50)
	password: str = Field(min_length=1, max_length=1024)


class UserResponse(BaseModel):
	model_config = ConfigDict(extra="forbid")

	id: int
	username: str
	role: UserRole
	is_active: bool
	created_at: datetime


class TokenResponse(BaseModel):
	access_token: str
	token_type: Literal["bearer"] = "bearer"
