# The only file that talks to the CAM portal (see CAM/README.md for the API).
import json, re, urllib.error, urllib.request
from config import CAM_PORTAL_URL

# Only these lead fields reach the BDM side. Client contact details are dropped on purpose:
# BDMs must not contact clients directly.
LEAD_FIELDS = ["lead_id", "req_id", "status", "assigned_to", "posted_at", "assigned_at", "title",
               "client_name", "technology", "primary_technology", "description", "hand_raise_count"]

class CamPortalError(Exception):
    pass

def _call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(CAM_PORTAL_URL + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            detail = json.load(e).get("detail", e.reason)
        except Exception:
            detail = e.reason
        raise CamPortalError(str(detail)) from None
    except urllib.error.URLError:
        raise CamPortalError(f"CAM portal not reachable at {CAM_PORTAL_URL}") from None

def get_leads(status=None):
    leads = _call("GET", "/api/leads" + (f"?status={status}" if status else ""))
    return [{k: lead.get(k, "") for k in LEAD_FIELDS} for lead in leads]

def my_hand_raises(bdm_id):
    """{lead_id: 'pending' | 'selected' | 'not_selected'} for one BDM."""
    return {h["lead_id"]: h["status"] for h in _call("GET", f"/api/bdm/{bdm_id}/hand-raises")}

def raise_hand(lead_id, bdm_id):
    return _call("POST", f"/api/leads/{lead_id}/hand-raise", {"bdm_id": bdm_id})

def lead_skill(lead):
    """One skill per lead: primary_technology from the Client portal, else the first item of the free text."""
    if lead.get("primary_technology"):
        return lead["primary_technology"]
    return re.split(r"[,/;|]", lead.get("technology") or "Other")[0].strip() or "Other"

def matches_tech(bdm_tech, lead):
    """True if the BDM's single skill appears in the lead's technology.
    Uses primary_technology when the Client portal sends it, else searches the free text
    (so 'PHP' matches 'PHP, Laravel, MySQL', and 'Java' does not match 'JavaScript')."""
    text = (lead.get("primary_technology") or lead.get("technology") or "").lower()
    return re.search(rf"(?<![\w.]){re.escape(bdm_tech.lower())}(?!\w)", text) is not None
