# Stand-in for the CAM portal, same API shape as CAM/main.py, for demoing without the Client and CAM portals.
# Run: uvicorn mock_cam:app --port 8001   (try it at http://localhost:8001/docs)
from datetime import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()
now = lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S")
LEADS = [dict(lead_id=f"L{i:03}", req_id=f"R{i:03}", cam_name="CAM_1", status="open", assigned_to="",
              posted_at=now(), assigned_at="", client_name=c, title=t, technology=tech)
         for i, (c, t, tech) in enumerate([
    ("Acme Corp", "AI chatbot for support", "AI, Python"), ("Blue Retail", "E-commerce site", "PHP, Laravel, MySQL"),
    ("Nova Bank", "Core banking module", "Java, Spring"), ("MediPlus", "Patient app", "Mobile, Flutter"),
    ("Zeta Labs", "Data pipeline", "Python"), ("Orbit HR", "HR portal", ".NET, SQL Server"),
    ("Pixel Media", "Dashboard UI", "React, Node"), ("GreenFarm", "Crop prediction", "AI"),
    ("FastShip", "Tracking API", "Java"), ("EduKart", "LMS website", "PHP, WordPress")], 1)]
RAISES = []  # {lead_id, bdm_id, raised_at}

class Body(BaseModel):
    bdm_id: str
    cam_name: str = "CAM_1"

def lead(lead_id):
    l = next((l for l in LEADS if l["lead_id"] == lead_id), None)
    if not l:
        raise HTTPException(404, f"Lead {lead_id} not found")
    return l

def raise_status(h):
    l = lead(h["lead_id"])
    return "pending" if l["status"] == "open" else ("selected" if l["assigned_to"] == h["bdm_id"] else "not_selected")

@app.get("/api/leads")
def leads(status: str = None):
    return [{**l, "hand_raise_count": sum(h["lead_id"] == l["lead_id"] for h in RAISES)}
            for l in LEADS if status in (None, l["status"])]

@app.post("/api/leads/{lead_id}/hand-raise", status_code=201)
def hand_raise(lead_id: str, body: Body):
    l = lead(lead_id)
    if l["status"] != "open":
        raise HTTPException(409, f"Lead {lead_id} is already {l['status']}")
    if any(h["lead_id"] == lead_id and h["bdm_id"] == body.bdm_id for h in RAISES):
        raise HTTPException(409, f"{body.bdm_id} has already raised a hand on lead {lead_id}")
    h = {"lead_id": lead_id, "bdm_id": body.bdm_id, "raised_at": now()}
    RAISES.append(h)
    return {**h, "status": "pending"}

@app.get("/api/bdm/{bdm_id}/hand-raises")
def bdm_raises(bdm_id: str):
    return [{**h, "status": raise_status(h)} for h in RAISES if h["bdm_id"] == bdm_id]

@app.get("/api/leads/{lead_id}/hand-raises")
def lead_raises(lead_id: str):
    return [{**h, "status": raise_status(h)} for h in RAISES if h["lead_id"] == lead_id]

@app.post("/api/leads/{lead_id}/assign")  # what the CAM does; pick the earliest from hand-raises above
def assign(lead_id: str, body: Body):
    l = lead(lead_id)
    if l["status"] != "open":
        raise HTTPException(409, f"Lead {lead_id} is already {l['status']}")
    if not any(h["lead_id"] == lead_id and h["bdm_id"] == body.bdm_id for h in RAISES):
        raise HTTPException(400, f"{body.bdm_id} has not raised a hand on lead {lead_id}")
    l.update(status="assigned", assigned_to=body.bdm_id, assigned_at=now())
    return l
