from typing import List, Optional
from pydantic import BaseModel
import uuid
from datetime import datetime


class DeviceSchema(BaseModel):
    id: uuid.UUID
    device_name: str
    device_type: str
    totp_secret: str | None
    # True while the device holds a live session. The member has at most
    # MOBILE_SESSION_LIMIT of them; older devices stay listed but signed out.
    signed_in: bool = False


class SessionSchema(BaseModel):
    session_id: uuid.UUID
    device_id: uuid.UUID
    last_active: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime


class MobileUserSchema(BaseModel):
    user_id: uuid.UUID
    email: str
    session_id: uuid.UUID


class UserSchema(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    avatar_url: str | None
    is_onboarded: bool
    # False for an account that only signs in with MCID.
    has_password: bool


class MeResponse(BaseModel):
    user: UserSchema
    devices: List[DeviceSchema]
    sessions: Optional[SessionSchema]


class RegisterPendingResponse(BaseModel):
    message: str
    status: str
    email: str


class MobileAuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    session_id: str
    expires_in: int
    user_id: uuid.UUID
    is_new_user: bool = False
