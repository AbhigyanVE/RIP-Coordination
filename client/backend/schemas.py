from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict
)


# =====================================
# USER REGISTRATION
# =====================================

class RegisterRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=150
    )

    email: EmailStr

    password: str = Field(
        min_length=12,
        max_length=256
    )

    confirm_password: str = Field(
        min_length=12,
        max_length=256
    )


# =====================================
# USER LOGIN
# =====================================

class LoginRequest(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=256
    )


# =====================================
# CREATE REQUIREMENT
# =====================================

class RequirementCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    client_name: str = Field(
        min_length=1,
        max_length=150
    )

    title: str = Field(
        min_length=1,
        max_length=255
    )

    description: str = Field(
        min_length=1,
        max_length=20000
    )

    technology: str = Field(
        min_length=1,
        max_length=150
    )


# =====================================
# UPDATE REQUIREMENT
# =====================================

class RequirementUpdate(RequirementCreate):

    pass


# =====================================
# REQUIREMENT RESPONSE
# =====================================

class RequirementResponse(RequirementCreate):

    req_id: str

    created_at: str