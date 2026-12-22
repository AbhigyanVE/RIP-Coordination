"""Pydantic request/response models (shared contract with the Client and BDM/SDM portals)."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

ID_PATTERN = r"^[A-Za-z0-9_-]+$"


# --------------------------------------------------------------------------- enums (query filters)

class ReviewStatus(str, Enum):
    pending = "pending"
    published = "published"
    rejected = "rejected"


class LeadStatus(str, Enum):
    open = "open"
    assigned = "assigned"
    paid = "paid"


# --------------------------------------------------------------------------- requests

class PublishRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, json_schema_extra={"examples": [
        {"cam_name": "CAM_Rahul"}]})
    cam_name: str = Field(min_length=1, max_length=100)


class RejectRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, json_schema_extra={"examples": [
        {"cam_name": "CAM_Rahul", "review_note": "Budget and scope unclear – please add details"}]})
    cam_name: str = Field(min_length=1, max_length=100)
    review_note: str = Field(default="", max_length=1000)


class HandRaiseRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, json_schema_extra={"examples": [
        {"bdm_id": "B017"}]})
    bdm_id: str = Field(min_length=1, max_length=50, pattern=ID_PATTERN,
                        description="BDM or SDM id")


class AssignRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, json_schema_extra={"examples": [
        {"bdm_id": "B042", "cam_name": "CAM_Rahul"}]})
    bdm_id: str = Field(min_length=1, max_length=50, pattern=ID_PATTERN,
                        description="Must have raised a hand on this lead")
    cam_name: str = Field(min_length=1, max_length=100)


class CamActionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, json_schema_extra={"examples": [
        {"cam_name": "CAM_Rahul"}]})
    cam_name: str = Field(min_length=1, max_length=100)


# --------------------------------------------------------------------------- responses
# Status fields are plain strings (not enums) so a hand-edited CSV value never causes a 500.

class ErrorOut(BaseModel):
    detail: str


class Requirement(BaseModel):
    req_id: str
    client_name: str
    title: str
    description: str
    primary_technology: str = ""
    technology: str
    created_at: str
    user_id: str = Field(default="", description="Client portal account id of the submitter")
    client_username: str = Field(default="", description="Submitting client's account name")
    client_email: str = Field(default="", description="Submitting client's account email")
    review_status: str = Field(description="Derived: pending | published | rejected")
    review_note: str = Field(default="", description="CAM note when rejected")
    lead_id: Optional[str] = Field(default=None, description="Set once published")
    lead_status: Optional[str] = Field(default=None, description="open | assigned | paid")


class HandRaise(BaseModel):
    lead_id: str
    bdm_id: str
    raised_at: str
    status: str = Field(description="Derived from the lead: pending | selected | not_selected")


class BdmHandRaise(HandRaise):
    req_id: str = ""
    title: str = ""
    client_name: str = ""
    technology: str = ""
    lead_status: str = Field(default="", description="open | assigned | paid")


class Lead(BaseModel):
    lead_id: str
    req_id: str
    cam_name: str
    status: str = Field(description="open | assigned | paid")
    assigned_to: str
    posted_at: str
    assigned_at: str
    email_status: str = Field(description="Derived from outbox: not_sent | sent | failed")
    email_sent_at: str = ""
    client_name: str = ""
    client_username: str = ""
    client_email: str = ""
    title: str = ""
    technology: str = ""
    primary_technology: str = ""
    description: str = ""
    hand_raise_count: int = 0
    communication_status: str


class LeadDetail(BaseModel):
    lead: Lead
    requirement: Optional[Requirement]
    hand_raises: list[HandRaise]


class LeadActionResult(LeadDetail):
    message: str


class RequirementDetail(BaseModel):
    requirement: Requirement
    lead: Optional[Lead]
    hand_raises: list[HandRaise]


class RequirementActionResult(RequirementDetail):
    message: str


class Email(BaseModel):
    email_id: str
    lead_id: str
    to: str
    subject: str
    body: str
    sent_at: str


class ClientPortalStatus(BaseModel):
    client_portal_url: str
    connected: bool
    api_key_configured: bool
    using_cached_data: bool = Field(description="True if the last fetch failed and older data is shown")
    last_synced_at: Optional[str]
    last_error: Optional[str]
    requirement_count: int


class Dashboard(BaseModel):
    requirements_by_review_status: dict[str, int]
    leads_by_status: dict[str, int]
    pending_hand_raises: int
    leads_awaiting_cam_decision: int
