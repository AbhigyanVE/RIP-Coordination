# Stand-in for the juniors' CAM portal until the real one exists.
# Run: uvicorn mock_cam:app --port 8001   (try it at http://localhost:8001/docs)
from datetime import datetime
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()
REQS = [dict(req_id=f"R{i:03}", client_name=c, title=t, technology=tech) for i, (c, t, tech) in enumerate([
    ("Acme Corp", "AI chatbot for support", "AI"), ("Blue Retail", "E-commerce site", "PHP"),
    ("Nova Bank", "Core banking module", "Java"), ("MediPlus", "Patient app", "Mobile"),
    ("Zeta Labs", "Data pipeline", "Python"), ("Orbit HR", "HR portal", ".NET"),
    ("Pixel Media", "Dashboard UI", "React"), ("GreenFarm", "Crop prediction", "AI"),
    ("FastShip", "Tracking API", "Java"), ("EduKart", "LMS website", "PHP")], 1)]
RAISES = {}    # req_id -> [(raised_at, bdm_id)]
ASSIGNED = {}  # req_id -> bdm_id

class Raise(BaseModel):
    bdm_id: str

def view(r):
    raises = sorted(RAISES.get(r["req_id"], []))
    a = ASSIGNED.get(r["req_id"], "")
    return {**r, "raised_by": [b for _, b in raises], "assigned_to": a, "status": "assigned" if a else "open"}

@app.get("/api/requirements")
def requirements():
    return [view(r) for r in REQS]

@app.post("/api/requirements/{req_id}/raise-hand")
def raise_hand(req_id: str, body: Raise):
    raises = RAISES.setdefault(req_id, [])
    if req_id in ASSIGNED:
        return {"ok": False, "reason": "already assigned"}
    if body.bdm_id not in [b for _, b in raises]:
        raises.append((datetime.now().isoformat(), body.bdm_id))
    return {"ok": True}

@app.post("/api/requirements/{req_id}/assign")  # what the CAM does: first come, first served
def assign(req_id: str):
    raises = sorted(RAISES.get(req_id, []))
    if raises and req_id not in ASSIGNED:
        ASSIGNED[req_id] = raises[0][1]
    return {"assigned_to": ASSIGNED.get(req_id, "")}
