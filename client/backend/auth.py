import os
import jwt
import secrets

from pathlib import Path
from dotenv import load_dotenv

from datetime import (
    datetime,
    timedelta,
    timezone
)

from fastapi import (
    Depends,
    HTTPException,
    Security
)

from fastapi.security import (
    HTTPBearer,
    APIKeyHeader
)

from pwdlib import PasswordHash

from backend.storage import get_users


# ==============================
# ENVIRONMENT VARIABLES
# ==============================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


JWT_SECRET = os.getenv("JWT_SECRET")

JWT_ALGORITHM = "HS256"

TOKEN_EXPIRE_MINUTES = int(

    os.getenv(
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "60"
    )
)

INTEGRATION_API_KEY = os.getenv(
    "INTEGRATION_API_KEY"
)


if (

    not JWT_SECRET

    or len(JWT_SECRET) < 32

    or JWT_SECRET.startswith("REPLACE_")

):

    raise RuntimeError(
        "Configure a secure JWT_SECRET in .env"
    )


if (

    not INTEGRATION_API_KEY

    or len(INTEGRATION_API_KEY) < 32

    or INTEGRATION_API_KEY.startswith("REPLACE_")

):

    raise RuntimeError(
        "Configure a secure INTEGRATION_API_KEY in .env"
    )


if JWT_SECRET == INTEGRATION_API_KEY:

    raise RuntimeError(
        "JWT secret and API key must be different"
    )


# ==============================
# SECURITY CONFIGURATION
# ==============================

password_hasher = PasswordHash.recommended()

bearer_scheme = HTTPBearer(
    auto_error=False
)

integration_scheme = APIKeyHeader(

    name="X-API-Key",

    auto_error=False
)


# ==============================
# PASSWORD HASHING
# ==============================

def hash_password(password):

    return password_hasher.hash(password)


def verify_password(password, hashed_password):

    return password_hasher.verify(

        password,

        hashed_password
    )


DUMMY_PASSWORD_HASH = hash_password(
    secrets.token_hex(32)
)


# ==============================
# CREATE JWT TOKEN
# ==============================

def create_access_token(user_id):

    expiry = datetime.now(

        timezone.utc

    ) + timedelta(

        minutes=TOKEN_EXPIRE_MINUTES
    )

    payload = {

        "sub": str(user_id),

        "exp": expiry
    }

    return jwt.encode(

        payload,

        JWT_SECRET,

        algorithm=JWT_ALGORITHM
    )


# ==============================
# GET CURRENT USER
# ==============================

def get_current_user(

    credentials=Depends(bearer_scheme)
):

    unauthorized = HTTPException(

        status_code=401,

        detail="Invalid or expired token",

        headers={
            "WWW-Authenticate": "Bearer"
        }
    )

    if not credentials:

        raise unauthorized

    try:

        payload = jwt.decode(

            credentials.credentials,

            JWT_SECRET,

            algorithms=[JWT_ALGORITHM],

            options={
                "require": ["sub", "exp"]
            }
        )

        user_id = payload["sub"]

    except jwt.InvalidTokenError:

        raise unauthorized

    users = get_users()

    for user in users:

        if (

            user["id"] == user_id

            and user["is_active"].lower() == "true"
        ):

            return user

    raise unauthorized


# ==============================
# INTEGRATION API KEY
# ==============================

def verify_api_key(

    api_key: str | None = Security(
        integration_scheme
    )

):

    if not api_key:

        raise HTTPException(

            status_code=401,

            detail="API key required"
        )

    if not secrets.compare_digest(

        api_key.encode(),

        INTEGRATION_API_KEY.encode()
    ):

        raise HTTPException(

            status_code=401,

            detail="Invalid API key"
        )