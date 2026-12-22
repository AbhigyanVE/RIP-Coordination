# Admin hub: one page to open any persona without knowing credentials.  LOCAL DEMO ONLY.
# Started by the root main.py on http://localhost:8003
import csv, json, os, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
import jwt
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
CLIENT, CAM, BDM = "http://localhost:8000", "http://localhost:8001", "http://localhost:8002"
# Dummy CAM people. The CAM portal has no CAM accounts, only a name stored on each lead.
CAM_PEOPLE = ["Rahul", "Priya", "Sayan", "Neha"]

app = FastAPI(title="RIP Admin Hub", docs_url=None, redoc_url=None)

def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def cam_api(method, path, body=None):
    req = urllib.request.Request(CAM + path, method=method, headers={"Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise HTTPException(e.code, json.load(e).get("detail", e.reason))
    except urllib.error.URLError:
        raise HTTPException(502, "CAM portal is not running")

def is_up(url):
    try:
        urllib.request.urlopen(url, timeout=2)
        return True
    except urllib.error.HTTPError:
        return True   # it answered, so it is running
    except Exception:
        return False

@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "index.html")

@app.get("/api/status")
def status():
    return {"client": is_up(CLIENT + "/portal/"), "cam": is_up(CAM + "/portal/"), "bdm": is_up(BDM + "/login")}

@app.get("/api/personas")
def personas():
    clients = [{"id": u["id"], "name": u["name"], "email": u["email"]}
               for u in read_csv(ROOT / "client/data/users.csv") if u["is_active"].lower() == "true"]
    bdms = read_csv(ROOT / "BDM/data/bdms.csv")
    try:
        on_leads = {l["cam_name"] for l in cam_api("GET", "/api/leads") if l["cam_name"]}
    except HTTPException:
        on_leads = set()
    known = {c.lower() for c in CAM_PEOPLE}
    cams = CAM_PEOPLE + sorted(n for n in on_leads if n.lower() not in known)
    return {"clients": clients, "bdms": bdms, "cams": cams,
            "bdm_login": {"url": BDM + "/login", "password": os.getenv("BDM_PASSWORD", ""),
                          "cam_user": os.getenv("CAM_USER", "cam"), "cam_password": os.getenv("CAM_PASSWORD", "")}}

@app.get("/api/client-link/{user_id}")
def client_link(user_id: str):
    """Signs a Client portal token the same way client/backend/auth.py does."""
    user = next((u for u in read_csv(ROOT / "client/data/users.csv") if u["id"] == user_id), None)
    if not user:
        raise HTTPException(404, "No such client")
    minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    token = jwt.encode({"sub": user_id, "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes)},
                       os.environ["JWT_SECRET"], algorithm="HS256")
    return {"url": f"{CLIENT}/portal/requirements.html#" + urllib.parse.urlencode({"sso": token, "name": user["name"]})}

# ---------- CAM lead controls (the CAM portal has no buttons for these yet) ----------
@app.get("/api/leads")
def leads():
    out = []
    for lead in cam_api("GET", "/api/leads"):
        lead["hand_raises"] = cam_api("GET", f"/api/leads/{lead['lead_id']}/hand-raises")
        out.append(lead)
    return out

@app.post("/api/leads/{lead_id}/{action}")
def lead_action(lead_id: str, action: str, cam: str = Query("Admin")):
    if action == "assign":  # first come, first served
        raises = sorted(cam_api("GET", f"/api/leads/{lead_id}/hand-raises"), key=lambda h: h["raised_at"])
        if not raises:
            raise HTTPException(400, "Nobody has raised a hand yet")
        return cam_api("POST", f"/api/leads/{lead_id}/assign", {"bdm_id": raises[0]["bdm_id"], "cam_name": cam})
    if action in ("release", "mark-paid"):
        return cam_api("POST", f"/api/leads/{lead_id}/{action}", {"cam_name": cam})
    raise HTTPException(400, "Unknown action")

@app.post("/api/requirements/publish-all")
def publish_all(cam: str = Query("Admin")):
    pending = cam_api("GET", "/api/requirements?review_status=pending")
    for r in pending:
        cam_api("POST", f"/api/requirements/{r['req_id']}/publish", {"cam_name": cam})
    return {"published": len(pending)}
