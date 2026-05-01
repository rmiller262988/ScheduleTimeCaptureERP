import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from audit import record_audit_event
from db_models import User
from db_session import get_db
from security import (
	create_access_token,
	decode_access_token,
	hash_password,
	sha256_text,
	verify_password,
)


router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

# OIDC/OAuth2 config (example: Auth0, Azure AD, Google)
oauth = OAuth()
oauth.register(
	name="oidc",
	client_id="YOUR_CLIENT_ID",
	client_secret="YOUR_CLIENT_SECRET",
	server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",  # Change for your IdP
	client_kwargs={"scope": "openid email profile"},
)

@router.get("/login/oidc")
async def login_oidc(request: Request):
	redirect_uri = str(request.url_for("auth_oidc_callback"))
	return await oauth.oidc.authorize_redirect(request, redirect_uri)

@router.get("/auth/oidc/callback", name="auth_oidc_callback")
async def auth_oidc_callback(request: Request, db: Session = Depends(get_db)):
	try:
		token = await oauth.oidc.authorize_access_token(request)
		userinfo = await oauth.oidc.parse_id_token(request, token)
	except OAuthError as error:
		raise HTTPException(status_code=400, detail=f"OIDC error: {error.error}")
	# Example: find or create user in DB
	email = userinfo.get("email")
	if not email:
		raise HTTPException(status_code=400, detail="OIDC userinfo missing email")
	user = _get_user_by_username(db, email)
	if user is None:
		user = User(username=email, password_hash="", role="employee", is_active=True)
		db.add(user)
		db.commit()
	access_token = create_access_token(email)
	return {"access_token": access_token, "token_type": "bearer", "userinfo": userinfo}


class UserRegistrationRequest(BaseModel):
	username: str = Field(min_length=3, max_length=128)
	password: str = Field(min_length=8, max_length=256)
	role: str = Field(default="employee")


class UserRegistrationResponse(BaseModel):
	username: str
	role: str
	created: bool


class PasswordResetRequest(BaseModel):
	username: str = Field(min_length=3, max_length=128)


class PasswordResetConfirmRequest(BaseModel):
	username: str = Field(min_length=3, max_length=128)
	token: str = Field(min_length=12)
	new_password: str = Field(min_length=8, max_length=256)


class PasswordResetRequestResponse(BaseModel):
	accepted: bool
	reset_token: str | None = None


VALID_ROLES = {"employee", "manager", "admin"}


def _get_user_by_username(db: Session, username: str) -> Any:
	return db.query(User).filter(User.username == username).one_or_none()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Any:
	payload = decode_access_token(token)
	subject = payload.get("sub")
	if not subject:
		raise HTTPException(
			status_code=status.HTTP_401_UNAUTHORIZED,
			detail="Invalid token subject",
			headers={"WWW-Authenticate": "Bearer"},
		)

	user = _get_user_by_username(db, subject)
	if user is None or not bool(user.is_active):
		raise HTTPException(
			status_code=status.HTTP_401_UNAUTHORIZED,
			detail="User not found or inactive",
			headers={"WWW-Authenticate": "Bearer"},
		)
	return user


def get_current_username(user: Any = Depends(get_current_user)) -> str:
	return str(user.username)


def require_roles(*allowed_roles: str):
	normalized = set(allowed_roles)

	def _require_role(user: Any = Depends(get_current_user)) -> Any:
		role = str(user.role)
		if role not in normalized:
			raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
		return user

	return _require_role


@router.post("/register", response_model=UserRegistrationResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegistrationRequest, db: Session = Depends(get_db)):
	role = payload.role.lower().strip()
	if role not in VALID_ROLES:
		raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")

	existing = _get_user_by_username(db, payload.username)
	if existing is not None:
		raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")

	user = User(username=payload.username, password_hash=hash_password(payload.password), role=role, is_active=True)
	db.add(user)
	db.commit()
	record_audit_event(
		db,
		actor=payload.username,
		action="auth.register",
		entity="user",
		entity_id=str(user.id),
		metadata={"role": role},
	)
	return UserRegistrationResponse(username=str(user.username), role=str(user.role), created=True)


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
	user = _get_user_by_username(db, payload.username)
	if user is None:
		return PasswordResetRequestResponse(accepted=True, reset_token=None)

	raw_token = secrets.token_urlsafe(24)
	user.reset_token_hash = sha256_text(raw_token)
	user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
	db.commit()
	record_audit_event(
		db,
		actor=payload.username,
		action="auth.password_reset.request",
		entity="user",
		entity_id=str(user.id),
	)
	# Return token for now; production delivery should use email/SMS.
	return PasswordResetRequestResponse(accepted=True, reset_token=raw_token)


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmRequest, db: Session = Depends(get_db)):
	user = _get_user_by_username(db, payload.username)
	if user is None or user.reset_token_hash is None or user.reset_token_expires_at is None:
		raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset request")

	expires_at = user.reset_token_expires_at
	if expires_at.tzinfo is None:
		expires_at = expires_at.replace(tzinfo=timezone.utc)

	if datetime.now(timezone.utc) > expires_at:
		raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token expired")

	if sha256_text(payload.token) != user.reset_token_hash:
		raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token")

	user.password_hash = hash_password(payload.new_password)
	user.reset_token_hash = None
	user.reset_token_expires_at = None
	db.commit()
	record_audit_event(
		db,
		actor=payload.username,
		action="auth.password_reset.confirm",
		entity="user",
		entity_id=str(user.id),
	)
	return {"reset": True}


@router.post("/token")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
	user = _get_user_by_username(db, form_data.username)
	if user is None or not verify_password(form_data.password, user.password_hash):
		raise HTTPException(
			status_code=status.HTTP_401_UNAUTHORIZED,
			detail="Invalid credentials",
			headers={"WWW-Authenticate": "Bearer"},
		)
	access_token = create_access_token(form_data.username)
	record_audit_event(
		db,
		actor=form_data.username,
		action="auth.login",
		entity="user",
		entity_id=str(user.id),
	)
	return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me")
def me(user: Any = Depends(get_current_user)):
	return {"username": str(user.username), "role": str(user.role)}
