from typing import Literal

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict
)


# =====================================
# PRIMARY TECHNOLOGY OPTIONS
# =====================================

PrimaryTechnology = Literal[
    "PHP",
    "Java",
    "AI",
    "Python",
    ".NET",
    "React",
    "Mobile",
    "Other"
]


# =====================================
# USER REGISTRATION
# =====================================

class RegisterRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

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

    model_config = ConfigDict(
        extra="forbid"
    )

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

    primary_technology: PrimaryTechnology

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
# CLIENT REQUIREMENT RESPONSE
# =====================================

class RequirementResponse(RequirementCreate):

    req_id: str

    user_id: int

    created_at: str


# =====================================
# SECOND PORTAL INTEGRATION RESPONSE
# =====================================

class IntegrationRequirementResponse(
    RequirementResponse
):
    client_username: str
    client_email: EmailStr