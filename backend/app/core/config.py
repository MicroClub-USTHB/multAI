import base64
import binascii
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


class Settings(BaseSettings):
    app_name: str = "multAI"
    # The defaults are the production values, so a server .env that leaves these
    # out stays safe. Development asks for environment=dev (fixed sign-up code,
    # codes logged without an email key, cookies without Secure) and debug=true
    # (/docs, SQL statements and their parameters in the logs).
    environment: str = "production"
    debug: bool = False
    FRONTEND_URL: str = ""  # falls back to CORS_ORIGINS[0] when empty
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]

    # Redis
    REDIS_PORT: int
    REDIS_HOST: str
    REDIS_PASSWORD: str = ""

    # nats
    NATS_PORT: int
    NATS_HOST: str
    NATS_PASSWORD: str
    NATS_USER: str
    # MinIO
    MINIO_API_PORT: int
    MINIO_ROOT_USER: str
    MINIO_ROOT_PASSWORD: str
    MINIO_HOST: str
    MINIO_RETRY_ATTEMPTS: int = 3
    MINIO_RETRY_BASE_SECONDS: float = 0.5
    # Host the BROWSER uses to reach MinIO (e.g. "s3.example.com" or "host:port"),
    # used only to sign presigned URLs. Empty keeps the internal host in the URLs.
    MINIO_PUBLIC_ENDPOINT: str = ""
    MINIO_PUBLIC_SECURE: bool = True
    # Passed to the signing client so signing never calls the public host.
    MINIO_REGION: str = "us-east-1"

    # PostgreSQL
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    PHOTO_APPROVAL_TIMEOUT_DAYS: int = 7
    EVENT_LIFECYCLE_POLL_INTERVAL_SECONDS: int = 60
    # How long after an event's end_date approved photos stay in MinIO before
    # being cleaned up. Direct-uploaded photos additionally require a
    # confirmed Drive sync before cleanup is eligible (see
    # ListPhotosDueForStorageCleanup) — MinIO is their only copy until then.
    PHOTO_STORAGE_RETENTION_DAYS_AFTER_EVENT_END: int = 20
    DIRECT_UPLOAD_PRESIGN_EXPIRES_SECONDS: int = 1800
    DIRECT_UPLOAD_STALE_PENDING_MINUTES: int = 45
    DIRECT_UPLOAD_RECONCILE_POLL_INTERVAL_SECONDS: int = 300
    DIRECT_UPLOAD_MAX_BATCH_SIZE: int = 200
    # Drive photos downloaded and staged at the same time during an import.
    # Lower it if Google starts throttling (429 / "automated queries").
    DRIVE_IMPORT_CONCURRENCY: int = 4
    # Dev/testing convenience: when true, a direct-upload group auto-approves
    # itself the moment every photo in it has been confirmed uploaded, instead
    # of waiting for a team lead to approve manually.
    AUTO_APPROVE: bool = True

    # Mobile auth/session defaults
    MOBILE_SESSION_LIMIT: int = 3
    MOBILE_SESSION_TTL_SECONDS: int = 180
    MOBILE_SESSION_DAYS: int = 7
    SESSION_ACTIVITY_THROTTLE_SECONDS: int = 60

    # Mobile access/refresh token lifetimes
    MOBILE_ACCESS_TOKEN_TTL_SECONDS: int = 900
    MOBILE_REFRESH_TOKEN_REUSE_GRACE_SECONDS: int = 30
    MOBILE_SESSION_ABSOLUTE_DAYS: int = 30

    # Member PWA (pwa/): the refresh token lives in an httpOnly cookie instead of
    # the JSON body. The path is the one the browser sees, so it keeps Caddy's /api
    # prefix: the cookie is only ever sent to the /user/auth/web/* routes.
    WEB_REFRESH_COOKIE_NAME: str = "multai_member_rt"
    WEB_REFRESH_COOKIE_PATH: str = "/api/user/auth/web"

    # Mobile auth validation defaults
    MOBILE_AUTH_PASSWORD_MIN_LEN: int = 8
    MOBILE_AUTH_PASSWORD_MAX_LEN: int = 128
    MOBILE_AUTH_DEVICE_NAME_MAX_LEN: int = 64
    MOBILE_AUTH_DEVICE_TYPE_MAX_LEN: int = 32
    # Rate Limit Settings
    RATE_LIMIT_LOGIN_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = 60
    # In dev env, registration OTPs are fixed to this value and the email/NATS
    # send is skipped, so mobile devs can verify without a real inbox.
    DEV_OTP_BYPASS_CODE: str = "000000"
    # Temporary, any environment: when set (6 digits), every registration OTP is
    # this code and no email is sent. For testing while OTP emails are not
    # reliable; leave empty in normal operation.
    OTP_FIXED_CODE: str = ""
    # When false, mobile registration skips the OTP verification step entirely
    # and creates the user + session directly (pre-OTP-feature behavior).
    OTP_ACTIVATED: bool = True
    TRUST_PROXY_HEADERS: bool = True
    # Admin list defaults
    ADMIN_USERS_DEFAULT_LIMIT: int = 20
    ADMIN_USERS_MAX_LIMIT: int = 100
    # Security
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    encryption_key: str
    totp_issuer: str = "multAI"

    # Face embedding model
    FACE_EMBEDDING_MODEL_NAME: str = "buffalo_l"
    FACE_EMBEDDING_PROVIDERS: str = "CUDAExecutionProvider,CPUExecutionProvider"
    FACE_EMBEDDING_CTX_ID: int = 0
    FACE_EMBEDDING_DET_WIDTH: int = 640
    FACE_EMBEDDING_DET_HEIGHT: int = 640
    # Sign-up photos farther apart than this (cosine distance, between any two)
    # are taken for different people and refused. Not the match threshold:
    # two photos of one person are usually under 0.7, two people around 1.0.
    ENROLLMENT_SAME_PERSON_MAX_DISTANCE: float = 0.8

    # Google Drive OAuth
    # API key (Drive API only) for reading folders shared as "anyone with the link".
    GOOGLE_API_KEY: str = ""
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""
    # drive.readonly alone can't write; drive.file alone can only see files
    # the app itself created, which would break browsing/importing existing
    # Drive folders. Both scopes together preserve the existing read/import
    # flow and add write access for syncing approved direct uploads back to
    # Drive. Existing staff connections keep their old readonly-only grant
    # until they disconnect and reconnect through the consent screen.
    GOOGLE_OAUTH_SCOPES: str = (
        "https://www.googleapis.com/auth/drive.readonly "
        "https://www.googleapis.com/auth/drive.file openid email profile"
    )
    # Folder ID (from the Drive URL) that approved direct-upload photos get
    # synced into. Empty means uploads land in the connected account's Drive
    # root instead of a specific folder.
    GOOGLE_CLUB_DRIVE_FOLDER_ID: str = ""

    FACE_ENCRYPTION_KEY: str
    FIREBASE_CREDENTIALS_PATH: str

    # Transactional email over an HTTP API, with a bearer key. EMAIL_PROVIDER
    # picks the API: "bortocall" (POST {EMAIL_HTTP_BASE_URL}/messages) or
    # "resend" (POST https://api.resend.com/emails). EMAIL_FROM must be on a
    # domain verified with that provider.
    EMAIL_PROVIDER: Literal["bortocall", "resend"] = "bortocall"
    EMAIL_HTTP_API_KEY: str = ""
    EMAIL_HTTP_BASE_URL: str = "https://app.bortocall.org/v1"
    EMAIL_FROM: str = ""

    # MCDI Configuration
    MCDI_PROJECT_ID: str = ""
    MCDI_API_KEY: str = ""
    MCDI_BASE_URL: str = "https://mcid-api.microclub.info/api"
    MCDI_SERVER_ID: str = ""
    MCDI_REDIRECT_URI_WEB: str = ""
    # Member sign-in from the PWA. MCID only redirects to URIs whitelisted for
    # the project, so this one has to be added there next to the staff one,
    # e.g. https://multai.microclub.info/api/user/auth/web/mcdi/callback.
    MCDI_REDIRECT_URI_MEMBER: str = ""
    # Where the PWA lives; members land there after signing in with MCID.
    # Empty means FRONTEND_URL + "/app".
    PWA_URL: str = ""
    # MCDI (Discord) role names -> staff role. Matching is case-insensitive.
    # Highest wins: admin > multi_team_lead > multi. No match = no access.
    # Admin is for the dev leads only: a plain dev role gives no access.
    MCDI_ADMIN_ROLES: list[str] = ["Dev Leads", "Dev manager", "DevProjectManager"]
    MCDI_TEAM_LEAD_ROLES: list[str] = ["Multimedia Leads", "Multimedia Manager"]
    MCDI_MULTI_ROLES: list[str] = ["Multimedia", "MCC multimedia"]

    # Shared key HR-Events uses to call /internal/* endpoints
    HR_EVENTS_SERVICE_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @field_validator("encryption_key")
    @classmethod
    def _validate_encryption_key(cls, value: str) -> str:
        try:
            key_bytes = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError(
                "encryption_key must be base64-encoded (AESGCM key)"
            ) from exc
        if len(key_bytes) not in (16, 24, 32):
            raise ValueError(
                "encryption_key must decode to 128, 192, or 256 bits "
                f"(got {len(key_bytes) * 8} bits); generate one with: "
                'python -c "import secrets, base64; '
                'print(base64.b64encode(secrets.token_bytes(32)).decode())"'
            )
        return value

    @field_validator("OTP_FIXED_CODE")
    @classmethod
    def _validate_otp_fixed_code(cls, value: str) -> str:
        value = value.strip()
        if value and not (len(value) == 6 and value.isdigit()):
            raise ValueError("OTP_FIXED_CODE must be empty or 6 digits")
        return value

    @field_validator("debug", mode="before")
    @classmethod
    def _parse_debug(cls, value):  # type: ignore[no-untyped-def]
        if value is None:
            return False
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"release", "prod", "production", "false", "0", "no"}:
                return False
            if lowered in {"true", "1", "yes"}:
                return True
            return value
        return value


settings = Settings()  # type: ignore
