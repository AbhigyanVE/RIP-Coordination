from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    Depends,
    HTTPException
)

from fastapi.staticfiles import StaticFiles

from backend.storage import (
    LOCK,
    initialize_storage,
    get_users,
    save_users,
    generate_user_id,
    get_requirements,
    save_requirements,
    generate_requirement_ids,
    current_time
)

from backend.schemas import (
    RegisterRequest,
    LoginRequest,
    RequirementCreate,
    RequirementUpdate,
    RequirementResponse,
    IntegrationRequirementResponse
)

from backend.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    verify_api_key,
    DUMMY_PASSWORD_HASH
)


# =====================================
# APPLICATION INITIALIZATION
# =====================================

@asynccontextmanager
async def lifespan(application: FastAPI):

    initialize_storage()

    yield


app = FastAPI(
    title="Client Requirement Portal",
    description=(
        "Client requirement management "
        "and portal integration"
    ),
    version="1.3.0",
    lifespan=lifespan
)


# =====================================
# ROOT ENDPOINT
# =====================================

@app.get("/", include_in_schema=False)
def root():

    return {
        "message": "Client Requirement Portal API is running",
        "frontend": "/portal/",
        "documentation": "/docs"
    }


# =====================================
# HELPER: CHECK REQUIREMENT OWNERSHIP
# =====================================

def belongs_to_user(
    requirement,
    current_user
):

    return (
        str(requirement.get("user_id", ""))
        == str(current_user["id"])
    )


# =====================================
# API 1: USER REGISTRATION
# =====================================

@app.post(
    "/api/register",
    status_code=201
)
def register(data: RegisterRequest):

    name = data.name.strip()

    email = data.email.strip().lower()

    if not name:

        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty"
        )

    if data.password != data.confirm_password:

        raise HTTPException(
            status_code=400,
            detail="Passwords do not match"
        )

    hashed_password = hash_password(
        data.password
    )

    with LOCK:

        users = get_users()

        if any(
            user["email"].lower() == email
            for user in users
        ):

            raise HTTPException(
                status_code=409,
                detail="Email already registered"
            )

        new_user = {

            "id": generate_user_id(users),

            "name": name,

            "email": email,

            "password_hash": hashed_password,

            "is_active": "true",

            "created_at": current_time()
        }

        users.append(new_user)

        save_users(users)

    return {

        "message": "Registration successful",

        "user": {

            "id": new_user["id"],

            "name": new_user["name"],

            "email": new_user["email"]
        }
    }


# =====================================
# API 2: USER LOGIN
# =====================================

@app.post("/api/login")
def login(data: LoginRequest):

    users = get_users()

    email = data.email.strip().lower()

    user = next(
        (
            item
            for item in users
            if item["email"].lower() == email
        ),
        None
    )

    password_hash = (

        user["password_hash"]

        if user

        else DUMMY_PASSWORD_HASH
    )

    valid_password = verify_password(
        data.password,
        password_hash
    )

    if (
        not user
        or not valid_password
        or user["is_active"].lower() != "true"
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        user["id"]
    )

    return {

        "message": "Login successful",

        "access_token": access_token,

        "token_type": "bearer",

        "user": {

            "id": int(user["id"]),

            "name": user["name"],

            "email": user["email"]
        }
    }


# =====================================
# API 3: ADD SINGLE/MULTIPLE REQUIREMENTS
# =====================================

@app.post(
    "/api/requirements",
    response_model=list[RequirementResponse],
    status_code=201
)
def create_requirements(
    data: RequirementCreate | list[RequirementCreate],
    current_user=Depends(get_current_user)
):

    # Convert single requirement to a list.

    if isinstance(data, RequirementCreate):

        data = [data]

    # Validate number of requirements.

    if not data or len(data) > 100:

        raise HTTPException(
            status_code=400,
            detail="Submit between 1 and 100 requirements"
        )

    created_requirements = []

    with LOCK:

        requirements = get_requirements()

        requirement_ids = generate_requirement_ids(
            requirements,
            len(data)
        )

        for req_id, item in zip(
            requirement_ids,
            data
        ):

            new_requirement = {

                "req_id": req_id,

                # Identify the logged-in user.

                "user_id": str(
                    current_user["id"]
                ),

                "client_name": item.client_name,

                "title": item.title,

                "description": item.description,

                "primary_technology":
                    item.primary_technology,

                "technology": item.technology,

                "created_at": current_time()
            }

            requirements.append(
                new_requirement
            )

            created_requirements.append(
                new_requirement
            )

        save_requirements(requirements)

    return created_requirements


