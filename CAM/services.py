"""Business logic for the CAM portal. Every read-modify-write runs under storage.locked().

The shared CSVs hold only the agreed columns, so these values are DERIVED, not stored:
- requirement review_status: has a lead -> published; in rejections.csv -> rejected; else pending
- hand raise status: lead open -> pending; lead assigned/paid -> selected (assigned_to) or not_selected
- lead email_status: open -> not_sent; otherwise sent if outbox.csv has the assignment email
  (same lead + assignee, sent at/after assigned_at), else failed
"""

from __future__ import annotations

from typing import Optional

import notifications
import storage
from storage import HAND_RAISES, LEADS, OUTBOX, REJECTIONS, REQUIREMENTS


class ServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _not_found(kind: str, item_id: str) -> ServiceError:
    return ServiceError(404, f"{kind} {item_id} not found")


def _find(rows: list[dict], key: str, value: str) -> Optional[dict]:
    return next((r for r in rows if r.get(key) == value), None)


# --------------------------------------------------------------------------- snapshot + derived

class Snapshot:
    """All files read once (under locks), with derived-value helpers."""

    def __init__(self) -> None:
        self.reqs = storage.read_rows(REQUIREMENTS)
        self.rejections = storage.read_rows(REJECTIONS)
        self.leads = storage.read_rows(LEADS)
        self.raises = storage.read_rows(HAND_RAISES)
        self.outbox = storage.read_rows(OUTBOX)

    def req(self, req_id: str) -> Optional[dict]:
        return _find(self.reqs, "req_id", req_id)

    def lead(self, lead_id: str) -> Optional[dict]:
        return _find(self.leads, "lead_id", lead_id)

    def lead_for_req(self, req_id: str) -> Optional[dict]:
        return _find(self.leads, "req_id", req_id)

    def rejection(self, req_id: str) -> Optional[dict]:
        return _find(self.rejections, "req_id", req_id)

    def raises_for(self, lead_id: str) -> list[dict]:
        return sorted((h for h in self.raises if h["lead_id"] == lead_id),
                      key=lambda h: h["raised_at"])

    # ---- derived values

    def review_status(self, req_id: str) -> str:
        if self.lead_for_req(req_id):
            return "published"
        if self.rejection(req_id):
            return "rejected"
        return "pending"

    @staticmethod
    def hand_raise_status(h: dict, lead: Optional[dict]) -> str:
        if not lead or lead["status"] == "open":
            return "pending"
        return "selected" if h["bdm_id"] == lead["assigned_to"] else "not_selected"

    def assignment_email(self, lead: dict) -> Optional[dict]:
        if lead["status"] == "open" or not lead["assigned_to"]:
            return None
        to = notifications.bdm_address(lead["assigned_to"])
        matches = [e for e in self.outbox
                   if e["lead_id"] == lead["lead_id"] and e["to"] == to
                   and e["sent_at"] >= lead["assigned_at"]]
        return max(matches, key=lambda e: e["sent_at"]) if matches else None

    def email_status(self, lead: dict) -> str:
        if lead["status"] == "open":
            return "not_sent"
        return "sent" if self.assignment_email(lead) else "failed"

    # ---- views

    def hand_raise_view(self, h: dict) -> dict:
        return {**h, "status": self.hand_raise_status(h, self.lead(h["lead_id"]))}

    def lead_view(self, lead: dict) -> dict:
        req = self.req(lead["req_id"]) or {}
        count = len(self.raises_for(lead["lead_id"]))
        email = self.assignment_email(lead)
        email_status = self.email_status(lead)
        return {
            **lead,
            "email_status": email_status,
            "email_sent_at": email["sent_at"] if email else "",
            "client_name": req.get("client_name", ""),
            "client_username": req.get("client_username", ""),
            "client_email": req.get("client_email", ""),
            "title": req.get("title", ""),
            "technology": req.get("technology", ""),
            "primary_technology": req.get("primary_technology", ""),
            "description": req.get("description", ""),
            "hand_raise_count": count,
            "communication_status": communication_status(lead["status"], count, email_status),
        }

    def req_view(self, req: dict) -> dict:
        lead = self.lead_for_req(req["req_id"])
        rejection = self.rejection(req["req_id"])
        return {
            **req,
            "review_status": self.review_status(req["req_id"]),
            "review_note": rejection["review_note"] if rejection and not lead else "",
            "lead_id": lead["lead_id"] if lead else None,
            "lead_status": lead["status"] if lead else None,
        }

    def lead_detail(self, lead: dict) -> dict:
        req = self.req(lead["req_id"])
        return {
            "lead": self.lead_view(lead),
            "requirement": self.req_view(req) if req else None,
            "hand_raises": [self.hand_raise_view(h) for h in self.raises_for(lead["lead_id"])],
        }

    def req_detail(self, req: dict) -> dict:
        lead = self.lead_for_req(req["req_id"])
        return {
            "requirement": self.req_view(req),
            "lead": self.lead_view(lead) if lead else None,
            "hand_raises": ([self.hand_raise_view(h) for h in self.raises_for(lead["lead_id"])]
                            if lead else []),
        }


