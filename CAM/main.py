"""CAM (Client Account Manager) Portal API - demo phase.

Run with a SINGLE worker (CSV locks are in-process):
    uvicorn main:app --host 0.0.0.0 --port 8001
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

import client_portal
import services
import storage
from models import (
    AssignRequest, BdmHandRaise, CamActionRequest, ClientPortalStatus, Dashboard, Email, ErrorOut, HandRaise,
    HandRaiseRequest, Lead, LeadActionResult, LeadDetail, LeadStatus, PublishRequest,
    RejectRequest, Requirement, RequirementActionResult, RequirementDetail,
    ReviewStatus,
)

DESCRIPTION = """
Backend for the **CAM (Client Account Manager) portal** – demo phase, CSV storage, no login.

**Workflow**
1. A client submits a **requirement** in the Client portal. The CAM portal reads it live from
   the Client portal's `GET /api/integration/requirements` (API key). New ones are `pending`.
2. The CAM **publishes** it (creates an `open` **lead**) or **rejects** it.
3. BDMs/SDMs **raise hands** on open leads (BDM/SDM portal).
4. The CAM reviews the hand raises (with timestamps) and **assigns** the lead manually →
   a mock email is logged to the outbox.
5. The CAM can **release** an assignment (back to `open`) or **mark it paid** (closed).

Lead status: `open → assigned → paid`. Errors: 404 unknown id, 409 invalid state, 400 bad choice.

⚠️ Demo only – do not enter real client data.
"""

TAGS = [
    {"name": "Dashboard", "description": "Counts at a glance."},
    {"name": "Requirements", "description": "Client requirements (read live from the Client "
                                             "portal's integration API) awaiting CAM review."},
    {"name": "Leads", "description": "Published requirements and their assignment lifecycle."},
    {"name": "Hand Raises", "description": "BDM/SDM interest in open leads."},
    {"name": "Emails", "description": "Mock email outbox log."},
]

ERR_404 = {404: {"model": ErrorOut, "description": "Unknown id"}}
ERR_409 = {409: {"model": ErrorOut, "description": "Invalid state transition"}}
ERR_400 = {400: {"model": ErrorOut, "description": "Invalid choice"}}


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init_storage()
    yield


app = FastAPI(
    title="CAM Portal API",
    version="0.1-demo",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# DEMO ONLY: wide-open CORS so teammates' portals can call us from anywhere.
# Must be restricted to the real portal origins before any non-demo use.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(services.ServiceError)
async def service_error_handler(_: Request, exc: services.ServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(client_portal.ClientPortalError)
async def client_portal_error_handler(_: Request,
                                      exc: client_portal.ClientPortalError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/portal/")


api = APIRouter(prefix="/api")

# Endpoints are plain `def` so FastAPI runs them in its threadpool; storage locks serialise access.


# --------------------------------------------------------------------------- Dashboard

@api.get("/dashboard", tags=["Dashboard"], summary="Counts for the CAM dashboard",
         response_model=Dashboard)
def get_dashboard():
    return services.dashboard()


# --------------------------------------------------------------------------- Requirements

@api.get("/client-portal/status", tags=["Requirements"],
         summary="Connection to the Client portal's requirements API",
         response_model=ClientPortalStatus)
def get_client_portal_status():
    return client_portal.status()


@api.get("/requirements", tags=["Requirements"], summary="List requirements",
         response_model=list[Requirement])
def list_requirements(
    review_status: Optional[ReviewStatus] = Query(None, description="Filter by review status"),
):
    return services.list_requirements(review_status.value if review_status else None)


@api.get("/requirements/{req_id}", tags=["Requirements"],
         summary="One requirement with its lead and hand raises",
         response_model=RequirementDetail, responses=ERR_404)
def get_requirement(req_id: str):
    return services.get_requirement(req_id)


@api.post("/requirements/{req_id}/publish", tags=["Requirements"],
          summary="Publish a pending requirement (creates an open lead)",
          response_model=RequirementActionResult, responses={**ERR_404, **ERR_409})
def publish_requirement(req_id: str, body: PublishRequest):
    return services.publish_requirement(req_id, body.cam_name)


@api.post("/requirements/{req_id}/reject", tags=["Requirements"],
          summary="Reject a pending requirement", response_model=RequirementActionResult,
          responses={**ERR_404, **ERR_409})
def reject_requirement(req_id: str, body: RejectRequest):
    return services.reject_requirement(req_id, body.cam_name, body.review_note)


# --------------------------------------------------------------------------- Leads

@api.get("/leads", tags=["Leads"], summary="List leads with requirement info and status",
         response_model=list[Lead])
def list_leads(
    status: Optional[LeadStatus] = Query(None, description="Filter by lead status"),
    cam_name: Optional[str] = Query(None, description="Filter by CAM name, e.g. CAM_Rahul"),
):
    return services.list_leads(status.value if status else None, cam_name)


@api.get("/leads/{lead_id}", tags=["Leads"],
         summary="One lead with requirement and hand raises (oldest first)",
         response_model=LeadDetail, responses=ERR_404)
def get_lead(lead_id: str):
    return services.get_lead(lead_id)


@api.post("/leads/{lead_id}/assign", tags=["Leads"],
          summary="Assign an open lead to a BDM/SDM who raised a hand",
          response_model=LeadActionResult, responses={**ERR_400, **ERR_404, **ERR_409})
def assign_lead(lead_id: str, body: AssignRequest):
    return services.assign_lead(lead_id, body.bdm_id, body.cam_name)


@api.post("/leads/{lead_id}/release", tags=["Leads"],
          summary="Undo an assignment (lead goes back to open)",
          response_model=LeadActionResult, responses={**ERR_404, **ERR_409})
def release_lead(lead_id: str, body: CamActionRequest):
    return services.release_lead(lead_id, body.cam_name)


@api.post("/leads/{lead_id}/mark-paid", tags=["Leads"],
          summary="Mark an assigned lead as paid (closes it)",
          response_model=LeadActionResult, responses={**ERR_404, **ERR_409})
def mark_paid(lead_id: str, body: CamActionRequest):
    return services.mark_paid(lead_id, body.cam_name)


# --------------------------------------------------------------------------- Hand Raises

@api.get("/leads/{lead_id}/hand-raises", tags=["Hand Raises"],
         summary="Hand raises on a lead (oldest first)", response_model=list[HandRaise],
         responses=ERR_404)
def list_hand_raises(lead_id: str):
    return services.list_hand_raises(lead_id)


@api.post("/leads/{lead_id}/hand-raise", tags=["Hand Raises"], status_code=201,
          summary="Raise a hand on an open lead (BDM/SDM portal)", response_model=HandRaise,
          responses={**ERR_404, **ERR_409})
def raise_hand(lead_id: str, body: HandRaiseRequest):
    return services.raise_hand(lead_id, body.bdm_id)


@api.get("/bdm/{bdm_id}/hand-raises", tags=["Hand Raises"],
         summary="All hand raises by one BDM/SDM with their outcome",
         response_model=list[BdmHandRaise])
def bdm_hand_raises(bdm_id: str):
    return services.bdm_hand_raises(bdm_id)


# --------------------------------------------------------------------------- Emails

@api.get("/emails", tags=["Emails"], summary="Mock email log (newest first)",
         response_model=list[Email])
def list_emails():
    return services.list_emails()


app.include_router(api)

# CAM frontend (plain HTML/JS) at /portal/, calling the API above on the same origin.
app.mount("/portal", StaticFiles(directory=Path(__file__).resolve().parent / "frontend",
                                 html=True), name="portal")