# =====================================
# API 4: GET USER-SPECIFIC REQUIREMENTS
# =====================================

@app.get(
    "/api/requirements",
    response_model=list[RequirementResponse]
)
def list_requirements(
    current_user=Depends(get_current_user)
):

    requirements = get_requirements()

    user_requirements = [

        requirement

        for requirement in requirements

        if belongs_to_user(
            requirement,
            current_user
        )
    ]

    return user_requirements


# =====================================
# API 5: GET SINGLE OWNED REQUIREMENT
# =====================================

@app.get(
    "/api/requirements/{req_id}",
    response_model=RequirementResponse
)
def get_requirement(
    req_id: str,
    current_user=Depends(get_current_user)
):

    requirements = get_requirements()

    for requirement in requirements:

        if (
            requirement["req_id"] == req_id

            and belongs_to_user(
                requirement,
                current_user
            )
        ):

            return requirement

    raise HTTPException(
        status_code=404,
        detail="Requirement not found"
    )


# =====================================
# API 6: UPDATE OWN REQUIREMENT
# =====================================

@app.put(
    "/api/requirements/{req_id}",
    response_model=RequirementResponse
)
def update_requirement(
    req_id: str,
    data: RequirementUpdate,
    current_user=Depends(get_current_user)
):

    with LOCK:

        requirements = get_requirements()

        for requirement in requirements:

            if (
                requirement["req_id"] == req_id

                and belongs_to_user(
                    requirement,
                    current_user
                )
            ):

                # Update allowed fields only.
                # req_id, user_id and created_at remain unchanged.

                requirement.update(
                    data.model_dump()
                )

                save_requirements(
                    requirements
                )

                return requirement

    raise HTTPException(
        status_code=404,
        detail="Requirement not found"
    )


# =====================================
# API 7: DELETE OWN REQUIREMENT
# =====================================

@app.delete(
    "/api/requirements/{req_id}"
)
def delete_requirement(
    req_id: str,
    current_user=Depends(get_current_user)
):

    with LOCK:

        requirements = get_requirements()

        updated_requirements = [

            requirement

            for requirement in requirements

            if not (

                requirement["req_id"] == req_id

                and belongs_to_user(
                    requirement,
                    current_user
                )
            )
        ]

        if (
            len(updated_requirements)
            == len(requirements)
        ):

            raise HTTPException(
                status_code=404,
                detail="Requirement not found"
            )

        save_requirements(
            updated_requirements
        )

    return {

        "message": "Requirement deleted successfully",

        "req_id": req_id
    }


# =====================================
# API 8: SECOND PORTAL INTEGRATION
# REQUIREMENT + USER NAME + CLIENT EMAIL
# =====================================

@app.get(
    "/api/integration/requirements",
    response_model=list[IntegrationRequirementResponse],
    dependencies=[Depends(verify_api_key)]
)
def integration_requirements():

    with LOCK:

        # Read both CSV files.

        users = get_users()

        requirements = get_requirements()

        # Connect users with their requirements
        # using the stored user_id.

        user_mapping = {

            str(user["id"]): {

                "user_name": user["name"],

                "client_email": user["email"]
            }

            for user in users
        }

        results = []

        for requirement in requirements:

            user_id = str(
                requirement["user_id"]
            )

            user_details = user_mapping.get(
                user_id
            )

            if not user_details:

                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Requirement has an invalid "
                        "or missing user association"
                    )
                )

            # Add registered user's name and email.
            # These fields are not duplicated in requirements.csv.

            integration_requirement = {

                **requirement,

                "client_username":
                    user_details["user_name"],

                "client_email":
                    user_details["client_email"]
            }

            results.append(
                integration_requirement
            )

        return results


# =====================================
# SERVE CLIENT FRONTEND
# =====================================

FRONTEND_DIR = (

    Path(__file__).resolve().parent.parent

    / "frontend"
)

app.mount(
    "/portal",
    StaticFiles(
        directory=str(FRONTEND_DIR),
        html=True
    ),
    name="portal"
)