_ALL = (REQUIREMENTS, REJECTIONS, LEADS, HAND_RAISES, OUTBOX)


def _snapshot() -> Snapshot:
    with storage.locked(*_ALL):
        return Snapshot()


def communication_status(status: str, hand_raise_count: int, email_status: str) -> str:
    if status == "open":
        if hand_raise_count == 0:
            return "Awaiting hand raises"
        return "Hand raises received – awaiting CAM decision"
    if status == "assigned":
        if email_status == "sent":
            return "Assigned – email sent"
        return "Assigned – email failed"
    if status == "paid":
        return "Closed – paid"
    return f"Unknown status: {status}"


def _state_conflict(lead: dict) -> ServiceError:
    lid, status = lead["lead_id"], lead["status"]
    if status == "paid":
        return ServiceError(409, f"Lead {lid} is already paid; no further changes are allowed")
    if status == "assigned":
        return ServiceError(409, f"Lead {lid} is already assigned to {lead['assigned_to']}")
    if status == "open":
        return ServiceError(409, f"Lead {lid} is open (not assigned)")
    return ServiceError(409, f"Lead {lid} has unexpected status '{status}'")


# --------------------------------------------------------------------------- dashboard

def dashboard() -> dict:
    s = _snapshot()
    req_counts = {"pending": 0, "published": 0, "rejected": 0}
    for r in s.reqs:
        req_counts[s.review_status(r["req_id"])] += 1
    lead_counts = {"open": 0, "assigned": 0, "paid": 0}
    for lead in s.leads:
        lead_counts[lead["status"]] = lead_counts.get(lead["status"], 0) + 1
    open_ids = {lead["lead_id"] for lead in s.leads if lead["status"] == "open"}
    return {
        "requirements_by_review_status": req_counts,
        "leads_by_status": lead_counts,
        "pending_hand_raises": sum(1 for h in s.raises if h["lead_id"] in open_ids),
        "leads_awaiting_cam_decision": len({h["lead_id"] for h in s.raises} & open_ids),
    }


# --------------------------------------------------------------------------- requirements

def list_requirements(review_status: Optional[str] = None) -> list[dict]:
    s = _snapshot()
    views = [s.req_view(r) for r in s.reqs]
    return [v for v in views if review_status is None or v["review_status"] == review_status]


def get_requirement(req_id: str) -> dict:
    s = _snapshot()
    req = s.req(req_id)
    if not req:
        raise _not_found("Requirement", req_id)
    return s.req_detail(req)


def publish_requirement(req_id: str, cam_name: str) -> dict:
    with storage.locked(*_ALL):
        s = Snapshot()
        req = s.req(req_id)
        if not req:
            raise _not_found("Requirement", req_id)
        existing = s.lead_for_req(req_id)
        if existing:
            raise ServiceError(409, f"Requirement {req_id} already has lead {existing['lead_id']}")
        if s.rejection(req_id):
            raise ServiceError(409, f"Requirement {req_id} is rejected; only pending can be published")
        lead = {
            "lead_id": storage.next_id(s.leads, "lead_id", "L"),
            "req_id": req_id,
            "cam_name": cam_name,
            "status": "open",
            "assigned_to": "",
            "posted_at": storage.now_minute(),
            "assigned_at": "",
        }
        storage.append_row(LEADS, lead)
        s.leads.append(lead)
        detail = s.req_detail(req)
    return {"message": f"Requirement {req_id} published as lead {lead['lead_id']}", **detail}


def reject_requirement(req_id: str, cam_name: str, review_note: str) -> dict:
    with storage.locked(*_ALL):
        s = Snapshot()
        req = s.req(req_id)
        if not req:
            raise _not_found("Requirement", req_id)
        status = s.review_status(req_id)
        if status != "pending":
            raise ServiceError(409, f"Requirement {req_id} is {status}; only pending can be rejected")
        row = {"req_id": req_id, "cam_name": cam_name, "review_note": review_note,
               "rejected_at": storage.now_minute()}
        storage.append_row(REJECTIONS, row)
        s.rejections.append(row)
        detail = s.req_detail(req)
    return {"message": f"Requirement {req_id} rejected by {cam_name}", **detail}


# --------------------------------------------------------------------------- leads

def list_leads(status: Optional[str] = None, cam_name: Optional[str] = None) -> list[dict]:
    s = _snapshot()
    return [
        s.lead_view(lead)
        for lead in s.leads
        if (status is None or lead["status"] == status)
        and (cam_name is None or lead["cam_name"] == cam_name)
    ]


