from pydantic import (

    BaseModel,

    EmailStr,

    Field,

    ConfigDict
)


# =====================================
# USER REGISTRATION SCHEMA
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
# USER LOGIN SCHEMA
# =====================================

class LoginRequest(BaseModel):

    email: EmailStr

    password: str = Field(

        min_length=1,

        max_length=256
    )


# =====================================
# CREATE REQUIREMENT SCHEMA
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
# UPDATE REQUIREMENT SCHEMA
# =====================================

class RequirementUpdate(
    RequirementCreate
):

    pass


# =====================================
# REQUIREMENT RESPONSE SCHEMA
# =====================================

class RequirementResponse(
    RequirementCreate
):

    req_id: str

    user_id: int

    created_at: str


# =====================================
# INTEGRATION RESPONSE (SECOND PORTAL)
# Requirement plus the submitting client's
# account name and email.
# =====================================

class IntegrationRequirementResponse(
    RequirementResponse
):

    client_username: str = ""

    client_email: str = ""