def get_lead(lead_id: str) -> dict:
    s = _snapshot()
    lead = s.lead(lead_id)
    if not lead:
        raise _not_found("Lead", lead_id)
    return s.lead_detail(lead)


def assign_lead(lead_id: str, bdm_id: str, cam_name: str) -> dict:
    with storage.locked(*_ALL):
        s = Snapshot()
        lead = s.lead(lead_id)
        if not lead:
            raise _not_found("Lead", lead_id)
        if lead["status"] != "open":
            raise _state_conflict(lead)
        if not any(h["bdm_id"] == bdm_id for h in s.raises_for(lead_id)):
            raise ServiceError(400, f"{bdm_id} has not raised a hand on lead {lead_id}")

        # 1) Persist the assignment first, so it is kept even if the email fails.
        lead.update({"status": "assigned", "assigned_to": bdm_id,
                     "assigned_at": storage.now_second()})
        storage.write_rows(LEADS, s.leads)

        # 2) Send the (mock) email. Its outcome is derived later from outbox.csv.
        req = s.req(lead["req_id"]) or {}
        try:
            notifications.send_assignment_email(dict(lead), dict(req), bdm_id)
        except Exception as exc:  # noqa: BLE001 - any email failure must not undo the assignment
            print(f"[EMAIL ERROR] lead {lead_id}: {exc!r}", flush=True)

        s.outbox = storage.read_rows(OUTBOX)
        detail = s.lead_detail(lead)
    email_status = detail["lead"]["email_status"]
    return {"message": f"Lead {lead_id} assigned to {bdm_id} by {cam_name} (email {email_status})",
            **detail}


def release_lead(lead_id: str, cam_name: str) -> dict:
    with storage.locked(*_ALL):
        s = Snapshot()
        lead = s.lead(lead_id)
        if not lead:
            raise _not_found("Lead", lead_id)
        if lead["status"] != "assigned":
            raise _state_conflict(lead)
        previous = lead["assigned_to"]
        lead.update({"status": "open", "assigned_to": "", "assigned_at": ""})
        storage.write_rows(LEADS, s.leads)
        detail = s.lead_detail(lead)
    return {"message": f"Lead {lead_id} released from {previous} by {cam_name}; back to open",
            **detail}


def mark_paid(lead_id: str, cam_name: str) -> dict:
    with storage.locked(*_ALL):
        s = Snapshot()
        lead = s.lead(lead_id)
        if not lead:
            raise _not_found("Lead", lead_id)
        if lead["status"] != "assigned":
            raise _state_conflict(lead)
        lead["status"] = "paid"
        storage.write_rows(LEADS, s.leads)
        detail = s.lead_detail(lead)
    return {"message": f"Lead {lead_id} marked paid by {cam_name}; coordination closed", **detail}


# --------------------------------------------------------------------------- hand raises

def list_hand_raises(lead_id: str) -> list[dict]:
    s = _snapshot()
    if not s.lead(lead_id):
        raise _not_found("Lead", lead_id)
    return [s.hand_raise_view(h) for h in s.raises_for(lead_id)]


def raise_hand(lead_id: str, bdm_id: str) -> dict:
    with storage.locked(LEADS, HAND_RAISES):
        lead = _find(storage.read_rows(LEADS), "lead_id", lead_id)
        if not lead:
            raise _not_found("Lead", lead_id)
        if lead["status"] != "open":
            raise _state_conflict(lead)
        raises = storage.read_rows(HAND_RAISES)
        if any(h["lead_id"] == lead_id and h["bdm_id"] == bdm_id for h in raises):
            raise ServiceError(409, f"{bdm_id} has already raised a hand on lead {lead_id}")
        row = {"lead_id": lead_id, "bdm_id": bdm_id, "raised_at": storage.now_second()}
        storage.append_row(HAND_RAISES, row)
    return {**row, "status": "pending"}


def bdm_hand_raises(bdm_id: str) -> list[dict]:
    s = _snapshot()
    out = []
    for h in sorted((h for h in s.raises if h["bdm_id"] == bdm_id), key=lambda h: h["raised_at"]):
        lead = s.lead(h["lead_id"]) or {}
        req = s.req(lead.get("req_id", "")) or {}
        out.append({
            **s.hand_raise_view(h),
            "req_id": lead.get("req_id", ""),
            "title": req.get("title", ""),
            "client_name": req.get("client_name", ""),
            "technology": req.get("technology", ""),
            "lead_status": lead.get("status", ""),
        })
    return out


# --------------------------------------------------------------------------- emails

def list_emails() -> list[dict]:
    rows = storage.read_rows(OUTBOX)
    return sorted(rows, key=lambda r: (r["sent_at"], r["email_id"]), reverse=True)
